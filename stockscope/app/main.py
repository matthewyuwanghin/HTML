"""FastAPI app for the StockScope US stock analyzer."""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.gzip import GZipMiddleware

from .analysis import build_analysis
from .i18n import translate_analysis
from .patterns import PATTERN_GROUP, detect_all, scan_dataframe, resonance, RESONANCE_GROUPS
from . import backtest as bt
from . import market as mkt
from . import alerts as alr
from . import expectancy as expc
from . import targets as tgt
from .data import bulk_history
from .universe import DEFAULT_UNIVERSE as _UNIVERSE
from .data import get_raw
from .screener import (
    DEFAULT_UNIVERSE, MAX_SYMBOLS, PERIOD, cache_status, hydrate,
    screen, warm_async,
)
from .universe import asset_type, canonical

HERE = Path(__file__).parent
AUTOWARM = os.environ.get("AUTOWARM", "1") not in ("0", "false", "False")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 回測推導嘅共振權重
    try:
        w = bt.load_weights()
        if w:
            from .patterns import set_weights
            applied = set_weights(w)
            print(f"[StockScope] 已載入回測權重 " +
                  " ".join(f"{k}×{v}" for k, v in applied.items()), flush=True)
    except Exception:
        pass

    # 行業分類快取（避免每次重啟都要重新攞 .info）
    try:
        n = mkt.load_sector_cache()
        if n:
            print(f"[StockScope] 已載入 {n} 隻股票嘅行業分類", flush=True)
    except Exception:
        pass
    if AUTOWARM:
        warm_async()          # start filling the price cache in the background
    yield


app = FastAPI(title="StockScope", version="2.0", lifespan=lifespan)

# 壓縮 response（SVG 縮圖重複性高，gzip 壓縮率 >90%）
app.add_middleware(GZipMiddleware, minimum_size=800)
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")


@app.get("/")
def index():
    # no-store：確保每次 reload 都攞最新 HTML，避免瀏覽器快取舊版介面
    return FileResponse(
        HERE / "static" / "index.html",
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "Expires": "0",
        },
    )


@app.get("/api/i18n")
def api_i18n():
    """All label dictionaries the frontend needs to render in Chinese."""
    from . import i18n
    return {
        "signal_name": i18n.SIGNAL_NAME,
        "signal_verdict": i18n.SIGNAL_VERDICT,
        "tech_label": i18n.TECH_LABEL,
        "metric_name": i18n.METRIC_NAME,
        "metric_verdict": i18n.METRIC_VERDICT,
        "fund_label": i18n.FUND_LABEL,
        "verdict_label": i18n.VERDICT_LABEL,
        "asset_type": i18n.ASSET_TYPE,
        "pattern_name": i18n.PATTERN_NAME,
        "pattern_group": PATTERN_GROUP,
        "pattern_group_name": i18n.PATTERN_GROUP_NAME,
        "pattern_help": i18n.PATTERN_HELP,
    }


@app.get("/api/health")
def health():
    from .version import VERSION, BUILT, FEATURES
    return {"ok": True, "universe": len(DEFAULT_UNIVERSE), "period": PERIOD,
            "version": VERSION, "built": BUILT, "features": FEATURES}


@app.get("/api/universe")
def api_universe():
    return {"tickers": DEFAULT_UNIVERSE, "count": len(DEFAULT_UNIVERSE),
            "types": {"stock": sum(1 for t in DEFAULT_UNIVERSE if asset_type(t) == "stock"),
                      "etf": sum(1 for t in DEFAULT_UNIVERSE if asset_type(t) == "etf"),
                      "crypto": sum(1 for t in DEFAULT_UNIVERSE if asset_type(t) == "crypto")}}


# kept for backwards compatibility with the earlier version
@app.get("/api/watchlist")
def api_watchlist():
    return {"tickers": DEFAULT_UNIVERSE}


@app.get("/api/status")
def api_status():
    return cache_status()


@app.post("/api/warm")
def api_warm(force: bool = False):
    warm_async(force=force)
    return {"started": True, "force": force, "state": cache_status()}


@app.get("/api/screener")
def api_screener(
    tickers: str | None = Query(default=None),
    refresh: bool = False,
    min_score: float | None = None,
    max_score: float | None = None,
    types: str | None = Query(default=None, description="comma list: stock,etf,crypto"),
    limit: int | None = Query(default=None, ge=1, le=MAX_SYMBOLS),
):
    tl = None
    if tickers:
        tl = [canonical(t) for t in tickers.split(",") if t.strip()][:MAX_SYMBOLS]
    tlist = [x.strip() for x in types.split(",")] if types else None
    try:
        data = screen(tl, force=refresh, min_score=min_score, max_score=max_score, types=tlist)
    except Exception as e:  # noqa: BLE001
        return JSONResponse(status_code=502, content={"error": f"Data fetch failed: {e}"})
    if limit:
        data = dict(data)
        data["rows"] = data["rows"][:limit]
        data["limited"] = True
    return data


@app.get("/api/stock/{ticker}")
def api_stock(ticker: str, refresh: bool = False, deep: bool = True,
              lang: str = Query(default="en", description="en or zh")):
    t = canonical(ticker)
    if not t or len(t) > 12 or any(ch in t for ch in "/ \\?"):
        raise HTTPException(400, "Invalid ticker")
    try:
        raw = get_raw(t, refresh=refresh)
    except LookupError as e:
        raise HTTPException(404, f"Could not fetch data for {t}. {e}") from e
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"Data provider error for {t}: {e}") from e
    if deep:
        hydrate(t, refresh=False)   # remember fundamentals for the screener table
    try:
        data = build_analysis(raw)
        if lang.startswith("zh") or lang in ("cn", "yue"):
            data = translate_analysis(data)
        try:
            data["patterns"] = _pattern_payload(raw.get("history"))
        except Exception:
            data["patterns"] = None
        return data
    except Exception as e:  # noqa: BLE001
        raise HTTPException(500, f"Analysis failed for {t}: {e}") from e


def _pattern_payload(df) -> dict | None:
    """為單一股票計形態，回傳中文名稱。"""
    if df is None or len(df) < 30:
        return None
    try:
        res = scan_dataframe(df)
    except Exception:
        return None
    if not res["patterns"]:
        return None
    from . import i18n
    return {
        "patterns": res["patterns"],
        "patterns_zh": [i18n.PATTERN_NAME.get(p, p) for p in res["patterns"]],
        "count": res["count"],
        "strong": res["strong"],
        "group": PATTERN_GROUP,
        "groups": {g: {"name": i18n.PATTERN_GROUP_NAME.get(g, g),
                       "items": [i18n.PATTERN_NAME.get(p, p) for p in ps]}
                   for g, ps in res["groups"].items()},
    }


@app.get("/api/patterns")
def api_patterns(
    refresh: bool = False,
    min_count: int = Query(default=0, ge=0, le=50),
    types: str | None = None,
    tickers: str | None = None,
    lang: str = Query(default="zh"),
):
    """掃描全部股票嘅技術形態。

    回傳每隻股票偵測到嘅形態、分類統計同「強度」（形態數量）。
    """
    from . import i18n

    if tickers:
        tl = [canonical(t) for t in tickers.split(",") if t.strip()]
    else:
        tl = DEFAULT_UNIVERSE

    hist = bulk_history(tl, period=PERIOD, refresh=refresh)
    rows = []
    for t, df in hist.items():
        if df is None or len(df) < 30:
            continue
        if types:
            want = [x.strip() for x in types.split(",")]
            if asset_type(t) not in want:
                continue
        try:
            res = scan_dataframe(df)
        except Exception:
            continue
        if res["count"] < max(min_count, 1):
            continue

        c = df["Close"]
        last = float(c.iloc[-1])
        prev = float(c.iloc[-2]) if len(c) > 1 else last
        rows.append({
            "ticker": t,
            "name": t,
            "type": asset_type(t),
            "price": round(last, 2),
            "change_pct": round((last / prev - 1) * 100, 2) if prev else None,
            "patterns": res["patterns"],
            "patterns_zh": [i18n.PATTERN_NAME.get(p, p) for p in res["patterns"]],
            "count": res["count"],
            "groups": {g: [i18n.PATTERN_NAME.get(p, p) for p in ps]
                       for g, ps in res["groups"].items()},
            "group_counts": {g: len(v) for g, v in res["groups"].items()},
            "strong": res["strong"],
        })

    # 用已快取嘅名稱
    from .screener import _NAMES
    for r in rows:
        r["name"] = _NAMES.get(r["ticker"], r["ticker"])

    rows.sort(key=lambda r: (-r["count"], r["ticker"]))

    # 形態出現統計
    from collections import Counter
    tally = Counter(p for r in rows for p in r["patterns"])
    top = [{"pattern": p, "pattern_zh": i18n.PATTERN_NAME.get(p, p),
            "count": n, "group": PATTERN_GROUP.get(p, "other")}
           for p, n in tally.most_common(20)]

    return {
        "rows": rows,
        "scanned": len(hist),
        "matched": len(rows),
        "total_pattern_types": len(tally),
        "top_patterns": top,
        "groups": i18n.PATTERN_GROUP_NAME,
        "pattern_group": PATTERN_GROUP,
        "updated": __import__("time").strftime("%Y-%m-%d %H:%M UTC", __import__("time").gmtime()),
    }


@app.get("/api/patterns.csv")
def api_patterns_csv(min_count: int = Query(default=0, ge=0, le=50)):
    """形態掃描結果 CSV 匯出（Excel 可直接開）。"""
    import csv, io
    from fastapi.responses import Response

    data = api_patterns(refresh=False, min_count=min_count)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["代號", "名稱", "類型", "股價", "一日%", "形態數量",
                "形態（中文）", "形態（英文）", "強力訊號"])
    for r in data["rows"]:
        w.writerow([r["ticker"], r["name"], r["type"], r["price"], r["change_pct"],
                    r["count"], " | ".join(r["patterns_zh"]), " | ".join(r["patterns"]),
                    "是" if r["strong"] else ""])
    csv_bytes = buf.getvalue().encode("utf-8-sig")   # BOM so Excel shows 中文 correctly
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition":
                 'attachment; filename="stockscope-patterns.csv"'},
    )


# ---------------------------------------------------------------- 回測
@app.get("/api/backtest")
def api_backtest(refresh: bool = False):
    """形態歷史回測報告（邊個形態真係有用）。"""
    return bt.get_report(refresh=refresh)


@app.get("/api/backtest/status")
def api_backtest_status():
    return bt.job_status()


@app.post("/api/backtest/run")
def api_backtest_run(force: bool = True):
    """喺背景重跑回測（唔阻住請求）。"""
    return bt.start_job(force=force)


# ---------------------------------------------------------------- 市場分析
@app.get("/api/market")
def api_market():
    """行業熱力圖 + 相對強弱 + 量能異常。"""
    return mkt.sector_heatmap()


@app.get("/api/market/sectors")
def api_market_sectors():
    return mkt.sectors_status()


@app.post("/api/market/refresh-sectors")
def api_market_refresh_sectors():
    """批量攞行業分類（約 5-10 秒）。"""
    mkt.load_sector_cache()
    stocks = [t for t in DEFAULT_UNIVERSE if asset_type(t) == "stock"]
    got = mkt.fetch_sectors(stocks, workers=12)
    return {"updated": got, **mkt.sectors_status()}


# ---------------------------------------------------------------- 形態新舊
@app.get("/api/patterns/age/{ticker}")
def api_pattern_age(ticker: str):
    """個別股票嘅形態持續時間（幾時開始出現）。"""
    t = canonical(ticker)
    if not t:
        raise HTTPException(400, "Invalid ticker")
    try:
        raw = get_raw(t)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(404, f"No data for {t}: {e}") from e
    df = raw["history"]
    pinfo = mkt._patterns_for(t, df)
    ages = mkt.pattern_age(t, df, pinfo["patterns"])
    fresh = mkt.pattern_freshness(ages)
    from . import i18n
    return {
        "ticker": t,
        "patterns": pinfo["patterns"],
        "ages": ages,
        "freshness": fresh,
        "names_zh": {p: i18n.PATTERN_NAME.get(p, p) for p in pinfo["patterns"]},
        "groups": PATTERN_GROUP,
        "resonance": pinfo["resonance"],
    }


# ---------------------------------------------------------------- 個股細節
@app.get("/api/stock/{ticker}/extra")
def api_stock_extra(ticker: str):
    """量能異常 + 相對強弱 + 形態新舊（詳情頁用）。"""
    t = canonical(ticker)
    if not t:
        raise HTTPException(400, "Invalid ticker")
    try:
        raw = get_raw(t)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(404, f"No data for {t}: {e}") from e
    df = raw["history"]
    hist = bulk_history([t, mkt.BENCHMARK], period=PERIOD)
    bench = hist.get(mkt.BENCHMARK)
    pinfo = mkt._patterns_for(t, df)
    ages = mkt.pattern_age(t, df, pinfo["patterns"])
    return {
        "ticker": t,
        "volume": mkt.volume_anomaly(df),
        "volume_zh": mkt.VOLUME_ZH,
        "relative_strength": mkt.relative_strength(df, bench),
        "rs_trend_zh": mkt.RS_TREND_ZH,
        "pattern_ages": ages,
        "freshness": mkt.pattern_freshness(ages),
        "resonance": pinfo["resonance"],
    }


# ---------------------------------------------------------------- 追蹤清單 + 警示
@app.get("/api/alerts/conditions")
def api_alert_conditions():
    """可用嘅警示條件清單（前端動態生成表單）。"""
    return {"conditions": alr.CONDITIONS}


@app.post("/api/alerts/evaluate")
def api_alert_evaluate(payload: dict):
    """評估追蹤清單嘅警示條件。

    Body: {"rules": {"AAPL": {"price_above": 200}, ...}}
    """
    rules = (payload or {}).get("rules") or {}
    if not isinstance(rules, dict):
        raise HTTPException(400, "rules 必須係 dict")
    tickers = [canonical(t) for t in rules.keys() if canonical(t)]
    if len(tickers) > 200:
        raise HTTPException(400, "最多 200 隻")
    import time as _t
    out = alr.evaluate(tickers, rules)
    out["updated"] = _t.strftime("%Y-%m-%d %H:%M UTC", _t.gmtime())
    return out


@app.get("/api/alerts/summary")
def api_alert_summary(tickers: str):
    """快速摘要：呢批股票有幾多個警示觸發（首頁頂部用）。"""
    tl = [canonical(t) for t in tickers.split(",") if t.strip()][:200]
    if not tl:
        return {"triggered": 0, "tickers": []}
    hist = bulk_history(tl, period=PERIOD)
    out = []
    for t in tl:
        df = hist.get(t)
        if df is None or len(df) < 60:
            continue
        try:
            pinfo = mkt._patterns_for(t, df)
            ages = mkt.pattern_age(t, df, pinfo["patterns"])
            fresh = mkt.pattern_freshness(ages)
            if fresh.get("new_count", 0) >= 1 or pinfo["resonance"]["score"] >= 88:
                out.append({"ticker": t, "patterns": len(pinfo["patterns"]),
                            "resonance": pinfo["resonance"]["score"],
                            "new": fresh.get("new_count", 0)})
        except Exception:
            continue
    return {"triggered": len(out), "tickers": out}


# ---------------------------------------------------------------- 權重
@app.get("/api/weights")
def api_weights():
    """現時嘅共振維度權重 + 由回測推導嘅建議權重。"""
    from .patterns import get_weights, RESONANCE_GROUPS, DEFAULT_WEIGHTS
    cur = get_weights()
    suggested = bt.derive_weights()
    return {
        "current": cur,
        "suggested": suggested,
        "default": DEFAULT_WEIGHTS,
        "groups": RESONANCE_GROUPS,
        "differs": cur != suggested,
    }


@app.post("/api/weights/apply")
def api_weights_apply():
    """由最新回測結果重新計算並套用權重。"""
    return bt.apply_weights(refresh=False)


# ---------------------------------------------------------------- 預期回報
@app.get("/api/expectancy/{ticker}")
def api_expectancy(ticker: str):
    """個別股票嘅歷史預期回報（基於形態組合）。"""
    t = canonical(ticker)
    if not t:
        raise HTTPException(400, "Invalid ticker")
    try:
        raw = get_raw(t)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(404, f"No data for {t}: {e}") from e
    df = raw["history"]
    pinfo = mkt._patterns_for(t, df)
    e = expc.compute(pinfo["patterns"], pinfo["resonance"]["count"])
    e["ticker"] = t
    e["confidence_zh"] = expc.CONFIDENCE_ZH
    return e


# ---------------------------------------------------------------- 止蝕／目標價
@app.get("/api/targets/{ticker}")
def api_targets(ticker: str):
    """止蝕 + 目標價建議。"""
    t = canonical(ticker)
    if not t:
        raise HTTPException(400, "Invalid ticker")
    try:
        raw = get_raw(t)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(404, f"No data for {t}: {e}") from e
    df = raw["history"]
    data = build_analysis(raw)
    tech = data.get("technical") or {}
    price = float(data.get("price") or df["Close"].iloc[-1])
    pinfo = mkt._patterns_for(t, df)
    r = tgt.compute(price, tech.get("atr"), tech,
                    pinfo["patterns"], pinfo["resonance"]["count"])
    r["ticker"] = t
    r["verdict_zh"] = tgt.VERDICT_ZH
    return r


# ---------------------------------------------------------------- 自動回測 + 等級變化
@app.get("/api/backtest/changes")
def api_backtest_changes():
    """最近兩次回測嘅形態等級變化。"""
    return bt.grade_changes()


@app.get("/api/backtest/auto")
def api_backtest_auto_status():
    return bt.auto_status()


@app.post("/api/backtest/auto")
def api_backtest_auto_set(enabled: bool = True, interval_hours: float = 168):
    """開啟／關閉定期自動回測（預設每 168 小時 = 7 日）。"""
    return bt.set_auto(enabled=enabled, interval_hours=interval_hours)


@app.get("/api/lookup")
def api_lookup(q: str = Query(min_length=1)):
    """Suggest tickers for a partial name/query using yfinance search."""
    q = q.strip()
    out = []
    try:
        import yfinance as yf
        res = yf.Search(q, max_results=10)
        for item in (getattr(res, "quotes", None) or []):
            sym = item.get("symbol")
            if not sym:
                continue
            if item.get("quoteType", "") not in ("EQUITY", "ETF", "MUTUALFUND", "INDEX", "CRYPTOCURRENCY"):
                continue
            out.append({"symbol": sym,
                        "name": item.get("shortname") or item.get("longname") or sym,
                        "exchange": item.get("exchDisp") or item.get("exchange") or "",
                        "type": item.get("quoteType", "")})
    except Exception:
        pass
    if not out:
        out = [{"symbol": canonical(q), "name": "", "exchange": "", "type": "EQUITY"}]
    return {"results": out[:10]}
