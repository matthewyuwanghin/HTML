"""Screener: score a large universe in bulk and rank it.

Key design points
-----------------
* Price history is fetched with **one** yfinance call per 120 symbols (see
  ``data.bulk_history``) instead of one call per symbol. 455 tickers take
  ~30 s cold and ~0 s warm.
* Basic metrics (score, returns, RSI, volatility, distance from high) come
  from price history alone, so the whole universe can be ranked cheaply.
* Deep fundamental metrics are fetched lazily per ticker when you open the
  detail page, so screening never blocks on 455 ``.info`` requests.
* The universe is preloaded in the background at startup, so the first page
  view is already warm.
"""
from __future__ import annotations

import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import pandas as pd

from .analysis import analyze_technical, _num, _fmt_money
from .patterns import detect_all, resonance, weighted_resonance, PATTERN_GROUP
from .data import get_info, get_dividends_12m, bulk_history
from .universe import DEFAULT_UNIVERSE, asset_type

_TECH_LABEL_ZH = {
    "Strong uptrend": "強勢上升",
    "Uptrend": "上升趨勢",
    "Mixed / ranging": "橫行整固",
    "Downtrend": "下跌趨勢",
    "Strong downtrend": "弱勢下跌",
}

PERIOD = os.environ.get("SCREEN_PERIOD", "1y")
MAX_SYMBOLS = int(os.environ.get("MAX_SYMBOLS", "600"))

# legacy name kept for the README / API docs
DEFAULT_WATCHLIST = DEFAULT_UNIVERSE

_memo: dict = {}
_MEMO_TTL = 900          # full result set reused for 15 min
_ROW_CACHE: dict = {}    # ticker -> (last_date, row) : avoids recomputing indicators
_PAT_CACHE: dict = {}    # ticker -> (last_date, patterns) : avoids recomputing 45 detectors
_lock = threading.Lock()
_state = {"status": "idle", "done": 0, "total": 0, "started": None, "finished": None}


# ------------------------------------------------------------------ helpers
def _spark(df: pd.DataFrame, w: int = 92, h: int = 30) -> str:
    c = df["Close"].tail(32)
    if len(c) < 2:
        return ""
    lo, hi = float(c.min()), float(c.max())
    rng = (hi - lo) or 1.0
    n = len(c)
    pts = []
    for i, v in enumerate(c.values):
        x = 2 + (w - 4) * i / (n - 1)
        y = 3 + (h - 6) * (1 - (float(v) - lo) / rng)
        pts.append(f"{x:.1f},{y:.1f}")
    up = float(c.iloc[-1]) >= float(c.iloc[0])
    col = "#22c55e" if up else "#ef4444"
    joined = " ".join(pts)
    return (f'<svg viewBox="0 0 {w} {h}" width="{w}" height="{h}" class="spark">'
            f'<polyline points="{joined}" fill="none" stroke="{col}" stroke-width="1.6" '
            f'stroke-linejoin="round" stroke-linecap="round"/></svg>')


def _candles(df: pd.DataFrame, w: int = 118, h: int = 46, n: int = 26) -> str:
    """迷你 K 線（蠟燭）圖。比折線圖保留更多資訊：開高低收 + 陰陽燭。"""
    d = df.tail(n)
    if len(d) < 3:
        return ""
    try:
        o = d["Open"].to_numpy(dtype=float)
        hi = d["High"].to_numpy(dtype=float)
        lo = d["Low"].to_numpy(dtype=float)
        c = d["Close"].to_numpy(dtype=float)
    except Exception:
        return ""

    lo_v, hi_v = float(lo.min()), float(hi.max())
    rng = (hi_v - lo_v) or 1.0
    pad_top, pad_bot = 3, 3
    plot_h = h - pad_top - pad_bot
    slot = (w - 8) / len(d)
    body_w = max(1.6, slot * 0.62)

    def y(v: float) -> float:
        return pad_top + plot_h * (1 - (float(v) - lo_v) / rng)

    bars = []
    for i in range(len(d)):
        x = 4 + slot * (i + 0.5)
        up = c[i] >= o[i]
        col = "#22c55e" if up else "#ef4444"
        # 影線
        bars.append(
            f'<line x1="{x:.1f}" y1="{y(hi[i]):.1f}" x2="{x:.1f}" y2="{y(lo[i]):.1f}" '
            f'stroke="{col}" stroke-width="0.9" opacity="0.72"/>')
        # 實體
        top, bot = y(max(o[i], c[i])), y(min(o[i], c[i]))
        bh = max(0.9, bot - top)
        bars.append(
            f'<rect x="{x - body_w / 2:.1f}" y="{top:.1f}" width="{body_w:.1f}" '
            f'height="{bh:.1f}" fill="{"none" if up else col}" '
            f'stroke="{col}" stroke-width="0.9" rx="0.4"/>')

    # 20 日均線（若足夠長）
    ma = ""
    if len(df) >= 20:
        ma_vals = df["Close"].rolling(20).mean().tail(n).to_numpy(dtype=float)
        pts = []
        for i, v in enumerate(ma_vals):
            if v == v:  # not NaN
                pts.append(f"{4 + slot * (i + 0.5):.1f},{y(v):.1f}")
        if len(pts) > 2:
            ma = (f'<polyline points="{" ".join(pts)}" fill="none" stroke="#5b8def" '
                  f'stroke-width="1.1" opacity="0.8" stroke-linejoin="round"/>')

    return (f'<svg viewBox="0 0 {w} {h}" width="{w}" height="{h}" class="candles">'
            f'{ma}{"".join(bars)}</svg>')


def _return_pct(c: pd.Series, n: int) -> float | None:
    if len(c) <= n:
        return None
    base = float(c.iloc[-1 - n])
    if base == 0:
        return None
    return _num((float(c.iloc[-1]) / base - 1) * 100)


def _volatility(c: pd.Series, n: int = 63) -> float | None:
    r = c.tail(n).pct_change().dropna()
    if len(r) < 10:
        return None
    return _num(float(r.std()) * (252 ** 0.5) * 100)


_NAMES: dict = {}
_NAMES_LOADED = {"n": 0}


def load_names(tickers: list[str], workers: int = 8) -> int:
    """Populate _NAMES from .info in parallel (cached on disk by data.get_info)."""
    def work(t: str):
        try:
            info = get_info(t)
            nm = info.get("shortName") or info.get("longName")
            if nm:
                return t, nm
        except Exception:
            pass
        return None

    got = 0
    todo = [t for t in tickers if t not in _NAMES]
    if not todo:
        return 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for f in as_completed([ex.submit(work, t) for t in todo]):
            try:
                r = f.result()
            except Exception:
                continue
            if r:
                _NAMES[r[0]] = r[1]
                got += 1
    _NAMES_LOADED["n"] = len(_NAMES)
    return got


def names_status() -> dict:
    return {"loaded": len(_NAMES), "total": len(DEFAULT_UNIVERSE)}


def gradeOf(score: float) -> str:
    """Letter grade for a score (same thresholds as analysis.combined_verdict)."""
    return "A" if score >= 78 else "B" if score >= 68 else "C" if score >= 55 else "D" if score >= 42 else "F"


def _patterns_for(ticker: str, df: pd.DataFrame) -> dict:
    """形態偵測 + 共振分數，按交易日快取。"""
    try:
        stamp = df.index[-1]
    except Exception:
        stamp = None
    hit = _PAT_CACHE.get(ticker)
    if hit and hit[0] == stamp:
        return hit[1]
    try:
        pats = detect_all(df)
    except Exception:
        pats = []
    data = {"patterns": pats,
            "resonance": resonance(pats),
            "weighted": weighted_resonance(pats)}
    _PAT_CACHE[ticker] = (stamp, data)
    return data


def _row_from_history(ticker: str, df: pd.DataFrame, info: dict | None) -> dict:
    """Cheap row built from price history only (no .info call)."""
    info = info or {}
    c = df["Close"]
    last = float(c.iloc[-1])
    prev = float(c.iloc[-2]) if len(c) > 1 else last
    tech = analyze_technical(df, info)
    hi = float(c.tail(252).max())
    lo = float(c.tail(252).min())
    kind = asset_type(ticker)
    _pinfo = _patterns_for(ticker, df)
    pats = _pinfo["patterns"]
    _res = _pinfo["resonance"]
    _wres = _pinfo["weighted"]
    return {
        "ticker": ticker,
        "name": (info or {}).get("shortName") or (info or {}).get("longName")
                or _NAMES.get(ticker) or _FALLBACK_NAMES.get(ticker, ticker),
        "type": kind,
        "price": _num(last),
        "change_pct": _num((last / prev - 1) * 100 if prev else None),
        "returns": {
            "1W": _return_pct(c, 5),
            "1M": _return_pct(c, 21),
            "3M": _return_pct(c, 63),
            "6M": _return_pct(c, 126),
            "1Y": _return_pct(c, 252),
        },
        "rsi": tech["rsi"],
        "tech_score": tech["score"],
        "fund_score": None,          # filled in on the detail page
        "score": tech["score"],      # provisional: technical only until fundamentals load
        "grade": None,
        "label": tech["label"],
        "label_zh": _TECH_LABEL_ZH.get(tech["label"], tech["label"]),
        "volatility": _volatility(c),
        "from_high": _num((last / hi - 1) * 100 if hi else None),
        "w52_low": _num(lo),
        "w52_high": _num(hi),
        "market_cap": None,
        "sector": None,
        "spark": _spark(df),
        "candles": _candles(df),
        "patterns": pats,
        "pattern_count": len(pats),
        "pattern_groups": sorted({PATTERN_GROUP.get(x, "other") for x in pats}),
        "resonance": _res["score"],
        "weighted_resonance": _wres["score"],
        "resonance_weighted": _wres["score"],
        "resonance_hit": _res["hit"],
        "resonance_missing": _res["missing"],
        "resonance_level": _res["level"],
        "pattern_dup": _res["dup"],
        "error": None,
    }


# Display names for the many tickers whose .info we deliberately skip.
_FALLBACK_NAMES = {
    "BTC-USD": "Bitcoin", "TQQQ": "ProShares UltraPro QQQ 3x", "SQQQ": "ProShares UltraPro Short QQQ 3x",
    "SPY": "SPDR S&P 500 ETF", "QQQ": "Invesco QQQ Trust", "IWM": "iShares Russell 2000",
    "DIA": "SPDR Dow Jones Industrial Average", "GLD": "SPDR Gold Shares", "SLV": "iShares Silver Trust",
    "TLT": "iShares 20+ Year Treasury Bond", "USO": "United States Oil Fund", "HYG": "iShares iBoxx High Yield",
    "ACWI": "iShares MSCI ACWI", "EEM": "iShares MSCI Emerging Markets", "FXI": "iShares China Large-Cap",
    "INDA": "iShares MSCI India", "EWJ": "iShares MSCI Japan", "HEWJ": "iShares Currency Hedged MSCI Japan",
    "DBJP": "Xtrackers MSCI Japan Hedged", "EMXC": "iShares MSCI Emerging Mkts ex China",
    "XLE": "Energy Select Sector SPDR", "XLF": "Financial Select Sector SPDR", "IGV": "iShares Expanded Tech-Software",
    "ARKK": "ARK Innovation ETF", "ARKG": "ARK Genomic Revolution", "ARKQ": "ARK Autonomous Tech",
    "ARKF": "ARK Fintech Innovation", "IBIT": "iShares Bitcoin Trust", "BITO": "ProShares Bitcoin Strategy",
    "GBTC": "Grayscale Bitcoin Trust", "ETHA": "iShares Ethereum Trust", "SOXL": "Direxion Semi Bull 3x",
    "SOXS": "Direxion Semi Bear 3x", "SCO": "ProShares UltraShort Bloomberg Crude",
    "VIXY": "ProShares VIX Short-Term Futures", "UVIX": "2x Long VIX Futures", "SPDN": "Direxion S&P 500 Bear 1x",
    "SDOW": "UltraPro Short Dow 30 3x", "TZA": "Direxion Small Cap Bear 3x", "TQQQ_": "",
    "SMR": "NuScale Power", "OKLO": "Oklo Inc.", "IONQ": "IonQ Inc.", "RGTI": "Rigetti Computing",
    "QBTS": "D-Wave Quantum", "QUBT": "Quantum Computing Inc.", "MSTR": "MicroStrategy",
    "MSTU": "T-Rex 2X Long MSTR", "TSLL": "Direxion Daily TSLA Bull 2x", "TSDD": "Direxion Daily TSLA Bear 2x",
    "CONL": "2x Long COIN", "KORU": "Direxion Daily South Korea Bull 3x", "MUU": "Direxion Daily MU Bull 2x",
    "GDX": "VanEck Gold Miners", "DRIP": "Direxion Daily Energy Bear 2x", "MREO": "Mereo BioPharma",
}


def warm(tickers: list[str] | None = None, force: bool = False) -> dict:
    """Populate the price-history cache for the whole universe."""
    tl = tickers or DEFAULT_UNIVERSE
    with _lock:
        _state.update(status="loading", done=0, total=len(tl), started=time.time(), finished=None)

    def progress(done: int, total: int):
        _state["done"] = done
        _state["total"] = total

    try:
        bulk_history(tl, period=PERIOD, refresh=force, progress=progress)
        # names are cheap to cache and make the table readable
        try:
            load_names(tl, workers=10)
        except Exception:
            pass
        with _lock:
            _state.update(status="ready", finished=time.time())
        _memo.clear()
        _ROW_CACHE.clear()
        _PAT_CACHE.clear()
    except Exception as e:  # noqa: BLE001
        with _lock:
            _state.update(status="error", error=str(e)[:200])
    return dict(_state)


def warm_async(tickers: list[str] | None = None, force: bool = False) -> None:
    threading.Thread(target=warm, args=(tickers, force), daemon=True).start()


def cache_status() -> dict:
    from .data import _path
    have = sum(1 for t in DEFAULT_UNIVERSE if _path(f"hist_{t}_{PERIOD}").exists())
    return {"cached": have, "total": len(DEFAULT_UNIVERSE), "state": dict(_state),
            "names": len(_NAMES)}


# ------------------------------------------------------------------ screen
def screen(tickers: list[str] | None = None, force: bool = False,
           min_score: float | None = None, max_score: float | None = None,
           types: list[str] | None = None) -> dict:
    tl = [t.upper() for t in (tickers or DEFAULT_UNIVERSE)][:MAX_SYMBOLS]
    key = ",".join(sorted(tl))
    hit = _memo.get(key)
    if hit and not force and time.time() - hit["ts"] < _MEMO_TTL:
        data = hit["data"]
    else:
        hist = bulk_history(tl, period=PERIOD, refresh=force)
        if len(_NAMES) < max(50, int(len(tl) * 0.5)):
            try:
                load_names(tl, workers=10)
            except Exception:
                pass

        # Fundamental scores already cached from previous detail views are free to reuse.
        cached_info = {}
        rows, errors = [], []
        for t in tl:
            df = hist.get(t)
            if df is None or len(df) < 30:
                errors.append({"ticker": t, "error": "no price data (delisted or unsupported)"})
                continue
            info = cached_info.get(t)
            stamp = df.index[-1]
            cached_row = _ROW_CACHE.get(t)
            if cached_row and cached_row[0] == stamp:
                rows.append(dict(cached_row[1]))
                continue
            try:
                row = _row_from_history(t, df, info)
                _ROW_CACHE[t] = (stamp, dict(row))
                rows.append(row)
            except Exception as e:  # noqa: BLE001
                errors.append({"ticker": t, "error": str(e)[:120]})

        # Apply any fundamental scores we already have cached on disk.
        for r in rows:
            cached = get_cached_info(r["ticker"])
            if cached:
                _apply_cached_fundamentals(r, cached)

        rows.sort(key=lambda r: r["score"], reverse=True)
        for i, r in enumerate(rows):
            r["rank"] = i + 1
        data = {
            "rows": rows, "errors": errors,
            "updated": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()),
            "universe": len(tl), "scored": len(rows),
            "cold": not hit,
        }
        _memo[key] = {"ts": time.time(), "data": data}

    rows = data["rows"]
    if min_score is not None:
        rows = [r for r in rows if r["score"] >= min_score]
    if max_score is not None:
        rows = [r for r in rows if r["score"] <= max_score]
    if types:
        rows = [r for r in rows if r["type"] in types]
    out = dict(data)
    out["rows"] = rows
    out["filtered"] = len(rows)
    return out


# ------------------------------------------------------------------ deep view
_INFO_MEMO: dict = {}


def get_cached_info(ticker: str) -> dict | None:
    if ticker in _INFO_MEMO:
        return _INFO_MEMO[ticker]
    return None


def _apply_cached_fundamentals(row: dict, info: dict) -> None:
    """Best-effort: fold basics we already know into a screener row."""
    mcap = _num(info.get("marketCap"))
    row["market_cap"] = _fmt_money(mcap) if mcap else None
    row["sector"] = info.get("sector")
    name = info.get("shortName") or info.get("longName")
    if name:
        row["name"] = name


def hydrate(ticker: str, refresh: bool = False) -> dict:
    """Fetch fundamentals for one ticker and cache them for the screener."""
    info = get_info(ticker, refresh=refresh)
    if info:
        _INFO_MEMO[ticker] = info
    return info


def prefetch_fundamentals(tickers: list[str], workers: int = 8) -> int:
    """Warm .info + dividends for a list of tickers (used by the background job)."""
    def work(t: str):
        try:
            info = get_info(t)
            if info:
                _INFO_MEMO[t] = info
                try:
                    get_dividends_12m(t)
                except Exception:
                    pass
            return 1
        except Exception:
            return 0

    n = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for f in as_completed([ex.submit(work, t) for t in tickers]):
            try:
                n += f.result()
            except Exception:
                pass
    return n
