#!/usr/bin/env python3
"""Build StockScope JP data from real yfinance history for Japanese tickers."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent
os.environ.setdefault("EXPORT_DIR", str(HERE / "data"))
os.environ.setdefault("STOCK_CACHE", "/tmp/stock-cache-jp")
os.environ.setdefault("AUTOWARM", "0")
os.environ.setdefault("CACHE_TTL", "3600")
os.environ.setdefault("MPLCONFIGDIR", "/tmp/mplconfig-stockscope-jp")
Path(os.environ["MPLCONFIGDIR"]).mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
import export_daily as ed  # noqa: E402
from app import backtest as bt  # noqa: E402
from app import data as data_mod  # noqa: E402
from app import market as mkt  # noqa: E402
from app import profile as prof_mod  # noqa: E402
from app import quality  # noqa: E402
from app import screener as sc  # noqa: E402
from app import trade as trade_mod  # noqa: E402
from app.patterns import get_weights, set_weights, weighted_resonance  # noqa: E402
from app.universe import DEFAULT_UNIVERSE, JP_COMPANY_NAMES  # noqa: E402
from app.version import VERSION  # noqa: E402
from local_charts import render_chart_webp  # noqa: E402

OUT = Path(os.environ["EXPORT_DIR"])
HIST = OUT / "history"
CHARTS_DIR = OUT / "charts"
CHARTS_MANIFEST = CHARTS_DIR / "index.json"
BENCHMARK = "1306.T"
FALLBACK_FILE = HERE / "backtest_fallback.json"

# Use the curated Chinese names and a Japanese benchmark throughout.
sc._NAMES.update(JP_COMPANY_NAMES)
sc._FALLBACK_NAMES = dict(JP_COMPANY_NAMES)
mkt.BENCHMARK = BENCHMARK


def _fallback_backtest() -> tuple[dict | None, dict]:
    """Reuse the last successful JP backtest shipped with this site."""
    try:
        data = json.loads(FALLBACK_FILE.read_text(encoding="utf-8"))
        return data.get("backtest"), data.get("weights") or get_weights()
    except Exception:
        return None, get_weights()


def _run_backtest(tickers: list[str]) -> tuple[dict | None, dict]:
    try:
        print("[2/5] 跑日股形態回測 …", flush=True)
        bt.STEP = 10
        report = bt.run_backtest(tickers, period="2y")
        bt.save_cache(report)
        bt.record_grades(report)
        w = bt.apply_weights(refresh=False)
        summary = {
            "baseline": report.get("baseline"),
            "resonance": report.get("resonance"),
            "top_patterns": sorted(
                report.get("patterns", []),
                key=lambda p: -(p.get("d20", {}).get("median") or -999),
            )[:15],
            "pattern_stats": [
                {"pattern": p.get("pattern"), "name_zh": p.get("name_zh"),
                 "d10": {"win": (p.get("d10") or {}).get("win"),
                         "n": (p.get("d10") or {}).get("n")}}
                for p in report.get("patterns", []) if p.get("pattern")
            ],
            "grades": {g: sum(1 for p in report.get("patterns", [])
                              if p.get("grade") == g)
                       for g in ("A", "B", "C", "D", "?")},
            "weights": w.get("weights") or get_weights(),
        }
        print("      ✅ 日股回測完成", flush=True)
        return summary, summary["weights"]
    except Exception as exc:  # noqa: BLE001
        print(f"      ⚠️ 日股回測失敗，改用上次日股回測權重：{exc}", flush=True)
        return _fallback_backtest()


def _repair(hist: dict) -> dict[str, list[str]]:
    """補返 Yahoo 漏咗嘅交易日。回傳「一日升跌」唔可信嘅 {ticker: [缺咗嘅 MM-DD]}。"""
    snaps = quality.load_snapshots(
        [OUT / "latest.json", *sorted(HIST.glob("*.json"), reverse=True)[:10]])
    before = {t: set(df.index.date) for t, df in hist.items()}
    unresolved = quality.repair_gaps(
        hist, snaps, refetch=lambda t: data_mod.get_history(t, period=sc.PERIOD, refresh=True))
    for t, df in hist.items():
        added = sorted(set(df.index.date) - before[t])
        if added:
            print(f"      🔧 {t} 補返 {', '.join(d.isoformat() for d in added)}", flush=True)
    broken = {}
    for t, days in unresolved.items():
        print(f"      ⚠️ {t} 仍然缺 {', '.join(d.isoformat() for d in days)}", flush=True)
        dates = hist[t].index.date
        late = [d for d in days if len(dates) > 1 and d > dates[-2]]
        if late:
            broken[t] = [d.strftime("%m-%d") for d in late]
    return broken


def _streak(cond: list[bool]) -> int:
    n = 0
    for x in reversed(cond):
        if x:
            n += 1
        else:
            break
    return n


def _cross_ago(a: list, b: list) -> int | None:
    ago = None
    for i in range(1, min(len(a), len(b))):
        if a[i] is None or b[i] is None or a[i - 1] is None or b[i - 1] is None:
            continue
        if a[i - 1] < b[i - 1] and a[i] >= b[i]:
            ago = len(a) - 1 - i
    return ago


def _pattern_seed_age(name: str, row: dict) -> int:
    """首次部署時用可得嘅 OHLC 訊號估形態年齡，之後每日用持久 state 追蹤。"""
    o = row.get("ohlc") or {}
    c = o.get("c") or []
    try:
        if name == "MACD Crossover" and o.get("m") and o.get("sg"):
            return _cross_ago(o["m"], o["sg"]) or 0
        if name == "Golden Cross" and o.get("s50") and o.get("s200"):
            return _cross_ago(o["s50"], o["s200"]) or 0
        if name == "52-Week High Breakout":
            return int(row.get("ds") or 0)
        if name == "Above 20 MA" and o.get("s20"):
            return _streak([a is not None and b is not None and a > b for a,b in zip(c,o["s20"])])
        if name == "Above 50 MA" and o.get("s50"):
            return _streak([a is not None and b is not None and a > b for a,b in zip(c,o["s50"])])
        if name == "Price Above MAs" and o.get("s20") and o.get("s50"):
            return _streak([a is not None and b is not None and d is not None and a>b and a>d
                            for a,b,d in zip(c,o["s20"],o["s50"])])
    except Exception:
        return 0
    return 0


def _update_pattern_state(rows: list[dict], today: str) -> None:
    """Persist first-seen dates for active pattern signals; a disappeared pattern resets."""
    import datetime as dt
    path = OUT / "pattern_state.json"
    try:
        prev = json.loads(path.read_text(encoding="utf-8")).get("tickers", {}) if path.exists() else {}
    except Exception:
        prev = {}
    try:
        today_d = dt.date.fromisoformat(today)
    except ValueError:
        today_d = dt.date.today()
    next_state = {}
    for row in rows:
        ticker = row.get("ticker")
        patterns = row.get("patterns") or []
        if not ticker:
            continue
        old = prev.get(ticker) or {}
        entry, ages = {}, {}
        for pat in patterns:
            since = old.get(pat)
            if not since:
                age = max(0, min(365, int(_pattern_seed_age(pat, row))))
                since = (today_d - dt.timedelta(days=age)).isoformat()
            entry[pat] = since
            try:
                ages[pat] = max(0, (today_d - dt.date.fromisoformat(since)).days)
            except ValueError:
                ages[pat] = 0
        row["pattern_since"] = ages
        if entry:
            next_state[ticker] = entry
    path.write_text(json.dumps({"updated": today, "tickers": next_state},
                               ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def _build_charts(rows: list[dict], hist: dict) -> dict:
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    tickers = []
    misses = []
    total_bytes = 0
    # 圖入面寫「<日期> close」→ 同評分基準（price_date）同一天，唔會圖新數舊
    try:
        asof = Counter(df.index[-1].date() for df in hist.values()).most_common(1)[0][0].isoformat()
    except Exception:  # noqa: BLE001
        asof = None
    print(f"[4/5] 畫 {len(rows)} 張 Finviz 式日股圖（K 線＋均線＋形態線）…", flush=True)
    for row in rows:
        tk = row["ticker"]
        data = render_chart_webp(tk, row.get("ohlc") or {}, row, asof)
        if not data:
            misses.append(tk)
            continue
        (CHARTS_DIR / f"{tk}.webp").write_bytes(data)
        tickers.append(tk)
        total_bytes += len(data)
    valid = set(tickers)
    for old in CHARTS_DIR.glob("*.webp"):
        if old.stem not in valid:
            try:
                old.unlink()
            except Exception:
                pass
    print(f"      ✅ {len(tickers)}/{len(rows)} 張  {total_bytes / 1024:.0f} KB", flush=True)
    return {
        "generated": dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).strftime("%Y-%m-%d %H:%M HKT"),
        "source": "local",
        "live": False,
        "asof": asof,
        "fmt": "webp",
        "lossless": True,
        "size": [932, 438],
        "count": len(tickers),
        "miss": sorted(set(misses)),
        "tickers": sorted(tickers),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=40, help="最多掃幾多隻日股")
    ap.add_argument("--top", type=int, default=None, help="只導出頭 N 名")
    ap.add_argument("--no-backtest", action="store_true", help="跳過日股回測")
    ap.add_argument("--no-sectors", action="store_true", help="跳過行業分類抓取")
    args = ap.parse_args()

    t0 = time.time()
    today = time.strftime("%Y-%m-%d", time.gmtime())
    OUT.mkdir(parents=True, exist_ok=True)
    HIST.mkdir(parents=True, exist_ok=True)
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)

    tickers = DEFAULT_UNIVERSE[: args.limit] if args.limit else DEFAULT_UNIVERSE
    if BENCHMARK not in tickers:
        tickers = list(tickers) + [BENCHMARK]
    print(f"[1/5] 掃描 {len(tickers)} 隻日股（真實 yfinance 數據）…", flush=True)

    hist = data_mod.bulk_history(tickers, period=sc.PERIOD, refresh=True)
    broken = _repair(hist)
    data = sc.screen(tickers, force=True, hist=hist)
    rows = data.get("rows", [])
    errors = data.get("errors", [])
    print(f"      ✅ {len(rows)} 隻有評分，{len(errors)} 隻失敗", flush=True)

    if args.no_backtest:
        bt_summary, weights = _fallback_backtest()
        print("[2/5] 跳過日股回測，沿用上次日股回測結果", flush=True)
    else:
        bt_summary, weights = _run_backtest(tickers)

    # 掃描嗰陣仲未有今次回測嘅權重，加權共振要重計。
    set_weights(weights)
    for row in rows:
        score = weighted_resonance(row.get("patterns") or [])["score"]
        row["weighted_resonance"] = row["resonance_weighted"] = score

    print("[3/5] 計 OHLC / 頂底 / 交易指標 / 籌碼分布 …", flush=True)
    if not args.no_sectors:
        try:
            mkt.load_sector_cache()
            mkt.fetch_sectors([r["ticker"] for r in rows], workers=8)
        except Exception as exc:  # noqa: BLE001
            print(f"      ⚠️ 行業分類略過：{exc}", flush=True)

    payload_rows = []
    for row in rows:
        clean = ed._clean_row(row)
        clean["name"] = JP_COMPANY_NAMES.get(clean["ticker"], clean.get("name"))
        clean["sector"] = mkt._sector_of(clean["ticker"])
        ohlc = ed._ohlc(hist.get(clean["ticker"]))
        if ohlc:
            tb = ed._tdx_topbottom(hist.get(clean["ticker"]))
            if tb:
                ohlc.update(tb)
            clean["ohlc"] = ohlc
        t = trade_mod.compute_row(clean)
        if t:
            clean.update(t)
        if clean["ticker"] in broken:  # 缺日：寧願唔顯示，都唔好顯示兩日升跌
            clean["change_pct"] = None
            clean.setdefault("flags", []).append(
                ["warn", f"缺 {'、'.join(broken[clean['ticker']])} 數據"])
        pf = prof_mod.compute_profile(clean)
        if pf:
            clean["prof"] = pf
        payload_rows.append(clean)

    if args.top:
        payload_rows = payload_rows[: args.top]

    _update_pattern_state(payload_rows, today)

    payload = {
        "generated": dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).strftime("%Y-%m-%d %H:%M HKT"),
        "date": today,
        "price_date": Counter(df.index[-1].date() for df in hist.values())
                      .most_common(1)[0][0].isoformat(),
        "version": VERSION + "-jp",
        "universe": len(tickers),
        "scored": len(payload_rows),
        "errors": len(errors),
        "weights": weights,
        "backtest": bt_summary,
        "sectors": None if args.no_sectors else mkt.sector_heatmap([r["ticker"] for r in payload_rows]),
        "regime": trade_mod.market_regime(payload_rows),
        "rows": payload_rows,
    }

    (OUT / "latest.json").write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (HIST / f"{today}.json").write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"      ✅ latest.json  {(OUT / 'latest.json').stat().st_size / 1024:.0f} KB", flush=True)

    manifest = _build_charts(payload_rows, hist)
    CHARTS_MANIFEST.write_text(
        json.dumps(manifest, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # Keep only the most recent 90 daily snapshots, as the upstream pipeline does.
    all_hist = sorted(HIST.glob("*.json"), reverse=True)
    removed = 0
    for old in all_hist[90:]:
        try:
            old.unlink()
            removed += 1
        except Exception:
            pass
    if removed:
        print(f"      🧹 清理 {removed} 個舊歷史檔", flush=True)

    dates = sorted((p.stem for p in HIST.glob("*.json")), reverse=True)
    (OUT / "index.json").write_text(
        json.dumps({"dates": dates, "latest": today, "version": VERSION + "-jp"},
                   ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n完成，用咗 {time.time() - t0:.0f} 秒", flush=True)
    print(f"輸出：{OUT}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
