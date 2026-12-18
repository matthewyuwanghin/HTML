#!/usr/bin/env python3
"""抓 moomoo「北美地區」（LIST20778 / BK20778，plateId 10100776）嘅數據。

呢個係 moomoo / 富途牛牛嘅**板塊指數**（1,548 隻美股成份股聚合，基準 2023-01-03 = 1000），
唔係個別股票，所以唔會加入美股 universe；只係抓到數據後做成清單入面一行。

用嘅 API（全部唔使登入，只要 signed `quote-token`）
────────────────────────────────────────────────
  GET https://www.moomoo.com/quote-api/quote-v2/get-kline
      params: stockId=10100776  marketType=2  type=2（日K）  itemCount=1000
  GET https://www.moomoo.com/quote-api/quote-v2/get-plate-stock
      params: plateId=10100776  page  pageSize=100

  quote-token = sha256( hmac_sha512(params_json, "quote_web")[:10] )[:10]
  params_json = json.dumps({k: str(v)}, separators=(",", ":"), ensure_ascii=False)
  必需 header：quote-token、futu-x-csrf-token（= cookie csrfToken）

用法
────
    python3 moomoo/fetch_list20778.py                 # 抓 + 出 docs/data/list20778.json
    python3 moomoo/fetch_list20778.py --raw /tmp/x.json --row docs/data/list20778.json
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import sys
import time
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

BASE = "https://www.moomoo.com/quote-api/quote-v2"
PAGE_URL = "https://www.moomoo.com/quote/us/LIST20778"
PLATE_ID = 10100776          # 「北美地區」板块
STOCK_ID = 10100776
MARKET_TYPE = 2

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

DEFAULT_RAW = "/tmp/LIST20778.json"
DEFAULT_ROW = ROOT / "docs" / "data" / "list20778.json"


# ------------------------------------------------------------------ 認證
def _sign(params: dict) -> str:
    payload = json.dumps({k: str(v) for k, v in params.items()},
                         separators=(",", ":"), ensure_ascii=False)
    t = hmac.new(b"quote_web", payload.encode("utf-8"), hashlib.sha512).hexdigest()
    return hashlib.sha256(t[:10].encode("utf-8")).hexdigest()[:10]


def _session() -> requests.Session:
    s = requests.Session()
    s.headers.update({
        "User-Agent": UA,
        "Accept": "application/json, text/plain, */*",
        "Referer": PAGE_URL,
        "Origin": "https://www.moomoo.com",
    })
    # 先開一次頁面攞 csrf cookie（同一個 session 之後先 call API）
    s.get(PAGE_URL, timeout=25)
    return s


def _csrf(s: requests.Session) -> str:
    for c in s.cookies:
        if c.name == "csrfToken":
            return c.value
    return ""


def _get(s: requests.Session, path: str, params: dict, tries: int = 3) -> dict:
    h = {"quote-token": _sign(params), "futu-x-csrf-token": _csrf(s)}
    last = None
    for i in range(tries):
        try:
            r = s.get(f"{BASE}/{path}", params=params, headers=h, timeout=30)
            if r.status_code == 200:
                d = r.json()
                if d.get("code") == 0:
                    return d.get("data") or {}
                last = f"code={d.get('code')} msg={d.get('msg')}"
            else:
                last = f"http {r.status_code}"
        except Exception as e:  # noqa: BLE001
            last = str(e)
        time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"{path} 失敗：{last}")


# ------------------------------------------------------------------ 數據
def fetch_kline(s: requests.Session, item_count: int = 1000) -> list[dict]:
    """日K。⚠ 週期 param 係 `type`（2=日K），唔係 klineType。"""
    d = _get(s, "get-kline", {"stockId": STOCK_ID, "marketType": MARKET_TYPE,
                              "type": 2, "itemCount": item_count})
    bars = d.get("list") or d.get("bars") or []
    if not bars:
        raise RuntimeError("get-kline 冇回應資料")
    return bars


def fetch_constituents(s: requests.Session, page_size: int = 100) -> tuple[list[dict], int]:
    """逐頁攞板块成份股，回傳 (成份股, API 聲稱嘅 total)。"""
    rows: list[dict] = []
    total = 0
    page = 1
    while True:
        d = _get(s, "get-plate-stock", {"plateId": PLATE_ID, "page": page,
                                        "pageSize": page_size})
        lst = d.get("list") or []
        rows.extend(lst)
        pg = d.get("pagination") or {}
        total = int(pg.get("total") or total or 0)
        if not lst or len(rows) >= total:
            break
        page += 1
        time.sleep(0.25)
    return rows, total


def _quote_from_bars(bars: list[dict]) -> dict:
    """從最近一根日K推報價（moomoo 唔比板块用 get-stock-quote）。"""
    def f(x):
        try:
            return float(x)
        except (TypeError, ValueError):
            return None

    last, prev = bars[-1], bars[-2] if len(bars) > 1 else bars[-1]
    c, pc = f(last.get("c")), f(prev.get("c"))
    chg = (c - pc) if (c is not None and pc is not None) else None
    return {
        "最新價": None if c is None else f"{c:,.3f}",
        "漲跌": None if chg is None else f"{'+' if chg >= 0 else ''}{chg:,.3f}",
        "漲跌幅": None if (chg is None or not pc) else f"{chg / pc * 100:+.2f}%",
        "最高": last.get("h"),
        "最低": last.get("l"),
        "今開": last.get("o"),
        "昨收": prev.get("c"),
        "成交量": last.get("v"),
        "成交額": last.get("t"),
        "資料時間": "",
    }


def _stats(bars: list[dict]) -> dict:
    import datetime as dt

    def day(b):
        return (dt.datetime.fromtimestamp(int(b["k"]), dt.timezone.utc)
                - dt.timedelta(hours=5)).strftime("%Y-%m-%d")

    closes = [float(b["c"]) for b in bars if b.get("c")]
    last252 = bars[-252:]
    hi = max(float(b["h"]) for b in last252 if b.get("h"))
    lo = min(float(b["l"]) for b in last252 if b.get("l"))
    return {
        "基准日": day(bars[0]),
        "基准值": float(bars[0]["o"]),
        "最新日": day(bars[-1]),
        "最新收": float(bars[-1]["c"]),
        "52週最高": hi,
        "52週最低": lo,
        "日線數": len(bars),
    }


def fetch() -> dict:
    s = _session()
    bars = fetch_kline(s)
    const, total = fetch_constituents(s)
    return {
        "plate": "北美地區 (BK20778 / LIST20778)",
        "plateId": PLATE_ID,
        "fetched": time.strftime("%Y-%m-%d %H:%M HKT", time.gmtime(time.time() + 8 * 3600)),
        "kline_day": {"n": len(bars), "bars": bars},
        "constituents": {"n": len(const), "total": total, "rows": const},
        "quote": _quote_from_bars(bars),
        "stats": _stats(bars),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=DEFAULT_RAW, help="原始 JSON 輸出路徑")
    ap.add_argument("--row", default=str(DEFAULT_ROW), help="美股清單用嘅 row 輸出路徑")
    ap.add_argument("--no-row", action="store_true", help="唔好產生 row（只抓原始數據）")
    a = ap.parse_args()

    d = fetch()
    print(f"  日K {d['kline_day']['n']} 根  成份股 {d['constituents']['n']} 隻  "
          f"（{d['fetched']}）")

    raw = Path(a.raw)
    raw.parent.mkdir(parents=True, exist_ok=True)
    raw.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")),
                   encoding="utf-8")
    print(f"✅ 原始：{raw}  ({raw.stat().st_size/1024/1024:.1f} MB)")

    if a.no_row:
        return 0

    from moomoo.make_list20778_row import row_from_raw
    row = row_from_raw(d)
    out = Path(a.row)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(row, ensure_ascii=False, separators=(",", ":")),
                   encoding="utf-8")
    print(f"✅ row：{out}  ({out.stat().st_size/1024:.0f} KB)")
    print(f"   {row['ticker']} | {row['name']} | {row['price']} ({row['change_pct']:.2f}%)"
          f" | {row['score']:.0f} 分 {row['grade']} | {row['pattern_count']} 形態")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
