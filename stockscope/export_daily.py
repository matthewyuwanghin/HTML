#!/usr/bin/env python3
"""每日資料導出 — GitHub Actions 用。

跑一次掃描，將結果寫成：
  docs/data/latest.json       最新一版（覆蓋）
  docs/data/history/YYYY-MM-DD.json  歷史存檔
  docs/data/index.json        可用日期清單

用法：
    python3 export_daily.py              # 掃全部（app/universe.py）
    python3 export_daily.py --limit 80   # 只掃頭 80 隻（快）
    python3 export_daily.py --top 50     # 只導出頭 50 名
    python3 export_daily.py --no-charts  # 唔抓 Finviz 圖（快 4 分鐘）

Finviz 官方圖（含趨勢線）：
    抓到之後轉 WebP lossless 內嵌，放喺 docs/data/charts.json
    448 隻 ≈ 4.2 MB，約 4.5 分鐘（Finviz 每張 ~430ms）
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

def hkt_now() -> str:
    """香港時間（HKT = UTC+8，固定，唔依賴 server TZ）。"""
    return time.strftime("%Y-%m-%d %H:%M HKT", time.gmtime(time.time() + 8 * 3600))


import numpy as np
import pandas as pd

# 一定要喺 import app 之前設，避免寫入 home 目錄
os.environ.setdefault("STOCK_CACHE", "/tmp/stock-cache")
os.environ.setdefault("AUTOWARM", "0")
# 只用收市後數據：美股未收市就掉走今日嗰支「半日K」（見 app/data.py）
os.environ.setdefault("DAILY_CLOSE_ONLY", "1")

sys.path.insert(0, str(Path(__file__).parent))

from app import screener as sc          # noqa: E402
from app.screener import gradeOf        # noqa: E402
from app.data import bulk_history       # noqa: E402
from app import profile as prof_mod     # noqa: E402
from app import market as mkt           # noqa: E402
from app import backtest as bt          # noqa: E402
from app.patterns import get_weights, weighted_resonance  # noqa: E402
from app.version import VERSION         # noqa: E402
from app.universe import DEFAULT_UNIVERSE  # noqa: E402
from app import trade as trade_mod        # noqa: E402

# 預設寫入 docs/data（本機 + StockScope 自己嘅 repo）
# GitHub Actions 可設 EXPORT_DIR 覆寫（例如 HTML repo 用 stockscope/data）
_DATA_ROOT = os.environ.get("EXPORT_DIR")
PERIOD_FOR_CHART = "1y"     # 走勢圖要 1 年歷史（SMA200 需要 200 個交易日）

OUT = Path(_DATA_ROOT) if _DATA_ROOT else (Path(__file__).parent / "docs" / "data")
HIST = OUT / "history"

# Finviz 官方圖：獨立 .webp 檔案（唔用 base64 內嵌！）
#
# 為何唔內嵌 base64？
#   實測 git 壓縮：base64 圖每日重新 commit → .git 每日 +4.5 MB（一年 1.6 GB）
#   獨立 .webp 檔案          → .git 每日 +0.43 MB（一年 156 MB）  ← 18 倍差距
#   原因：PNG/WebP 有 delta 壓縮，base64 係純文字（不可壓縮）
CHARTS_DIR = OUT / "charts"          # docs/data/charts/*.webp
CHARTS_MANIFEST = CHARTS_DIR / "index.json"


def _tdx_swing(close, high, low, n: int):
    """(C - LLV(L,n)) / (HHV(H,n) - LLV(L,n)) * 100  —— 通達信式擺動指標。"""
    ll = low.rolling(n).min()
    hh = high.rolling(n).max()
    den = (hh - ll).replace(0, np.nan)
    return (close - ll) / den * 100


def _tdx_sma(s, n: int, m: int = 1):
    """通達信 SMA(X,N,M)：Y = (M*X + (N-M)*Y_prev) / N  → alpha = M/N。"""
    return s.ewm(alpha=m / n, adjust=False).mean()


def _tdx_topbottom(df, n: int = 160) -> dict | None:
    """通達信「頂底」複合指標 —— 三條擺動指標平均。

      CS:=(CLOSE-LLV(LOW,8))/(HHV(HIGH,8)-LLV(LOW,8))*100;
      YJD:=EMA(CS,3);
      趋势线:=3*SMA(27日擺動,5,1) - 2*SMA(SMA(27日擺動,5,1),3,1);
      頂部:=EMA(60日擺動,5);
      頂底:=(YJD+趋势线+頂部)/3;
    """
    try:
        if df is None or len(df) < 70:
            return None
        c, h, l = df["Close"], df["High"], df["Low"]

        yjd = _tdx_swing(c, h, l, 8).ewm(span=3, adjust=False).mean()

        rs27 = _tdx_swing(c, h, l, 27)
        s5 = _tdx_sma(rs27, 5, 1)
        s3 = _tdx_sma(s5, 3, 1)
        trend = 3 * s5 - 2 * s3

        top = _tdx_swing(c, h, l, 60).ewm(span=5, adjust=False).mean()

        comp = (yjd + trend + top) / 3

        idx = df.index[-n:]
        d = df.loc[idx]

        def rnd(s, dg=1):
            out = []
            for x in s.loc[idx]:
                try:
                    out.append(None if pd.isna(x) else round(float(x), dg))
                except Exception:
                    out.append(None)
            return out

        dates = [ts.strftime("%m-%d") if hasattr(ts, "strftime") else str(ts)
                 for ts in idx]
        return {
            "tb": rnd(comp),      # 頂底（綠，主線）
            "tb_yjd": rnd(yjd),   # YJD（白）
            "tb_tr": rnd(trend),  # 趋势线（黃）
            "tb_top": rnd(top),   # 顶部（紫）
            "tb_t": dates,
        }
    except Exception as e:  # noqa: BLE001
        print(f"  ⚠️ 頂底指標失敗：{e}")
        return None


def _ohlc(df, n: int = 160) -> dict | None:
    """抽取完整圖表數據（Finviz 式）：OHLC + 均線 + 成交量 + MACD。

    客戶端用呢啲數字自己畫圖，唔使存 SVG。
    格式（全部同長度 n，最新喺最後）：
      o/h/l/c  開高低收
      v        成交量（股數）
      s20/50/200  簡單移動平均（冇足夠數據 → null）
      m/sg/mh  MACD / Signal / Histogram
      t        日期標籤（MM-DD）
    """
    try:
        if df is None or len(df) < 5:
            return None

        c = df["Close"]
        # 均線要用完整歷史計，之後才切片
        sma = {p: c.rolling(p).mean() for p in (20, 50, 200)}

        # MACD(12,26,9)
        ema12 = c.ewm(span=12, adjust=False).mean()
        ema26 = c.ewm(span=26, adjust=False).mean()
        macd = ema12 - ema26
        signal = macd.ewm(span=9, adjust=False).mean()
        hist = macd - signal

        idx = df.index[-n:]
        d = df.loc[idx]
        nd = trade_mod.price_digits(float(c.iloc[-1]))   # 細價股保留多啲小數

        def rnd(series, digits=nd):
            out = []
            for x in series.loc[idx]:
                try:
                    out.append(None if pd.isna(x) else round(float(x), digits))
                except Exception:
                    out.append(None)
            return out

        dates = []
        for ts in idx:
            try:
                dates.append(ts.strftime("%m-%d"))
            except Exception:
                dates.append("")

        return {
            "o": rnd(d["Open"]),
            "h": rnd(d["High"]),
            "l": rnd(d["Low"]),
            "c": rnd(d["Close"]),
            "v": [int(x) if not pd.isna(x) else 0 for x in d["Volume"]],
            "s20": rnd(sma[20]),
            "s50": rnd(sma[50]),
            "s200": rnd(sma[200]),
            "m": rnd(macd, max(3, nd + 1)),
            "sg": rnd(signal, max(3, nd + 1)),
            "mh": rnd(hist, max(3, nd + 1)),
            "t": dates,
        }
    except Exception as e:  # noqa: BLE001
        print(f"    ⚠️ OHLC 失敗: {e}", flush=True)
        return None



def _streak(cond):
    n = 0
    for x in reversed(cond):
        if x:
            n += 1
        else:
            break
    return n


def _cross_ago(a, b):
    """a 由下穿上 b 最後一次距今幾多 bar"""
    ago = None
    for i in range(1, len(a)):
        if a[i] is None or b[i] is None or a[i - 1] is None or b[i - 1] is None:
            continue
        if a[i - 1] < b[i - 1] and a[i] >= b[i]:
            ago = len(a) - 1 - i
    return ago


def _pattern_seed_age(name, cr):
    """首次追蹤到個形態時，用現有指標估大概出現咗幾耐（之後靠逐日 state 追蹤）"""
    o = cr.get("ohlc") or {}
    c = o.get("c") or []
    try:
        if name == "MACD Crossover" and o.get("m") and o.get("sg"):
            v = _cross_ago(o["m"], o["sg"])
            return v if v is not None else 0
        if name == "Golden Cross" and o.get("s50") and o.get("s200"):
            v = _cross_ago(o["s50"], o["s200"])
            return v if v is not None else 0
        if name == "52-Week High Breakout":
            ds = cr.get("ds")
            return int(ds) if ds is not None else 0
        if name == "Above 20 MA" and o.get("s20"):
            return _streak([cv is not None and sv is not None and cv > sv
                            for cv, sv in zip(c, o["s20"])])
        if name == "Above 50 MA" and o.get("s50"):
            return _streak([cv is not None and sv is not None and cv > sv
                            for cv, sv in zip(c, o["s50"])])
        if name == "Price Above MAs" and o.get("s20") and o.get("s50"):
            return _streak([cv is not None and a is not None and b is not None
                            and cv > a and cv > b
                            for cv, a, b in zip(c, o["s20"], o["s50"])])
    except Exception:
        return 0
    return 0


def _update_pattern_state(payload_rows, today):
    """逐日追蹤每個形態首次出現日期（pattern_state.json 存喺 data/，workflow 會 commit）。

    每行加 pattern_since = {形態名: 距今幾多日（曆日）}；形態消失一日即 reset。
    """
    import datetime as _dt
    state_path = OUT / "pattern_state.json"
    prev = {}
    try:
        if state_path.exists():
            prev = (json.loads(state_path.read_text(encoding="utf-8")) or {}).get("tickers") or {}
    except Exception:
        prev = {}
    try:
        today_d = _dt.date.fromisoformat(today)
    except Exception:
        today_d = _dt.date.today()
    new_state = {}
    for cr in payload_rows:
        tk = cr.get("ticker")
        pats = cr.get("patterns") or []
        if not tk or not pats:
            continue
        prev_tk = prev.get(tk) or {}
        entry = {}
        since_map = {}
        for p in pats:
            since = prev_tk.get(p)
            if not since:
                age = _pattern_seed_age(p, cr)
                since = (today_d - _dt.timedelta(days=min(age, 365))).isoformat()
            entry[p] = since
            try:
                since_map[p] = max(0, (today_d - _dt.date.fromisoformat(since)).days)
            except Exception:
                since_map[p] = 0
        cr["pattern_since"] = since_map
        if entry:
            new_state[tk] = entry
    try:
        state_path.write_text(json.dumps({"updated": today, "tickers": new_state},
                                           ensure_ascii=False, separators=(",", ":")),
                               encoding="utf-8")
    except Exception as e:
        print(f"      ⚠️ pattern_state 寫入失敗：{e}", flush=True)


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
        "bars": r.get("bars"),
        "new_listing": r.get("new_listing"),
    }


def _build_charts(rows: list[dict], workers: int = 12) -> dict:
    """下載每隻股票嘅 Finviz 官方 K 線圖，存做 docs/data/charts/{TICKER}.webp。

    回傳 manifest（細細個，唔含圖）：
        {"generated": ..., "fmt": "webp", "lossless": true,
         "size": [466, 219], "count": 448, "miss": [...],
         "tickers": ["RCL", "AMC", ...]}
    """
    from app import finviz

    tickers = [r["ticker"] for r in rows if r.get("ticker")]

    # ⚠ 每次 run 都重新抓全部 Finviz 圖（用戶要求圖每次更新，唔好跳過；
    #   Finviz 圖每日多一支蠟燭，同日 re-run 都要攞最新嗰張）
    print(f"      ⬇️  抓 Finviz 官方圖（{len(tickers)} 隻，{workers} 線程）…",
          flush=True)

    t0 = time.time()
    raw = finviz.fetch_many(
        tickers, workers=workers,
        progress=lambda d, t, ok: print(f"          {d}/{t}  成功 {ok}",
                                        flush=True),
    )
    got = {t: v for t, v in raw.items() if v}
    miss = sorted(t for t, v in raw.items() if not v)
    el = time.time() - t0

    # 寫檔（逐隻一個 .webp）
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    import base64 as _b64
    n_bytes = 0
    for tk, b64 in got.items():
        try:
            data = _b64.b64decode(b64)
            (CHARTS_DIR / f"{tk}.webp").write_bytes(data)
            n_bytes += len(data)
        except Exception:
            miss.append(tk)
    miss = sorted(set(miss))

    # 清理唔再喺 universe 嘅舊圖
    valid = set(got) - set(miss)
    for old in CHARTS_DIR.glob("*.webp"):
        if old.stem not in valid:
            try:
                old.unlink()
            except Exception:
                pass

    print(f"      ✅ {len(got)}/{len(tickers)} 張  用咗 {el:.0f}s  "
          f"{n_bytes / 1024 / 1024:.1f} MB", flush=True)
    if miss:
        print(f"      ⚠️ 抓唔到：{', '.join(miss[:12])}"
              f"{' …' if len(miss) > 12 else ''}", flush=True)

    # 係咪喺美股「盤前／開市／收市後早段」抓圖？Finviz 會畫一支未完成嘅今日蠟燭
    try:
        from zoneinfo import ZoneInfo
        from datetime import datetime as _dt
        _ny = _dt.now(ZoneInfo("America/New_York"))
        _m = _ny.hour * 60 + _ny.minute
        _live = _ny.weekday() < 5 and 240 <= _m < 965
    except Exception:  # noqa: BLE001
        _live = False
    return {
        "generated": hkt_now(),
        "live": bool(_live),
        "fmt": "webp",
        "lossless": True,
        "size": [466, 219],
        "count": len(valid),
        "miss": miss,
        "tickers": sorted(valid),
    }


def _reweight(row: dict) -> None:
    """用今次回測嘅權重重計「共振」加權分（掃描嗰陣仲係預設權重）。"""
    score = weighted_resonance(row.get("patterns") or [])["score"]
    row["weighted_resonance"] = row["resonance_weighted"] = score


def _reweight_north_america() -> None:
    """list20778.json 喺另一個 process 產生，用緊預設權重 → 同樣重計。"""
    p = OUT / "list20778.json"
    if not p.exists():
        return
    try:
        row = json.loads(p.read_text(encoding="utf-8"))
        _reweight(row)
        p.write_text(json.dumps(row, ensure_ascii=False, separators=(",", ":")),
                     encoding="utf-8")
    except Exception as e:  # noqa: BLE001
        print(f"      ⚠️ 北美地區共振重計失敗：{e}", flush=True)


def _update_north_america() -> None:
    """抓 moomoo「北美地區」（LIST20778 / BK20778）板塊指數，寫成 list20778.json。

    呢個係板塊指數（成份股聚合），唔係個股，所以唔加入 universe；
    由 build_page.py 喺產生網頁時併入美股清單（同一套形態／評分流程）。
    ⚠ moomoo 可能會擋 runner IP → 任何失敗都唔可以影響主流程。
    """
    script = Path(__file__).parent / "moomoo" / "fetch_list20778.py"
    if not script.exists():
        print("      ⚠️ 搵唔到 moomoo/fetch_list20778.py，略過北美地區", flush=True)
        return
    import subprocess
    try:
        r = subprocess.run(
            [sys.executable, str(script),
             "--raw", "/tmp/LIST20778.json",
             "--row", str(OUT / "list20778.json")],
            capture_output=True, text=True, timeout=240,
        )
        for ln in (r.stdout or "").strip().splitlines():
            print("      " + ln, flush=True)
        if r.returncode != 0:
            print("      ⚠️ 北美地區抓取失敗（唔影響主流程）："
                  + (r.stderr or "").strip()[:200], flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"      ⚠️ 北美地區抓取失敗（唔影響主流程）：{e}", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None,
                    help="最多掃幾多隻（預設全部）")
    ap.add_argument("--top", type=int, default=None,
                    help="只導出頭 N 名（唔影響掃描）")
    ap.add_argument("--no-backtest", action="store_true",
                    help="跳過回測（快好多，但冇預期回報數據）")
    ap.add_argument("--no-charts", action="store_true",
                    help="跳過 Finviz 官方圖下載（快約 4-5 分鐘）")
    ap.add_argument("--chart-workers", type=int, default=12,
                    help="並行下載線程數（預設 12）")
    args = ap.parse_args()

    t0 = time.time()
    today = time.strftime("%Y-%m-%d", time.gmtime())
    OUT.mkdir(parents=True, exist_ok=True)
    HIST.mkdir(parents=True, exist_ok=True)

    tickers = DEFAULT_UNIVERSE[: args.limit] if args.limit else DEFAULT_UNIVERSE
    print(f"[1/4] 掃描 {len(tickers)} 隻股票 …", flush=True)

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
        print("[2/4] 跑回測 …", flush=True)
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
                "pattern_stats": [
                    {"pattern": p.get("pattern"), "name_zh": p.get("name_zh"),
                     "d5": {"win": (p.get("d5") or {}).get("win"), "n": (p.get("d5") or {}).get("n")},
                     "d10": {"win": (p.get("d10") or {}).get("win"), "n": (p.get("d10") or {}).get("n")},
                     "d20": {"win": (p.get("d20") or {}).get("win"), "n": (p.get("d20") or {}).get("n")},
                     "median10": (p.get("d10") or {}).get("median")}
                    for p in (report.get("patterns") or [])
                ],
                "grades": {g: sum(1 for p in report.get("patterns", [])
                                  if p.get("grade") == g)
                           for g in ("A", "B", "C", "D", "?")},
                "weights": w.get("weights") or get_weights(),
            }
            print(f"      ✅ 回測完成，權重已更新", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"      ⚠️ 回測失敗（唔影響主流程）：{e}", flush=True)
    else:
        print("[2/4] 跳過回測", flush=True)

    # 掃描嗰陣仲未有今次回測嘅權重 → 共振分要重計
    for r in rows:
        _reweight(r)

    # ---- 寫檔
    print("[3/4] 寫入 JSON …", flush=True)
    # 抽取 OHLC（走勢圖用）
    # ⚠️ 一定要用 1y：SMA200 要 200 個交易日才有數，
    #    只用 6mo（126 日）會令 SMA200 全部係 null
    hist = bulk_history([r["ticker"] for r in rows], period=PERIOD_FOR_CHART) \
        if rows else {}
    payload_rows = []
    for r in rows:
        cr = _clean_row(r)
        o = _ohlc(hist.get(r["ticker"]))
        if o:
            tb = _tdx_topbottom(hist.get(r["ticker"]))
            if tb:
                o.update(tb)          # 同一個 160 日時間軸
            cr["ohlc"] = o
        # 交易決策五指標（流動性 / 時機 / 新鮮度 / 止蝕 / 倉位）
        t = trade_mod.compute_row(cr)
        if t:
            cr.update(t)
        # 籌碼分布（成交量價格分布 / 套牢盤 / POC / 支持阻力）
        pf = prof_mod.compute_profile(cr)
        if pf:
            cr["prof"] = pf
        payload_rows.append(cr)
    if args.top:
        payload_rows = payload_rows[: args.top]
    _update_pattern_state(payload_rows, today)
    # 冇評分嘅（現金類）排最後；其他保持 screener 嘅分數次序
    payload_rows.sort(key=lambda r: r.get("score") is None)

    # 股價數據日期（美股最後一個完整交易日），同「更新時間」分開顯示
    bar_dates = [hist[r["ticker"]].index[-1].strftime("%Y-%m-%d")
                 for r in payload_rows
                 if r.get("type") != "crypto" and r["ticker"] in hist
                 and len(hist[r["ticker"]])]
    asof = max(bar_dates) if bar_dates else None

    payload = {
        "generated": hkt_now(),
        "date": today,
        "asof": asof,
        "version": VERSION,
        "universe": len(tickers),
        "scored": len(payload_rows),
        "errors": len(data.get("errors", [])),
        "weights": get_weights(),
        "backtest": bt_summary,
        "sectors": mkt.sector_heatmap(tickers) if not args.no_backtest else None,
        "regime": trade_mod.market_regime(payload_rows),
        "rows": payload_rows,
    }

    (OUT / "latest.json").write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8")
    sz = (OUT / "latest.json").stat().st_size
    print(f"      ✅ latest.json  {sz / 1024:.0f} KB", flush=True)

    # ---- 北美地區（LIST20778）板塊指數：moomoo 數據，畀 build_page 併入美股清單
    _update_north_america()
    _reweight_north_america()

    (HIST / f"{today}.json").write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8")

    # ---- Finviz 官方圖（獨立檔案）
    if args.no_charts:
        print("      ⏭️  跳過 Finviz 圖", flush=True)
    else:
        try:
            manifest = _build_charts(payload_rows, workers=args.chart_workers)
            CHARTS_MANIFEST.write_text(
                json.dumps(manifest, ensure_ascii=False, separators=(",", ":")),
                encoding="utf-8")
            print(f"      ✅ charts/index.json  {manifest['count']} 張 "
                  f"→ docs/data/charts/", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"      ⚠️ Finviz 圖失敗（唔影響主流程）：{e}", flush=True)

    # index.json：可用日期清單
    dates = sorted((p.stem for p in HIST.glob("*.json")), reverse=True)
    (OUT / "index.json").write_text(
        json.dumps({"dates": dates, "latest": today, "version": VERSION},
                   ensure_ascii=False, indent=2),
        encoding="utf-8")
    print(f"      ✅ index.json  {len(dates)} 個日期", flush=True)

    # 自動清理：只保留最近 90 個歷史檔（避免 repo 無限變大）
    KEEP = 90
    all_hist = sorted(HIST.glob("*.json"), reverse=True)
    removed = 0
    for old in all_hist[KEEP:]:
        try:
            old.unlink()
            removed += 1
        except Exception:
            pass
    if removed:
        print(f"      🧹 清理 {removed} 個舊歷史檔（保留最近 {KEEP} 日）",
              flush=True)

    elapsed = time.time() - t0
    print(f"\n完成，用咗 {elapsed:.0f} 秒", flush=True)
    print(f"輸出：{OUT}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
