#!/usr/bin/env python3
"""把 moomoo「北美地區」（LIST20778 / BK20778）做成 StockScope 美股清單入面**一行**

同其他 437 隻股票行完全同一套流程：
    moomoo 日K → pandas DataFrame → screener._row_from_history（形態/評分/共振）
    → _clean_row → _ohlc（160 日）→ _tdx_topbottom → trade.compute_row → profile.compute_profile

輸出：docs/data/list20778.json（一個 row dict），由 build_page.py 喺產生網頁時併入
      latest.json 嘅 rows，令 LIST20778 以一般股票嘅卡片/表格形態出現。

用法：
    python3 moomoo/make_list20778_row.py
    python3 moomoo/make_list20778_row.py --src /home/user/moomoo/LIST20778.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

os.environ.setdefault("STOCK_CACHE", "/tmp/stock-cache")
os.environ.setdefault("AUTOWARM", "0")

import pandas as pd  # noqa: E402

from app import screener as sc  # noqa: E402
from app import profile as prof_mod  # noqa: E402
from app import trade as trade_mod  # noqa: E402
from app.data import drop_unfinished_bar  # noqa: E402
from app.screener import gradeOf  # noqa: E402

from export_daily import _clean_row, _ohlc, _tdx_topbottom  # noqa: E402

TICKER = "LIST20778"
NAME = "北美地區"
OUT = ROOT / "docs" / "data" / "list20778.json"


def to_df(bars: list[dict]) -> pd.DataFrame:
    """moomoo 日K bars → OHLCV DataFrame（DatetimeIndex）。"""
    ts, o, h, l, c, v = [], [], [], [], [], []
    for b in bars:
        try:
            d = pd.Timestamp(int(b["k"]), unit="s", tz="UTC").tz_convert("America/New_York").normalize()
            ts.append(d)
            o.append(float(b["o"]))
            h.append(float(b["h"]))
            l.append(float(b["l"]))
            c.append(float(b["c"]))
            v.append(float(b.get("v") or 0))
        except Exception:
            continue
    df = pd.DataFrame({"Open": o, "High": h, "Low": l, "Close": c, "Volume": v},
                      index=pd.DatetimeIndex(ts, name="Date"))
    return df[~df.index.duplicated(keep="last")].sort_index()


def build_row(df: pd.DataFrame, stats: dict, n_const: int, fetched: str = "") -> dict:
    info = {"shortName": NAME, "longName": f"{NAME}（moomoo 板塊指數）"}
    df = drop_unfinished_bar(df, TICKER)
    r = sc._row_from_history(TICKER, df, info)
    r["type"] = "index"                 # 唔係個股：冇止蝕目標 / 成交額 / 倉位

    # 區塊資訊（不是個股）
    r["name"] = f"{NAME} · 板塊指數"
    r["sector"] = "其他"
    r["market_cap"] = None
    r["l278"] = {                       # 來源資訊（卡片唔顯示，留返俾人查）
        "n_const": n_const,
        "source": "moomoo quote-api",
        "fetched": fetched,
        "stats": stats,
    }

    cr = _clean_row(r)

    o = _ohlc(df)
    if o:
        tb = _tdx_topbottom(df)
        if tb:
            o.update(tb)
        cr["ohlc"] = o

    t = trade_mod.compute_row(cr)
    if t:
        cr.update(t)

    pf = prof_mod.compute_profile(cr)
    if pf:
        cr["prof"] = pf

    # 「板塊指數 · 非個股」標示（append 喺原有警告旗之後，唔覆蓋）
    fl = list(cr.get("flags") or [])
    fl.append(["warn", f"板塊指數 · {n_const:,} 隻成份股聚合 · 非個股"])
    cr["flags"] = fl
    cr["l278"] = r["l278"]
    return cr


def row_from_raw(raw: dict) -> dict:
    """由 fetch_list20778.fetch() 嘅原始 dict 直接產生 row。"""
    return build_row(to_df(raw["kline_day"]["bars"]), raw.get("stats") or {},
                     (raw.get("constituents") or {}).get("n") or 0,
                     raw.get("fetched") or "")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="/home/user/moomoo/LIST20778.json")
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()

    d = json.loads(Path(a.src).read_text(encoding="utf-8"))
    df = to_df(d["kline_day"]["bars"])
    print(f"  日K：{len(df)} 根  {df.index[0].date()} → {df.index[-1].date()}")

    row = build_row(df, d.get("stats") or {},
                    (d.get("constituents") or {}).get("n") or 0,
                    d.get("fetched") or "")

    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(row, ensure_ascii=False, separators=(",", ":")),
                   encoding="utf-8")
    print(f"✅ {out}  ({out.stat().st_size/1024:.0f} KB)")
    print(f"   {row['ticker']} | {row['name']} | {row['price']} ({row['change_pct']}%)")
    print(f"   score {row['score']} | grade {row['grade']} | 形態 {row['pattern_count']} | "
          f"共振 {row.get('resonance_level')} {row.get('resonance_hit')}")
    print(f"   ohlc {len(row['ohlc']['c'])} 日 | prof {'有' if row.get('prof') else '無'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
