#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""StockScope · MPF 全受託人數據（積金局 MPFA 官方）

現時 mpf.json 只有宏利 + 永明（60 隻）。呢個 script 用積金局官方
「強積金基金平台」嘅基金資訊表，一次過攞齊所有受託人（11 間 /
24 個計劃 / 453 隻成分基金），再加上官方每月單位價格做 NAV。

數據源（都是官方、公開、唔使登入）：
  1. 基金資訊表（XLSX）— 計劃 / 受託人 / 基金類別 / 推出日期 /
     基金規模 / 風險級別 / 基金開支比率 / 曆年回報 2021–2025
     https://mfp.mpfa.org.hk/tch/mpp_download_excel.jsp
  2. 每月強積金成分基金單位價格（XLS）— 全部基金嘅月底單位價格
     https://www.mpfa.org.hk/info-centre/fund-information/monthly-fund-price/

用法：
    python3 fetch_mpf_all.py                 # 最新月份價格
    python3 fetch_mpf_all.py --months 12     # 最多攞最近 12 個月（可做月度走勢）
    python3 fetch_mpf_all.py --no-rich       # 唔合并宏利/永明嘅每日 history

輸出：mpf.json（同 export_daily.py 用同一個 EXPORT_DIR）
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime as dt
import io
import json
import os
import pathlib
import re
import sys
import time

import openpyxl
import pandas as pd
from curl_cffi import requests as cffi

HERE = pathlib.Path(__file__).resolve().parent

_DATA_ROOT = os.environ.get("EXPORT_DIR")
if _DATA_ROOT:
    OUT_FILE = pathlib.Path(_DATA_ROOT) / "mpf.json"
    RICH_FILE = pathlib.Path(_DATA_ROOT) / "mpf_rich.json"
else:
    OUT_FILE = HERE.parent / "docs" / "data" / "mpf.json"
    RICH_FILE = HERE.parent / "docs" / "data" / "mpf_rich.json"

INFO_URL = "https://mfp.mpfa.org.hk/tch/mpp_download_excel.jsp"
MONTHLY_PAGE = ("https://www.mpfa.org.hk/info-centre/fund-information/"
                "monthly-fund-price/monthly-unit-prices-of-mpf-constituent-funds")

UA = {"impersonate": "chrome120", "timeout": 25}


def _get_retry(url: str, tries: int = 3):
    """GET + retry — MPFA 間中會 timeout（runner 網絡），唔好一次唔得就放棄。

    timeout 25 秒（檔案細，正常 1–4 秒回），最多試 3 次，間隔 5 / 10 秒。
    """
    last: Exception | None = None
    for i in range(tries):
        try:
            r = cffi.get(url, **UA)
            r.raise_for_status()
            return r
        except Exception as e:  # noqa: BLE001
            last = e
            if i < tries - 1:
                print(f"      ⚠️ {url.rsplit('/', 1)[-1]} 第 {i + 1} 次失敗"
                      f"（{type(e).__name__}），等 {5 * (i + 1)} 秒再試…",
                      file=sys.stderr, flush=True)
                time.sleep(5 * (i + 1))
    raise last  # type: ignore[misc]

# 兩個來源有用唔同寫法：MPFA 資訊表用「滙」(U+6ED9)，月度價格用「匯」(U+532F)
_CHAR_FIX = {
    "滙": "匯",   # 滙豐 / 匯豐
    "滙": "匯",
    "恆": "恒",   # 恆生 / 恒生
    "－": "-",
    "—": "-",
    "–": "-",
    "（": "(",
    "）": ")",
}

ASSET_MAP = [
    ("股票基金", "股票"),
    ("混合資產基金", "混合資產"),
    ("債券基金", "債券"),
    ("貨幣市場基金", "貨幣市場"),
    ("保證基金", "保證"),
    ("強積金保守基金", "強積金保守"),
    ("預設投資策略", "預設投資策略"),
    ("其他基金", "其他"),
]


def _asset(cat: str, name: str = "") -> str:
    # BCT 計劃用合併類別「債券/貨幣市場基金」，要靠基金名分開
    if "債券/貨幣市場" in cat:
        return "債券" if "債券" in name else "貨幣市場"
    for k, v in ASSET_MAP:
        if k in cat:
            return v
    return "其他"


def _num(x) -> float | None:
    """'2,985.77' / 'n.a.' / 5.82 → float"""
    if x is None:
        return None
    s = str(x).strip().replace(",", "")
    if not s or s.lower() in ("n.a.", "na", "-", "—", ""):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _norm(s) -> str:
    """正規化（用嚟跨來源配對）"""
    s = str(s or "")
    for a, b in _CHAR_FIX.items():
        s = s.replace(a, b)
    s = re.sub(r"[\s*#]+", "", s)      # 去掉空白 + 腳註符號
    s = s.rstrip("^")
    return s.lower()


def _pkey(provider) -> str:
    """'永明 Sun Life' / '永明' → '永明'"""
    return re.split(r"\s+", str(provider or "").strip())[0]


_CLASS_RE = re.compile(r"[- ]*([ABC])類?(?:單位)?$")


def _split_class(name) -> tuple[str, str]:
    """'永明強積金保守基金 - A類' → ('永明強積金保守基金', 'A')"""
    s = str(name or "").strip()
    m = _CLASS_RE.search(s)
    if m:
        return s[:m.start()].strip(), m.group(1)
    return s, ""


def fetch_info() -> list[dict]:
    """積金局基金資訊表 → 453 隻"""
    r = _get_retry(INFO_URL)
    wb = openpyxl.load_workbook(io.BytesIO(r.content), read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]
    rows = list(ws.iter_rows(values_only=True))
    hdr = [str(h).replace("\n", " ").strip() for h in rows[13]]
    out = []
    for x in rows[14:]:
        if not x[0] or not str(x[0]).strip():
            continue
        d = {hdr[i]: ("" if c is None else str(c).replace("\r\n", "").strip())
             for i, c in enumerate(x)}
        cat = d.get("基金類別", "")
        out.append({
            "scheme": d.get("計劃", ""),
            "name": d.get("成分基金", ""),
            "provider": d.get("受託人", ""),
            "asset_class_full": cat,
            "asset": _asset(cat, d.get("成分基金", "")),
            "launch": d.get("推出日期", ""),
            "size_mhkd": _num(d.get("基金規模 (百萬港元)")),
            "risk_level": _num(d.get("風險級別")),
            "fer": _num(d.get("最近期基金 開支比率(%)")),
            "calendar_returns": {
                y: _num(d.get(f"曆年回報 (%) -  {y}")) for y in
                ("2025", "2024", "2023", "2022", "2021")
            },
        })
    return out


def _prev_info() -> list[dict]:
    """資訊表抓唔到時（MPFA 對 runner IP 間中 timeout），用 repo 入面
    舊 mpf.json 嘅基金做底 — 欄位同 fetch_info() 產出一致。
    只供 scope=mpf3 用（舊檔淨係 3 間），scope=all 唔好用，會縮水。"""
    if not OUT_FILE.exists():
        return []
    try:
        prev = json.loads(OUT_FILE.read_text(encoding="utf-8")).get("funds", [])
    except Exception:  # noqa: BLE001
        return []
    keys = ("scheme", "name", "provider", "asset_class_full", "asset",
            "launch", "size_mhkd", "risk_level", "fer", "calendar_returns")
    out = []
    for f in prev:
        if f.get("scheme") and f.get("name"):
            row = {k: f.get(k) for k in keys}
            row["asset"] = _asset(row.get("asset_class_full") or "", row.get("name") or "")
            out.append(row)
    return out


def monthly_links(limit: int = 1) -> list[tuple[str, str]]:
    """由 MPFA 每月價格頁搵最近 limit 個 consolidated_list 檔案"""
    r = _get_retry(MONTHLY_PAGE)
    links = sorted(set(re.findall(r'href="([^"]*consolidated_list_for_[^"]+\.xls)"',
                                  r.text)))

    def key(u: str):
        m = re.search(r"consolidated_list_for_([a-z]{3})_(\d{2})", u)
        if not m:
            return (0, 0)
        mon = ["jan", "feb", "mar", "apr", "may", "jun",
               "jul", "aug", "sep", "oct", "nov", "dec"].index(m.group(1)) + 1
        return (int(m.group(2)), mon)

    links.sort(key=key)
    out = []
    for u in links[-limit:]:
        tag = re.search(r"consolidated_list_for_([a-z]{3}_\d{2})", u).group(1)
        out.append((u if u.startswith("http") else "https://www.mpfa.org.hk" + u, tag))
    return out


def fetch_month(link: str) -> dict[tuple[str, str], float]:
    """每月單位價格 XLS → {(正規化計劃, 正規化基金): 單位價格}（中文版行）

    ⚠️ 一定要用 (計劃, 基金) 做 key —— 好多基金唔同計劃同名
    （例如「65歲後基金」幾乎每間受託人都有），淨用名字會互相覆蓋。
    """
    r = _get_retry(link)
    df = pd.read_excel(io.BytesIO(r.content), header=None, skiprows=7)
    df = df.ffill()
    zh = df[df[2].astype(str).str.contains(r"[一-鿿]", na=False)]
    out: dict[tuple[str, str], float] = {}
    for _, row in zh.iterrows():
        scheme = str(row[1]).strip()
        name = str(row[2]).strip()
        price = _num(row[3])
        if name and scheme and price is not None:
            out[(_norm(scheme), _norm(name))] = price
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--months", type=int, default=1,
                    help="攞最近幾多個月份嘅單位價格（預設 1；>1 可做月度走勢）")
    ap.add_argument("--no-rich", action="store_true",
                    help="唔合并 mpf_rich.json（宏利/永明每日 history + tech）")
    ap.add_argument("--scope", choices=["all", "mpf3"], default="all",
                    help="all=全市場（預設）；mpf3=只出宏利/永明/BCT 3 間（BCT 用官網每日數據）")
    ap.add_argument("--history", type=int, default=260,
                    help="mpf3 時 BCT 每日數據保留日數（預設 260）")
    ap.add_argument("--no-tech", action="store_true")
    args = ap.parse_args()

    t0 = time.time()
    print("[1/3] 積金局基金資訊表 + [2/3] 每月單位價格（並行抓取）…", flush=True)
    nav_latest: dict[tuple[str, str], float] = {}
    nav_hist: dict[tuple[str, str], list] = {}

    def _one(lt: tuple[str, str]) -> tuple[str, dict]:
        link, tag = lt
        try:
            return tag, fetch_month(link)
        except Exception as e:  # noqa: BLE001
            print(f"      ⚠️ {tag} 抓唔到（{type(e).__name__}）— 跳過此月",
                  file=sys.stderr, flush=True)
            return tag, {}

    info_fallback = False
    # 資訊表喺 background 抓；12 個月價格同時並行下載（ex.map 保證順序，
    # nav_latest 仍係最新一期）。資訊表 timeout 都唔使等埋月份先知結果，
    # 抓唔到就用 repo 入面舊 mpf.json 做底（只限 mpf3）。
    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        info_fut = ex.submit(fetch_info)
        try:
            links = monthly_links(args.months)
        except Exception as e:  # noqa: BLE001
            print(f"      ⚠️ 每月價格頁抓唔到（{type(e).__name__}）"
                  f"— 淨用資訊表 + rich 數據", file=sys.stderr, flush=True)
            links = []
        for tag, m in ex.map(_one, links):
            if not m:
                continue
            print(f"      ✅ {tag}: {len(m)} 隻", flush=True)
            for k, v in m.items():
                nav_hist.setdefault(k, []).append((tag, v))
            nav_latest = m          # 最後（最新）一期覆蓋
        try:
            info = info_fut.result()
            print(f"      ✅ 資訊表 {len(info)} 隻基金", flush=True)
        except Exception as e:  # noqa: BLE001
            info = _prev_info() if args.scope == "mpf3" else []
            if not info:
                raise
            info_fallback = True
            print(f"      ⚠️ 資訊表抓唔到（{type(e).__name__}）— 用舊 mpf.json "
                  f"{len(info)} 隻做底，照常合併 rich + 每月價格",
                  file=sys.stderr, flush=True)

    print("[3/3] 合併 + 寫檔 …", flush=True)
    # 宏利/永明嘅每日 history + tech（若存在）
    rich_by_key: dict[tuple[str, str], list[dict]] = {}
    rich_funds: list[dict] = []
    rich_generated = ""
    if not args.no_rich and RICH_FILE.exists():
        try:
            _rich_doc = json.loads(RICH_FILE.read_text(encoding="utf-8"))
            rich_funds = _rich_doc.get("funds", [])
            rich_generated = str(_rich_doc.get("generated", ""))
            for f in rich_funds:
                base, _cls = _split_class(f.get("name"))
                rich_by_key.setdefault((_pkey(f.get("provider")), _norm(base)), []).append(f)
            n = sum(len(v) for v in rich_by_key.values())
            print(f"      ✅ 讀到 {n} 隻富含數據（宏利/永明）", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"      ⚠️ 讀取 rich 失敗：{e}", file=sys.stderr)

    funds = []
    n_nav = n_hist = n_rich = 0
    for d in info:
        key = (_norm(d["scheme"]), _norm(d["name"]))
        rec = dict(d)
        rec["nav"] = nav_latest.get(key)
        h = nav_hist.get(key) or []
        if h:
            rec["nav_months"] = h
            n_hist += 1
        if rec["nav"] is not None:
            n_nav += 1

        # 搵返宏利/永明嘅每日數據
        base, cls = _split_class(d["name"])
        cands = rich_by_key.get((_pkey(d["provider"]), _norm(base)), [])
        pick = None
        if cands:
            if cls and len(cands) > 1:
                for c in cands:
                    code = str(c.get("code") or "")
                    if code.rsplit("-", 1)[-1].upper() == cls:
                        pick = c
                        break
            pick = pick or cands[0]
        if pick:
            for k in ("code", "history", "tech", "change", "change_pct",
                      "cum_return", "ytd_return", "risk", "objective", "source",
                      "as_of", "nav", "nav_date"):
                if pick.get(k) not in (None, ""):
                    rec[k] = pick[k]
            rec["rich"] = True
            n_rich += 1
        funds.append(rec)

    # 已終止 / 合併嘅基金：官方清單仍然列出，但全境報價歸零、冇 NAV 可拾。
    # DHK121 宏利MPF利息基金 —— Manulife 名稱帶「***」、priceHistory 全為 0.0、
    # asOfDate 停喺 2025-09-01，MPFA 亦冇每月單位價格 → 直接剔除。
    DROP_CODES = {"DHK121"}
    n_drop = sum(1 for f in funds if f.get("code") in DROP_CODES)
    if n_drop:
        funds = [f for f in funds if f.get("code") not in DROP_CODES]
        print(f"      ⚠️ 剔除已終止基金 {n_drop} 隻（{', '.join(sorted(DROP_CODES))}）", flush=True)

    # ── mpf3：只留宏利 / 永明 / BCT，BCT 用官網每日數據（134 隻）──
    if args.scope == "mpf3":
        allow = ("宏利", "永明", "BCT")

        def _in(p: str) -> bool:
            return any(k in str(p or "") for k in allow)

        funds = [f for f in funds if _in(f.get("provider"))]
        if info_fallback:
            funds = [f for f in funds
                     if "BCT" not in str(f.get("provider") or "")]
        n_before = len(funds)
        try:
            # rich 入面嘅 BCT（fetch_mpf.py 啱啱抓完，形狀同 build_funds 一致，
            # 差嘅欄位由下面補充迴圈填返）— 夠新先 reuse，慳返 ~21 秒；
            # rich 太舊 / 冇 rich 就照舊即時抓 BCT 官網。
            bct: list[dict] = []
            bct_src = "官網即時抓取"
            if rich_funds and not args.no_rich:
                try:
                    _gen = dt.datetime.strptime(
                        rich_generated, "%Y-%m-%d %H:%M HKT").replace(
                        tzinfo=dt.timezone(dt.timedelta(hours=8)))
                    _age = (dt.datetime.now(
                        dt.timezone(dt.timedelta(hours=8))) - _gen).total_seconds()
                except Exception:  # noqa: BLE001
                    _age = 1e9
                if _age < 3 * 3600:
                    bct = [dict(f) for f in rich_funds
                           if "BCT" in str(f.get("provider") or "")]
                    if bct:
                        bct_src = "reuse rich"
            if not bct:
                from fetch_bct import build_funds
                bct = build_funds(args.history, not args.no_tech, verbose=False)
            # 用積金局官方「曆年回報 / 推出日期 / 風險級別 / 開支比率」補 BCT
            # （BCT 官網 servlet 唔出呢啲，但積金局基金資訊表有齊）
            def _nkey(x):
                x = re.sub(r"[-—－–\s（）()「」]", "", str(x))
                m = re.search(r"(?:單位類別([A-Z])|([A-Z])類單位)$", x)
                return (re.sub(r"(單位類別[A-Z]|[A-Z]類單位)$", "", x),
                        (m.group(1) or m.group(2)) if m else "")
            def _skey(x):
                return re.sub(r"[^0-9A-Za-z一-鿿]", "", str(x))
            mpfa_bct = [d for d in info if "BCT" in str(d.get("scheme") or "")]
            n_cal = 0
            for f in bct:
                if not f.get("asset"):
                    f["asset"] = _asset(f.get("asset_class_full") or "", f.get("name") or "")
                n, cls = _nkey(f.get("name"))
                if not cls and f.get("unit_class"):
                    # BCT build_funds 嘅名冇單位類別後綴（例如「景順亞洲股票基金」），
                    # 要靠 unit_class 欄位（H/I/A/D）揀啱 MPFA 嗰個類別；
                    # 淨靠名會攞到第一個候選（A/D 類）嘅曆年回報/FER/規模，錯晒成個類別
                    cls = str(f.get("unit_class") or "").strip().upper()
                c = [d for d in mpfa_bct
                     if _nkey(d.get("name"))[0] == n
                     and (_skey(d.get("scheme")) in _skey(f.get("scheme"))
                          or _skey(f.get("scheme")) in _skey(d.get("scheme")))]
                if len(c) > 1 and cls:
                    c2 = [d for d in c if _nkey(d.get("name"))[1] == cls]
                    if c2:
                        c = c2
                if not c:
                    continue
                d = c[0]
                cr = {y: v for y, v in (d.get("calendar_returns") or {}).items()
                      if v is not None}
                if cr and not (f.get("calendar_returns") or {}):
                    f["calendar_returns"] = cr
                    n_cal += 1
                for k in ("launch", "risk_level", "fer", "size_mhkd"):
                    if f.get(k) in (None, "") and d.get(k) not in (None, ""):
                        f[k] = d[k]
            print(f"      ✅ BCT（{bct_src}）{len(bct)} 隻 + 積金局曆年回報 {n_cal} 隻", flush=True)
            funds += bct
        except Exception as e:  # noqa: BLE001
            print(f"      ⚠️ BCT 抓取失敗：{e}", file=sys.stderr)
        print(f"      → mpf3：{n_before}（宏利/永明）+ BCT = {len(funds)} 隻", flush=True)

    payload = {
        "generated": dt.datetime.now(dt.timezone(dt.timedelta(hours=8)))
                    .strftime("%Y-%m-%d %H:%M HKT"),
        "count": len(funds),
        "providers": sorted({f["provider"] for f in funds if f["provider"]}),
        "schemes": sorted({f["scheme"] for f in funds if f["scheme"]}),
        "sources": {
            "mpfa_fund_info": INFO_URL,
            "mpfa_monthly_price": MONTHLY_PAGE,
            "bct": "https://www.bcthk.com/zh/mpf-orso/fund-information/fund-prices",
        },
        "funds": funds,
    }
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(json.dumps(payload, ensure_ascii=False,
                                   separators=(",", ":")), encoding="utf-8")
    sz = OUT_FILE.stat().st_size
    n_nav = sum(1 for f in funds if f.get("nav") is not None)
    n_hist = sum(1 for f in funds if f.get("nav_months"))
    n_rich = sum(1 for f in funds if f.get("history") or f.get("tech"))
    print(f"\n✅ {len(funds)} 只基金（有 NAV {n_nav}、有月度走勢 {n_hist}、"
          f"有每日數據 {n_rich}；scope={args.scope}）→ {OUT_FILE.name}  {sz/1024:.0f} KB"
          f"  ({time.time()-t0:.0f} 秒)")
    if not funds:
        print("⚠️ 0 隻基金 → 保留舊 mpf.json，唔覆蓋", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
