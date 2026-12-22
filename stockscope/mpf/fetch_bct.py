#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""StockScope · BCT 銀聯信託每日 NAV（BCT 官方）

BCT 官網係 React SPA，但後台 servlet 直接出 JSON：
  · /bin/servlet/fundschemainfolist?lang=zh&page=list&withFundList=true
      → 7 個計劃、134 隻成分基金（code / 名稱 / 風險 / 類別）
  · /bin/servlet/fundPerformance?fundCode=<code>&schemaInfoId=<id>
        &period=sinceInception&startTime=<date>&lang=zh
      → 該基金逐日 NAV（priceDate / fundPrice / dailyChange）

只需要 Referer + curl_cffi impersonate chrome（BCT 有 WAF，普通 curl 會 403）。

用法：
    python3 fetch_bct.py                 # 最近約 1 年（260 交易日）
    python3 fetch_bct.py --history 260
    python3 fetch_bct.py --no-tech

輸出：mpf_rich_bct.json（同 fetch_mpf.py 一樣格式，含 tech）
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime as dt
import json
import os
import pathlib
import sys
import time

from curl_cffi import requests as cffi

HERE = pathlib.Path(__file__).resolve().parent
_DATA_ROOT = os.environ.get("EXPORT_DIR")
if _DATA_ROOT:
    OUT_FILE = pathlib.Path(_DATA_ROOT) / "mpf_rich_bct.json"
else:
    OUT_FILE = HERE.parent / "docs" / "data" / "mpf_rich_bct.json"

BASE = "https://www.bcthk.com"
REFERER = BASE + "/zh/mpf-orso/fund-information/fund-prices"
HDR = {"Referer": REFERER, "language": "zh", "content-type": "application-json",
       "Accept": "application/json, text/plain, */*"}

# BCT 7 個計劃（官網 fundschemainfolist 嘅 fundSchemeInfoId）
SCHEMES = ["pro-choice", "strategic-mpf", "series-800", "smart-plan",
           "simple-plan", "industry-choice", "orso"]


def _get(url: str, params: dict, *, tries: int = 3, timeout: int = 60):
    for i in range(tries):
        try:
            r = cffi.get(url, params=params, headers=HDR, impersonate="chrome120",
                         timeout=timeout)
            if r.status_code == 200:
                return r.json()
        except Exception as e:  # noqa: BLE001
            if i == tries - 1:
                print(f"  ⚠️ {url} 失敗：{e}", file=sys.stderr)
        time.sleep(1.5 * (i + 1))
    return None


def fetch_scheme_list() -> list[dict]:
    """7 個計劃 → 每隻基金一行（計劃 id / 名稱 / code / 風險 / 類別）。"""
    d = _get(BASE + "/bin/servlet/fundschemainfolist",
             {"lang": "zh", "page": "list", "withFundList": "true"})
    if not d or d.get("code") != "200":
        print("⚠️ BCT fundschemainfolist 攞唔到", file=sys.stderr)
        return []
    out = []
    for sch in (d.get("data") or []):
        sid = sch.get("fundSchemeInfoId")
        sname = sch.get("name") or sid
        for f in (sch.get("fundInfoList") or []):
            code = f.get("code")
            if not code:
                continue
            rl = f.get("riskLevel") or {}
            out.append({
                "scheme_id": sid,
                "scheme": sname,
                "code": code,
                "name": f.get("name") or code,
                "unit_class": f.get("unitClass") or "",
                "risk": rl.get("riskLevel"),
                "asset": (f.get("classification") or {}).get("name") or "",
                "asset_full": (f.get("classification") or {}).get("name") or "",
            })
    return out


def fetch_price(code: str, sid: str, start: str) -> list[list]:
    """一隻基金逐日 NAV → [[date, price], …]（由新到舊）。"""
    d = _get(BASE + "/bin/servlet/fundPerformance",
             {"fundCode": code, "schemaInfoId": sid,
              "period": "sinceInception", "startTime": start, "lang": "zh"})
    if not d or d.get("code") != "200":
        return []
    rows = ((d.get("data") or [{}])[0].get("fundPrices")) or []
    out = []
    for r in rows:
        p = r.get("fundPrice")
        dtm = r.get("priceDate")
        if p is None or not dtm:
            continue
        try:
            out.append([dtm, round(float(p), 6)])
        except Exception:  # noqa: BLE001
            continue
    return out


def build_funds(history_days: int = 260, with_tech: bool = True,
                include_orso: bool = False, verbose: bool = True) -> list[dict]:
    """畀 fetch_mpf.py / fetch_mpf_all.py 合併用：回傳 BCT 基金（含每日 history + tech）。

    include_orso=False → 只出 6 個強積金計劃（ORSO 屬職業退休計劃，唔係強積金）。
    """
    funds = fetch_scheme_list()
    if not include_orso:
        funds = [f for f in funds if f.get("scheme_id") != "orso"]
    if verbose:
        print(f"【BCT】{len(funds)} 隻（{'7' if include_orso else '6'} 個計劃）", flush=True)
    if not funds:
        return []
    today = dt.date.today()
    start = (today - dt.timedelta(days=int(history_days * 1.6) + 30)).isoformat()
    # 為咗計「今年至今」(YTD) 回報，一定要攞到上一日曆年最後一日嘅 NAV
    prev_jan1 = f"{today.year - 1}-01-01"
    if start > prev_jan1:
        start = prev_jan1
    # ⚠ 同一個 code 喺唔同計劃可以有唔同嘅單位價格序列（例如 BCGF 喺
    #   「積金之選」同「行業計劃」NAV 同曆年回報都唔同）— 一定要用
    #   (code, scheme_id) 做 key；淨用 code 其中一個計劃會攞錯另一個嘅
    #   NAV / history / YTD
    uniq: dict[tuple[str, str], None] = {}
    for f in funds:
        uniq.setdefault((f["code"], f["scheme_id"]), None)
    prices: dict[tuple[str, str], list] = {}
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(fetch_price, c, s_, start): (c, s_) for c, s_ in uniq}
        done = 0
        for fut in cf.as_completed(futs):
            c = futs[fut]
            try:
                prices[c] = fut.result()
            except Exception as e:  # noqa: BLE001
                if verbose:
                    print(f"  ⚠️ {c} 失敗：{e}", file=sys.stderr)
                prices[c] = []
            done += 1
            if verbose and done % 20 == 0:
                print(f"  … {done}/{len(uniq)}", flush=True)

    dec31 = f"{today.year - 1}-12-31"
    out = []
    for f in funds:
        full = sorted(prices.get((f["code"], f["scheme_id"])) or [])
        hist = full
        if history_days and len(hist) > history_days:
            hist = hist[-history_days:]
        base = None
        for d, p_ in full:
            if d <= dec31:
                base = p_
            else:
                break
        last = full[-1][1] if full else None
        ytd = round((last / base - 1) * 100, 2) if (base and last) else None
        nav = hist[-1][1] if hist else None
        as_of = hist[-1][0] if hist else None
        chg = (round(hist[-1][1] - hist[-2][1], 6) if len(hist) >= 2 else None)
        chg_pct = (round((hist[-1][1] - hist[-2][1]) / hist[-2][1] * 100, 2)
                   if len(hist) >= 2 and hist[-2][1] else None)
        name = f["name"]
        out.append({
            "provider": "BCT 銀聯信託",
            "scheme": f["scheme"],
            "code": f["code"],
            "name": name,
            "currency": "港元",
            "asset_class": f["asset"],
            "asset_class_full": f["asset_full"],
            "unit_class": f["unit_class"],
            "risk": f["risk"],
            "nav": nav,
            "as_of": as_of,
            "change": chg,
            "change_pct": chg_pct,
            "launch": None,
            "cum_return": {"YTD": ytd} if ytd is not None else {},
            "ytd_return": ytd,
            "calendar_returns": {},
            "history": hist,
            "source": BASE + "/zh/mpf-orso/fund-information/fund-prices",
        })
    if with_tech:
        try:
            from mpf_tech import attach_tech
            attach_tech(out)
            if verbose:
                n_ok = sum(1 for f in out if f.get("tech"))
                print(f"  → BCT 技術指標：{n_ok}/{len(out)} 隻有齊 MACD + 頂底", flush=True)
        except Exception as e:  # noqa: BLE001
            if verbose:
                print(f"  ⚠️ BCT 技術指標失敗：{e}", file=sys.stderr)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--history", type=int, default=260,
                    help="保留最近 N 個交易日（0 = 只出最新）")
    ap.add_argument("--no-tech", action="store_true")
    ap.add_argument("--include-orso", action="store_true",
                    help="連 ORSO（職業退休計劃，非強積金）一齊抓")
    args = ap.parse_args()

    t0 = time.time()
    funds = fetch_scheme_list()
    if not args.include_orso:
        funds = [f for f in funds if f.get("scheme_id") != "orso"]
    print(f"【BCT】{len(funds)} 隻（{'7' if args.include_orso else '6'} 個計劃）", flush=True)
    if not funds:
        print("⚠️ BCT 0 隻 → 唔輸出", file=sys.stderr)
        return 1

    # 每一行基金都要 history；同一 code 可能喺多個計劃出現 → cache
    today = dt.date.today()
    start = (today - dt.timedelta(days=int(args.history * 1.6) + 30)).isoformat()
    prev_jan1 = f"{today.year - 1}-01-01"
    if start > prev_jan1:
        start = prev_jan1

    # ⚠ 同 build_funds：(code, scheme_id) 先係唯一 key（見上註釋）
    uniq = {}
    for f in funds:
        uniq.setdefault((f["code"], f["scheme_id"]), None)

    prices: dict[tuple[str, str], list] = {}
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(fetch_price, c, s, start): (c, s) for c, s in uniq}
        done = 0
        for fut in cf.as_completed(futs):
            c = futs[fut]
            try:
                prices[c] = fut.result()
            except Exception as e:  # noqa: BLE001
                print(f"  ⚠️ {c} 失敗：{e}", file=sys.stderr)
                prices[c] = []
            done += 1
            if done % 20 == 0:
                print(f"  … {done}/{len(uniq)}", flush=True)

    dec31 = f"{today.year - 1}-12-31"
    out = []
    for f in funds:
        full = sorted(prices.get((f["code"], f["scheme_id"])) or [])
        hist = full
        if args.history and len(hist) > args.history:
            hist = hist[-args.history:]
        base = None
        for d, p_ in full:
            if d <= dec31:
                base = p_
            else:
                break
        last = full[-1][1] if full else None
        ytd = round((last / base - 1) * 100, 2) if (base and last) else None
        nav = hist[-1][1] if hist else None
        as_of = hist[-1][0] if hist else None
        chg = (round(hist[-1][1] - hist[-2][1], 6) if len(hist) >= 2 else None)
        chg_pct = (round((hist[-1][1] - hist[-2][1]) / hist[-2][1] * 100, 2)
                   if len(hist) >= 2 and hist[-2][1] else None)
        name = f["name"]
        out.append({
            "provider": "BCT 銀聯信託",
            "scheme": f["scheme"],
            "code": f["code"],
            "name": name,
            "currency": "港元",
            "asset_class": f["asset"],
            "asset_class_full": f["asset_full"],
            "unit_class": f["unit_class"],
            "risk": f["risk"],
            "nav": nav,
            "as_of": as_of,
            "change": chg,
            "change_pct": chg_pct,
            "launch": None,
            "cum_return": {"YTD": ytd} if ytd is not None else {},
            "ytd_return": ytd,
            "calendar_returns": {},
            "history": hist,
            "source": BASE + "/zh/mpf-orso/fund-information/fund-prices",
        })

    if not args.no_tech:
        try:
            from mpf_tech import attach_tech
            attach_tech(out)
            n_ok = sum(1 for f in out if f.get("tech"))
            print(f"  → 技術指標：{n_ok}/{len(out)} 隻有齊 MACD + 頂底", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"  ⚠️ 技術指標失敗（照出基本資料）：{e}", file=sys.stderr)

    payload = {
        "generated": dt.datetime.now(dt.timezone(dt.timedelta(hours=8)))
                    .strftime("%Y-%m-%d %H:%M HKT"),
        "count": len(out),
        "providers": ["BCT 銀聯信託"],
        "sources": {"bct": BASE + "/zh/mpf-orso/fund-information/fund-prices"},
        "funds": out,
    }
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
                        encoding="utf-8")
    sz = OUT_FILE.stat().st_size
    n_hist = sum(1 for f in out if f.get("history"))
    print(f"\n✅ BCT {len(out)} 隻（有日線 {n_hist}）→ {OUT_FILE.name}  {sz/1024:.0f} KB  "
          f"({time.time()-t0:.0f} 秒)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
