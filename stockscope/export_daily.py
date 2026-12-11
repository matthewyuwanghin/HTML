#!/usr/bin/env python3
"""每日資料導出 — GitHub Actions 用。

跑一次掃描，將結果寫成：
  docs/data/latest.json       最新一版（覆蓋）
  docs/data/history/YYYY-MM-DD.json  歷史存檔
  docs/data/index.json        可用日期清單

用法：
    python3 export_daily.py              # 掃全部（455 隻）
    python3 export_daily.py --limit 80   # 只掃頭 80 隻（快）
    python3 export_daily.py --top 50     # 只導出頭 50 名
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

# 一定要喺 import app 之前設，避免寫入 home 目錄
os.environ.setdefault("STOCK_CACHE", "/tmp/stock-cache")
os.environ.setdefault("AUTOWARM", "0")

sys.path.insert(0, str(Path(__file__).parent))

from app import screener as sc          # noqa: E402
from app.screener import gradeOf        # noqa: E402
from app.data import bulk_history       # noqa: E402
from app import market as mkt           # noqa: E402
from app import backtest as bt          # noqa: E402
from app.patterns import get_weights    # noqa: E402
from app.version import VERSION         # noqa: E402
from app.universe import DEFAULT_UNIVERSE  # noqa: E402

# 預設寫入 docs/data（本機 + StockScope 自己嘅 repo）
# GitHub Actions 可設 EXPORT_DIR 覆寫（例如 HTML repo 用 stockscope/data）
_DATA_ROOT = os.environ.get("EXPORT_DIR")
PERIOD_FOR_CHART = "6mo"    # 走勢圖用 6 個月（26 根週線或日線）

OUT = Path(_DATA_ROOT) if _DATA_ROOT else (Path(__file__).parent / "docs" / "data")
HIST = OUT / "history"


def _ohlc(df, n: int = 26) -> dict | None:
    """抽取最近 n 日 OHLC，用緊湊格式（比 SVG 細 8 倍）。

    客戶端用呢啲數字自己畫 K 線，唔使存 SVG。
    """
    try:
        if df is None or len(df) < 5:
            return None
        d = df.tail(n)
        return {
            "o": [round(float(x), 2) for x in d["Open"]],
            "h": [round(float(x), 2) for x in d["High"]],
            "l": [round(float(x), 2) for x in d["Low"]],
            "c": [round(float(x), 2) for x in d["Close"]],
        }
    except Exception:
        return None


def _clean_row(r: dict) -> dict:
    """只保留 GitHub Pages 需要嘅欄位（唔要 candles/spark，太肥）。"""
    return {
        "ticker": r.get("ticker"),
        "name": r.get("name"),
        "type": r.get("type"),
        "price": r.get("price"),
        "change_pct": r.get("change_pct"),
        "score": r.get("score"),
        "tech_score": r.get("tech_score"),
        # screener 唔計 grade（要詳情頁才有），用分數推
        "grade": r.get("grade") or gradeOf(r.get("score") or 0),
        "label_zh": r.get("label_zh"),
        "rsi": r.get("rsi"),
        "volatility": r.get("volatility"),
        "from_high": r.get("from_high"),
        "w52_high": r.get("w52_high"),
        "w52_low": r.get("w52_low"),
        "returns": r.get("returns"),
        "patterns": r.get("patterns"),
        "pattern_count": r.get("pattern_count"),
        "pattern_groups": r.get("pattern_groups"),
        "resonance": r.get("resonance"),
        "weighted_resonance": r.get("weighted_resonance"),
        "resonance_level": r.get("resonance_level"),
        "resonance_hit": r.get("resonance_hit"),
        "market_cap": r.get("market_cap"),
        "sector": r.get("sector"),
        "rank": r.get("rank"),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None,
                    help="最多掃幾多隻（預設全部）")
    ap.add_argument("--top", type=int, default=None,
                    help="只導出頭 N 名（唔影響掃描）")
    ap.add_argument("--no-backtest", action="store_true",
                    help="跳過回測（快好多，但冇預期回報數據）")
    args = ap.parse_args()

    t0 = time.time()
    today = time.strftime("%Y-%m-%d", time.gmtime())
    OUT.mkdir(parents=True, exist_ok=True)
    HIST.mkdir(parents=True, exist_ok=True)

    tickers = DEFAULT_UNIVERSE[: args.limit] if args.limit else DEFAULT_UNIVERSE
    print(f"[1/3] 掃描 {len(tickers)} 隻股票 …", flush=True)

    data = sc.screen(tickers, force=True)
    rows = data.get("rows", [])
    print(f"      ✅ {len(rows)} 隻有評分，{len(data.get('errors', []))} 隻失敗",
          flush=True)

    # 行業分類（如果快取有）
    try:
        n_sec = mkt.load_sector_cache()
        print(f"      ✅ 已載入 {n_sec} 隻股票嘅行業分類", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"      ⚠️ 行業分類載入失敗：{e}", flush=True)

    for r in rows:
        r["sector"] = mkt._sector_of(r["ticker"]) if hasattr(mkt, "_sector_of") else None

    # ---- 回測（可選）
    bt_summary = None
    if not args.no_backtest:
        print("[2/3] 跑回測 …", flush=True)
        try:
            report = bt.run_backtest(tickers)
            bt.save_cache(report)
            bt.record_grades(report)
            w = bt.apply_weights(refresh=False)
            bt_summary = {
                "baseline": report.get("baseline"),
                "resonance": report.get("resonance"),
                "top_patterns": sorted(
                    report.get("patterns", []),
                    key=lambda p: -(p.get("d20", {}).get("median") or -999),
                )[:15],
                "grades": {g: sum(1 for p in report.get("patterns", [])
                                  if p.get("grade") == g)
                           for g in ("A", "B", "C", "D", "?")},
                "weights": w.get("weights") or get_weights(),
            }
            print(f"      ✅ 回測完成，權重已更新", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"      ⚠️ 回測失敗（唔影響主流程）：{e}", flush=True)
    else:
        print("[2/3] 跳過回測", flush=True)

    # ---- 寫檔
    print("[3/3] 寫入 JSON …", flush=True)
    # 抽取 OHLC（走勢圖用）
    hist = bulk_history([r["ticker"] for r in rows], period=PERIOD_FOR_CHART) \
        if rows else {}
    payload_rows = []
    for r in rows:
        cr = _clean_row(r)
        o = _ohlc(hist.get(r["ticker"]))
        if o:
            cr["ohlc"] = o
        payload_rows.append(cr)
    if args.top:
        payload_rows = payload_rows[: args.top]

    payload = {
        "generated": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()),
        "date": today,
        "version": VERSION,
        "universe": len(tickers),
        "scored": len(payload_rows),
        "errors": len(data.get("errors", [])),
        "weights": get_weights(),
        "backtest": bt_summary,
        "sectors": mkt.sector_heatmap(tickers) if not args.no_backtest else None,
        "rows": payload_rows,
    }

    (OUT / "latest.json").write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8")
    sz = (OUT / "latest.json").stat().st_size
    print(f"      ✅ latest.json  {sz / 1024:.0f} KB", flush=True)

    (HIST / f"{today}.json").write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8")

    # index.json：可用日期清單
    dates = sorted((p.stem for p in HIST.glob("*.json")), reverse=True)
    (OUT / "index.json").write_text(
        json.dumps({"dates": dates, "latest": today, "version": VERSION},
                   ensure_ascii=False, indent=2),
        encoding="utf-8")
    print(f"      ✅ index.json  {len(dates)} 個日期", flush=True)

    elapsed = time.time() - t0
    print(f"\n完成，用咗 {elapsed:.0f} 秒", flush=True)
    print(f"輸出：{OUT}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
