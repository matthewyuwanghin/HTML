#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""StockScope · MPF 基金數據抓取器（宏利 + 永明）

用法：
    python3 fetch_mpf.py                  # 抓最新（宏利 29 隻 + 永明彩虹 31 隻）
    python3 fetch_mpf.py --history 120    # 連歷史淨值（最近 120 個工作日，慢 ~30 秒）
    python3 fetch_mpf.py --all-schemes    # 永明 4 個計劃（MPF / MPF_MTS / MPF_BS / MPF_CS）

輸出：mpf_data.json
"""
from __future__ import annotations

import argparse
import os
import concurrent.futures as cf
import datetime as dt
import json
import pathlib
import sys
import time

from curl_cffi import requests as cffi

HERE = pathlib.Path(__file__).resolve().parent

# 輸出位置：同 export_daily.py 用同一個 EXPORT_DIR
#   · 本機 / StockScope 自己 repo：docs/data/mpf_rich.json
#   · GitHub HTML repo：stockscope/data/mpf_rich.json（由 workflow 設定）
# ⚠️ 呢個只係「宏利 + 永明」60 隻嘅每日數據；全受託人嘅 453 隻由
#    fetch_mpf_all.py 合併寫去 mpf.json。
_DATA_ROOT = os.environ.get("EXPORT_DIR")
if _DATA_ROOT:
    OUT_FILE = pathlib.Path(_DATA_ROOT) / "mpf_rich.json"
else:
    OUT_FILE = HERE.parent / "docs" / "data" / "mpf_rich.json"

# ── 宏利 ──────────────────────────────────────────────────────────
MANU_BASE = "https://www.manulife.com.hk/bin/funds"
MANU_HEADERS = {
    "Accept": "application/json",
    "Referer": "https://www.manulife.com.hk/zh-HK/personal/funds/manulife-mpf",
    "Origin": "https://www.manulife.com.hk",
}
MANU_PARAMS = {"productLine": "mpf", "overrideLocale": "zh_Hant_HK"}

MANU_FUNDS = {
    "DHK121": "宏利MPF利息基金",
    "SHK122": "宏利MPF穩健基金",
    "SHK123": "宏利MPF增長基金",
    "SHK124": "宏利MPF進取基金",
    "SHK125": "宏利MPF保守基金",
    "SHK126": "宏利MPF香港股票基金",
    "SHK127": "宏利MPF國際股票基金",
    "SHK128": "宏利MPF亞太股票基金",
    "SHK129": "宏利MPF歐洲股票基金",
    "SHK130": "宏利MPF北美股票基金",
    "SHK131": "宏利MPF日本股票基金",
    "SHK132": "宏利MPF香港債券基金",
    "SHK133": "宏利MPF國際債券基金",
    "SHK134": "宏利MPF富達增長基金",
    "SHK135": "宏利MPF富達平穩增長基金",
    "SHK136": "宏利MPF中華威力基金",
    "SHK137": "宏利MPF康健護理基金",
    "SHK138": "宏利MPF智優裕退休基金",
    "SHK140": "宏利MPF 2025退休基金",
    "SHK141": "宏利MPF 2030退休基金",
    "SHK142": "宏利MPF 2035退休基金",
    "SHK143": "宏利MPF 2040退休基金",
    "SHK144": "宏利MPF 2045退休基金",
    "SHK145": "宏利MPF恒指ESG基金",
    "SHK146": "宏利MPF可持續亞太債券基金",
    "SHK147": "宏利MPF人民幣債券基金",
    "SHK148": "宏利MPF核心累積基金",
    "SHK149": "宏利MPF 65歲後基金",
    "SHK150": "宏利MPF退休收益基金",
}

# ── 永明 ──────────────────────────────────────────────────────────
SL_URL = "https://www.sunlife.com.hk/webservice/getmpforsofunddata"
SL_SCHEMES = {
    "MPF": "永明彩虹強積金計劃",
    "MPF_MTS": "永明強積金集成信託計劃",
    "MPF_BS": "永明強積金基本計劃",
    "MPF_CS": "永明強積金綜合計劃",
}


def _session() -> "cffi.Session":
    """curl_cffi + Chrome TLS 指紋（繞 Akamai 403）"""
    return cffi.Session(impersonate="chrome")


def _get_retry(s, url, *, params=None, tries=3, timeout=45):
    last = None
    for i in range(tries):
        try:
            r = s.get(url, params=params, headers=MANU_HEADERS, timeout=timeout)
            if r.status_code == 200:
                return r.json()
            last = f"HTTP {r.status_code}"
        except Exception as e:  # noqa: BLE001
            last = repr(e)
        time.sleep(1.5 * (i + 1))
    print(f"    ! {url} params={params} 失敗：{last}", file=sys.stderr)
    return None


def _post_retry(s, url, body, *, tries=3, timeout=60):
    last = None
    for i in range(tries):
        try:
            r = s.post(url, json=body, timeout=timeout)
            if r.status_code == 200:
                return r.json()
            last = f"HTTP {r.status_code}"
        except Exception as e:  # noqa: BLE001
            last = repr(e)
        time.sleep(1.5 * (i + 1))
    print(f"    ! POST {body.get('sqlKey')} 失敗：{last}", file=sys.stderr)
    return None


# ── 宏利 ──────────────────────────────────────────────────────────
def _ytd(points: list):
    """今年至今回報：最新價 ÷ 上一日曆年最後一個交易日價 − 1（用 NAV 計，永遠最新）。"""
    if not points:
        return None
    pts = sorted([x for x in points if x[0] and x[1]])
    if not pts:
        return None
    dec31 = f"{dt.date.today().year - 1}-12-31"
    base = None
    for d, p_ in pts:
        if d <= dec31:
            base = p_
        else:
            break
    last = pts[-1][1]
    if not base or not last:
        return None
    return round((last / base - 1) * 100, 2)


def fetch_manulife(history_days: int = 0) -> list[dict]:
    print("【宏利】29 隻成份基金 …", flush=True)
    s = _session()
    out: list[dict] = []

    def one(code: str):
        det = _get_retry(s, f"{MANU_BASE}/funddetail", params={**MANU_PARAMS, "id": code})
        hist = _get_retry(s, f"{MANU_BASE}/fundhistory", params={**MANU_PARAMS, "id": code})
        return code, det, hist

    with cf.ThreadPoolExecutor(max_workers=4) as ex:
        results = list(ex.map(one, list(MANU_FUNDS)))

    for code, det, hist in results:
        d = (det or {}).get("details") or {}
        nav = d.get("nav") or {}
        ph = (hist or {}).get("priceHistory") or []
        points = [[x["asOfDate"], x.get("price")] for x in ph if x.get("price")]
        ytd = _ytd(points)          # 用全歷史計，唔靠官方（官方可能只出到季末）
        points = points[-history_days:] if history_days else []
        out.append({
            "provider": "宏利 Manulife",
            "scheme": "宏利環球精選（強積金）計劃",
            "code": code,
            "name": d.get("fundName") or MANU_FUNDS.get(code, code),
            "currency": nav.get("currency") or "港元",
            "asset_class": d.get("assetClassName") or "",
            "risk": _int_or_none(d.get("riskRating")),
            "nav": _f(nav.get("price")),
            "as_of": _iso(nav.get("asOfDate")),
            "change": _f(nav.get("changePrice")),
            "change_pct": _round(nav.get("changePercent"), 2),
            "change_pct_raw": _f(nav.get("changePercent")),
            "launch": _iso(d.get("launchDate")),
            "interest_rate": (_round(nav.get("fundIntRate"), 3)
                              if (nav.get("fundInterestInd") == "Y"
                                  or _f(nav.get("fundIntRate")) not in (None, 0, 0.0)) else None),
            "interest_as_of": _iso(nav.get("asOfDateInt")),
            "cum_return": {
                "3M": _round(_cr(d, "m3"), 2),      # 宏利 API 只出 m6，冇 m3
                "6M": _round(_cr(d, "m6"), 2),
                "YTD": ytd if ytd is not None else _round(_cr(d, "ytd"), 2),
                "1Y": _round(_cr(d, "y1"), 2),
                "3Y": _round(_cr(d, "y3"), 2),
                "5Y": _round(_cr(d, "y5"), 2),
                "10Y": _round(_cr(d, "y10"), 2),
                "SIP": _round(_cr(d, "si"), 2),
            },
            "ytd_return": ytd,
            "calendar_returns": {
                p["period"]: _round(p.get("value"), 2)
                for p in ((d.get("calendarYearReturns") or {}).get("periods") or [])
            },
            "objective": (d.get("fundObjective") or "")[:400],
            "history": points,
            "source": f"{MANU_BASE}/fundhistory?id={code}",
        })
    print(f"  → 完成 {len(out)} 隻", flush=True)
    return out


# ── 永明 ──────────────────────────────────────────────────────────
def fetch_sunlife(schemes: list[str], history_days: int = 0) -> list[dict]:
    print(f"【永明】{', '.join(schemes)} …", flush=True)
    s = _session()
    out: list[dict] = []

    for scheme in schemes:
        # 最新估值日 — 永明間中會空頭回覆（特別係開市後嗰陣），
        # 所以整個 scheme 最多試 2 次（_original + retry），避免 31 隻突然變 0。
        last = None
        for attempt in (1, 2):
            last = _post_retry(s, SL_URL, {"domainAndUserName": "hkportal",
                                           "sqlKey": "MPF_LAST_VALUATION_DT",
                                           "sqlParams": [scheme]})
            if last:
                break
            if attempt == 1:
                print(f"  ⚠️ {scheme} 估值日攞唔到，等 8 秒再試…", file=sys.stderr, flush=True)
                time.sleep(8)
        if not last:
            print(f"  ⚠️ {scheme} 永明 servlet 冇回應（MPF_LAST_VALUATION_DT 空）— 略過此計劃",
                  file=sys.stderr, flush=True)
            continue
        vdate = last[0]["LAST_VALUATION_DT"]          # dd/mm/yyyy
        iso = _iso(vdate)
        daily = _post_retry(s, SL_URL, {"domainAndUserName": "hkportal",
                                        "sqlKey": "MPF_DAILYPRICE",
                                        "sqlParams": [iso, scheme]}) or []
        if not daily:
            # 有估值日但冇每日價 → 好可能係 servlet 半死，retry 一次
            print(f"  ⚠️ {scheme} 每日價空的，等 8 秒再試…", file=sys.stderr, flush=True)
            time.sleep(8)
            daily = _post_retry(s, SL_URL, {"domainAndUserName": "hkportal",
                                            "sqlKey": "MPF_DAILYPRICE",
                                            "sqlParams": [iso, scheme]}) or []
        cum = _post_retry(s, SL_URL, {"domainAndUserName": "hkportal",
                                      "sqlKey": "MPF_CR_PERFORMANCE",
                                      "sqlParams": [iso, scheme]}) or []
        cal = _post_retry(s, SL_URL, {"domainAndUserName": "hkportal",
                                      "sqlKey": "MPF_CYP_PERFORMANCE",
                                      "sqlParams": [iso, scheme]}) or []
        cum_by = {r["FUND_CD"]: r for r in cum}
        cal_by = {r["FUND_CD"]: r for r in cal}

        # 永明嘅 PERFORMANCE_YTD 只出到季末（例如 30/09），所以改用 NAV 計年初至今。
        # 攞「上一日曆年最後一個交易日」嘅 NAV：由 12/31 開始逐日向前試。
        prev_ye: dict[str, float] = {}
        for back in range(0, 6):
            day = (dt.date(dt.date.today().year - 1, 12, 31)
                   - dt.timedelta(days=back)).isoformat()
            rows = _post_retry(s, SL_URL, {"domainAndUserName": "hkportal",
                                           "sqlKey": "MPF_DAILYPRICE",
                                           "sqlParams": [day, scheme]}, tries=1)
            if rows:
                for r in rows:
                    if r.get("NAV") is not None and r.get("FUND_CD"):
                        prev_ye[r["FUND_CD"]] = r["NAV"]
                if prev_ye:
                    break

        # 歷史（逐工作日問）
        hist_by_code: dict[str, list] = {}
        if history_days:
            days = _weekdays_back(dt.date.fromisoformat(iso), history_days)

            def q(day: dt.date):
                return _post_retry(s, SL_URL, {"domainAndUserName": "hkportal",
                                               "sqlKey": "MPF_DAILYPRICE",
                                               "sqlParams": [day.isoformat(), scheme]},
                                   tries=2, timeout=45)

            with cf.ThreadPoolExecutor(max_workers=10) as ex:
                for rows in ex.map(q, days):
                    if not rows:
                        continue
                    for r in rows:
                        if r.get("NAV") is None or not r.get("VALUATION_DT"):
                            continue
                        hist_by_code.setdefault(r["FUND_CD"], {})[_iso(r["VALUATION_DT"])] = r["NAV"]

        for r in daily:
            cd = r["FUND_CD"]
            c = cum_by.get(cd, {})
            y = cal_by.get(cd, {})
            hist = sorted((hist_by_code.get(cd) or {}).items())
            ye = prev_ye.get(cd)
            nav_now = _f(r.get("NAV"))
            ytd = (round((nav_now / ye - 1) * 100, 2)
                   if (ye and nav_now) else None)
            # 永明曆年回報 key 係相對年份：PERFORMANCE_1PYR = 去年、2PYR = 前年 …（今年 = 今日年份）
            y_now = dt.date.today().year
            cal_ret = {}
            for k, v in y.items():
                if k.startswith("PERFORMANCE_") and k.endswith("PYR"):
                    n = _int_or_none(k.replace("PERFORMANCE_", "").replace("PYR", ""))
                    if n is not None and _pct(v) is not None:
                        cal_ret[str(y_now - n)] = _pct(v)
            out.append({
                "provider": "永明 Sun Life",
                "scheme": SL_SCHEMES.get(scheme, scheme),
                "code": cd,
                "name": r.get("FUND_DESCRIPTION_ZH") or cd,
                "currency": "港元",
                "asset_class": (r.get("PRODUCT_CATEGORY_ZH") or "").split(" - ")[0],
                "asset_class_full": r.get("PRODUCT_CATEGORY_ZH") or "",
                "unit_class": r.get("FUND_CLASS_ZH") or r.get("FUND_CLASS") or "",
                "risk": _int_or_none(c.get("RISK_CLASS")),
                "nav": _f(r.get("NAV")),
                "as_of": _iso(r.get("VALUATION_DT")),
                "launch": _iso(r.get("INCEPTION_DT")),
                "cum_return": {
                    "3M": _pct(c.get("PERFORMANCE_3M")),
                    "YTD": ytd if ytd is not None else _pct(c.get("PERFORMANCE_YTD")),
                    "1Y": _pct(c.get("PERFORMANCE_1YR")),
                    "3Y": _pct(c.get("PERFORMANCE_3YR")),
                    "5Y": _pct(c.get("PERFORMANCE_5YR")),
                    "10Y": _pct(c.get("PERFORMANCE_10YR")),
                    "SIP": _pct(c.get("PERFORMANCE_SIP")),
                },
                "ytd_return": ytd,
                "calendar_returns": cal_ret,
                "history": [[d, v] for d, v in hist],
                "change": (round(hist[-1][1] - hist[-2][1], 4)
                           if len(hist) >= 2 and hist[-1][1] and hist[-2][1] else None),
                "change_pct": (round((hist[-1][1] - hist[-2][1]) / hist[-2][1] * 100, 2)
                               if len(hist) >= 2 and hist[-1][1] and hist[-2][1] else None),
                "source": SL_URL,
            })
        print(f"  → {scheme}: {len(daily)} 行  (估值日 {iso})", flush=True)
    return out


# ── helpers ───────────────────────────────────────────────────────
def _weekdays_back(last: dt.date, n: int) -> list[dt.date]:
    days, d = [], last
    while len(days) < n:
        if d.weekday() < 5:
            days.append(d)
        d -= dt.timedelta(days=1)
    return sorted(days)


def _iso(s):
    if not s:
        return None
    s = str(s)
    if "T" in s:
        return s[:10]
    if "/" in s:
        dd, mm, yy = s.split("/")
        return f"{yy}-{mm}-{dd}"
    return s[:10]


def _f(v):
    try:
        return round(float(v), 4)
    except Exception:  # noqa: BLE001
        return None


def _round(v, n=2):
    try:
        return round(float(v), n)
    except Exception:  # noqa: BLE001
        return None


def _int_or_none(v):
    try:
        return int(float(v))
    except Exception:  # noqa: BLE001
        return None


def _pct(v):
    try:
        return round(float(str(v).strip().rstrip("%")), 2)
    except Exception:  # noqa: BLE001
        return None


def _cr(det: dict, period: str):
    """宏利 cumulativeReturns 取一個 period 值（period: m6 / y1 / y3 / y5 / y10 / ytd / si）"""
    for p in ((det.get("cumulativeReturns") or {}).get("periods") or []):
        if p.get("period") == period:
            return p.get("value")
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--history", type=int, default=0,
                    help="每個基金保留最近 N 個工作日淨值（0 = 唔抓歷史）")
    ap.add_argument("--all-schemes", action="store_true",
                    help="永明 4 個計劃都要（預設只有彩虹計劃 MPF）")
    ap.add_argument("--no-manulife", action="store_true")
    ap.add_argument("--no-sunlife", action="store_true")
    ap.add_argument("--bct", action="store_true",
                    help="加埋 BCT 銀聯信託每日 NAV（官方 /bin/servlet，134 隻）")
    ap.add_argument("--no-bct", action="store_true")
    ap.add_argument("--no-tech", action="store_true",
                    help="唔計技術指標（MACD / 頂底 / 評分）")
    args = ap.parse_args()

    t0 = time.time()
    funds: list[dict] = []
    if not args.no_manulife:
        funds += fetch_manulife(args.history)
    n_manu = len(funds)
    if not args.no_sunlife:
        schemes = list(SL_SCHEMES) if args.all_schemes else ["MPF"]
        sun = fetch_sunlife(schemes, args.history)
        if not sun:
            print("⚠️ 永明 0 隻（可能 servlet 失敗或網站臨時維護）— 照出宏利，"
                  "MPF 分頁仲有全市場 453 隻（由 fetch_mpf_all.py 補返月度數據）",
                  file=sys.stderr)
        funds += sun
    if funds and n_manu and not any(f["provider"].startswith("永明") for f in funds):
        print(f"⚠️ 得返宏利 {n_manu} 隻、冇永明 → rich 數據不完整",
              file=sys.stderr)
    if args.bct and not args.no_bct:
        try:
            from fetch_bct import build_funds
            bct = build_funds(args.history, not args.no_tech)
            print(f"  → BCT {len(bct)} 隻", flush=True)
            funds += bct
        except Exception as e:  # noqa: BLE001
            print(f"⚠️ BCT 抓取失敗：{e}", file=sys.stderr)

    # ── 技術指標（MACD / 頂底 / 評分 / 止蝕 / NAV 分布）──────
    # 同美股 card 用同一套公式（見 mpf_tech.py），出 tech 欄位。
    if not args.no_tech:
        try:
            from mpf_tech import attach_tech
            attach_tech(funds)
            n_ok = sum(1 for f in funds if f.get("tech"))
            print(f"  → 技術指標：{n_ok}/{len(funds)} 隻有齊 MACD + 頂底", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"  ⚠️ 技術指標失敗（照出基本資料）：{e}", file=sys.stderr)

    payload = {
        "generated": dt.datetime.now(dt.timezone(dt.timedelta(hours=8)))
                    .strftime("%Y-%m-%d %H:%M HKT"),
        "count": len(funds),
        "providers": sorted({f["provider"] for f in funds}),
        "sources": {
            "manulife": "https://www.manulife.com.hk/bin/funds/fundhistory",
            "sunlife": SL_URL,
            "bct": "https://www.bcthk.com/zh/mpf-orso/fund-information/fund-prices",
        },
        "funds": funds,
    }
    # 安全閥：如果兩邊都抓唔到（例如網絡斷），唔好覆蓋現有 mpf_rich.json
    if not funds and OUT_FILE.exists():
        print("⚠️ 0 隻基金（宏利 + 永明 + BCT 都失敗）→ 保留舊 mpf_rich.json，唔覆蓋；"
              "全市場 mpf.json 由 fetch_mpf_all.py 另外處理",
              file=sys.stderr)
        sys.exit(1)

    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
                        encoding="utf-8")
    sz = OUT_FILE.stat().st_size
    print(f"\n✅ {len(funds)} 隻基金 → {OUT_FILE.name}  {sz/1024:.0f} KB  "
          f"({time.time()-t0:.0f} 秒)")


if __name__ == "__main__":
    main()
