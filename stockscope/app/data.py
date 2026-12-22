"""Market data layer: yfinance fetch + on-disk cache with TTL."""
from __future__ import annotations

import os
import pickle
import threading
import time
from datetime import datetime
from datetime import time as dtime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import yfinance as yf

CACHE_DIR = Path(os.environ.get("STOCK_CACHE", str(Path.home() / "stock-analyzer" / ".cache")))
CACHE_DIR.mkdir(parents=True, exist_ok=True)

TTL_RAW = int(os.environ.get("CACHE_TTL", "900"))  # 15 min

_lock = threading.Lock()

INFO_KEYS = [
    "longName", "shortName", "exchange", "fullExchangeName", "sector", "industry",
    "currency", "marketCap", "currentPrice", "regularMarketPrice", "previousClose",
    "regularMarketPreviousClose", "fiftyTwoWeekHigh", "fiftyTwoWeekLow",
    "fiftyTwoWeekChange", "averageVolume", "averageVolume10days", "beta",
    "trailingPE", "forwardPE", "priceToSalesTrailing12Months", "priceToBook",
    "enterpriseToEbitda", "enterpriseValue", "pegRatio", "trailingEps", "forwardEps",
    "profitMargins", "operatingMargins", "grossMargins", "returnOnEquity",
    "returnOnAssets", "revenueGrowth", "earningsGrowth", "earningsQuarterlyGrowth",
    "debtToEquity", "currentRatio", "quickRatio", "freeCashflow", "operatingCashflow",
    "totalRevenue", "totalDebt", "totalCash", "sharesOutstanding", "dividendYield",
    "recommendationMean", "recommendationKey", "numberOfAnalystOpinions",
    "targetMeanPrice", "targetHighPrice", "targetLowPrice", "trailingAnnualDividendYield",
]


def _path(key: str) -> Path:
    return CACHE_DIR / f"{key}.pkl"


def _load(key: str, ttl: int):
    try:
        with _path(key).open("rb") as f:
            obj = pickle.load(f)
        if time.time() - float(obj.get("ts", 0)) < ttl:
            return obj.get("data")
    except Exception:
        pass
    return None


def _save(key: str, data) -> None:
    tmp = _path(key).with_suffix(".tmp")
    with _lock:
        try:
            with tmp.open("wb") as f:
                pickle.dump({"ts": time.time(), "data": data}, f, protocol=4)
            tmp.replace(_path(key))
        except Exception:
            pass


# ---------------------------------------------------------------- 未收市日K
# GitHub 排程 / 手動 run 可能喺美股交易時段跑，yfinance 會回傳「半日」嘅今日K。
# DAILY_CLOSE_ONLY=1（export_daily.py 會設定）→ 掉走未收定嗰支，淨係用收市數據。
_NY = ZoneInfo("America/New_York")
_US_CLOSE = dtime(16, 15)          # 收市後 15 分鐘先當收定


def drop_unfinished_bar(df: pd.DataFrame, ticker: str) -> pd.DataFrame:
    if df is None or len(df) == 0 or os.environ.get("DAILY_CLOSE_ONLY") != "1":
        return df
    if ticker.upper().endswith("-USD"):     # 加密貨幣 24/7 冇收市，最新一支 = 現價
        return df
    now = datetime.now(_NY)
    done = df.index[-1].date() < now.date() or now.time() >= _US_CLOSE
    return df if done else df.iloc[:-1]


def _clean_history(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or len(df) == 0:
        return pd.DataFrame()
    df = df.copy()
    if getattr(df.index, "tz", None) is not None:
        df.index = df.index.tz_localize(None)
    df = df[~df.index.duplicated(keep="last")].sort_index()
    df = df.dropna(subset=["Close"])
    return df


def get_history(ticker: str, period: str = "2y", refresh: bool = False) -> pd.DataFrame:
    key = f"hist_{ticker}_{period}"
    if not refresh:
        hit = _load(key, TTL_RAW)
        if hit is not None:
            return hit
    t = yf.Ticker(ticker)
    last_err: Exception | None = None
    for attempt in range(3):
        try:
            df = t.history(period=period, interval="1d", auto_adjust=True)
            df = drop_unfinished_bar(_clean_history(df), ticker)
            if len(df) >= 5:
                _save(key, df)
                return df
            if len(df) > 0:
                _save(key, df)
                return df
        except Exception as e:  # noqa: BLE001
            last_err = e
        time.sleep(0.7 * (attempt + 1))
    if last_err:
        raise LookupError(str(last_err))
    raise LookupError(f"No price history for {ticker}")


def get_info(ticker: str, refresh: bool = False) -> dict:
    key = f"info_{ticker}"
    if not refresh:
        hit = _load(key, TTL_RAW * 2)
        if hit is not None:
            return hit
    raw: dict = {}
    t = yf.Ticker(ticker)
    try:
        raw = t.get_info() or {}
    except Exception:
        try:
            raw = t.info or {}
        except Exception:
            raw = {}
    if not raw:
        # fast_info fallback (very light endpoint)
        try:
            fi = t.fast_info
            raw = {
                "currentPrice": fi.get("lastPrice"),
                "regularMarketPreviousClose": fi.get("previousClose"),
                "marketCap": fi.get("marketCap"),
                "fiftyTwoWeekHigh": fi.get("yearHigh"),
                "fiftyTwoWeekLow": fi.get("yearLow"),
                "currency": fi.get("currency", "USD"),
            }
            raw = {k: v for k, v in raw.items() if v is not None}
        except Exception:
            raw = {}
    info = {}
    for k in INFO_KEYS:
        v = raw.get(k)
        if isinstance(v, (int, float)) and v != v:  # NaN
            v = None
        info[k] = v
    _save(key, info)
    return info


def get_dividends_12m(ticker: str, refresh: bool = False) -> float:
    key = f"div_{ticker}"
    if not refresh:
        hit = _load(key, TTL_RAW * 4)
        if hit is not None:
            return float(hit)
    total = 0.0
    try:
        s = yf.Ticker(ticker).dividends
        if s is not None and len(s) > 0:
            if getattr(s.index, "tz", None) is not None:
                s.index = s.index.tz_localize(None)
            cutoff = pd.Timestamp.now() - pd.Timedelta(days=365)
            total = float(s[s.index >= cutoff].sum())
    except Exception:
        total = 0.0
    _save(key, total)
    return total


def get_raw(ticker: str, refresh: bool = False) -> dict:
    ticker = ticker.upper().strip()
    hist = get_history(ticker, refresh=refresh)
    if hist is None or hist.empty:
        raise LookupError(f"No price data found for {ticker}")
    info = get_info(ticker, refresh=refresh)
    div = get_dividends_12m(ticker, refresh=refresh)
    return {"ticker": ticker, "history": hist, "info": info or {}, "div12": div,
            "fetched": time.time()}


# ============================================================ bulk layer
# Used by the screener: one yfinance call fetches price history for every
# ticker instead of one call per ticker (≈20x faster for 400+ symbols).

BULK_CHUNK = 120          # symbols per yfinance download call
BULK_WORKERS = 4          # chunks fetched in parallel


def _history_from_bulk(df: pd.DataFrame, ticker: str) -> pd.DataFrame:
    """Slice one ticker's OHLCV out of a group_by='ticker' download frame."""
    try:
        if isinstance(df.columns, pd.MultiIndex):
            if ticker not in df.columns.get_level_values(0):
                return pd.DataFrame()
            sub = df[ticker].copy()
        else:
            sub = df.copy()
        sub = sub.dropna(subset=["Close"])
        sub = sub.loc[:, [c for c in ("Open", "High", "Low", "Close", "Volume") if c in sub.columns]]
        if getattr(sub.index, "tz", None) is not None:
            sub.index = sub.index.tz_localize(None)
        return drop_unfinished_bar(sub[~sub.index.duplicated(keep="last")].sort_index(), ticker)
    except Exception:
        return pd.DataFrame()


def bulk_history(tickers: list[str], period: str = "1y",
                 refresh: bool = False, progress=None) -> dict[str, pd.DataFrame]:
    """Fetch daily history for many tickers. Returns {ticker: DataFrame}.

    Cached per-ticker in the same store as get_history(), so a warm cache
    costs nothing and partial refreshes are cheap.
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed

    result: dict[str, pd.DataFrame] = {}
    missing: list[str] = []

    if not refresh:
        for t in tickers:
            hit = _load(f"hist_{t}_{period}", TTL_RAW)
            if hit is not None:
                result[t] = hit
            else:
                missing.append(t)
    else:
        missing = list(tickers)

    if not missing:
        if progress:
            progress(len(result), len(tickers))
        return result

    chunks = [missing[i:i + BULK_CHUNK] for i in range(0, len(missing), BULK_CHUNK)]
    done = {"n": len(result)}

    def fetch(chunk: list[str]):
        out: dict[str, pd.DataFrame] = {}
        for attempt in range(2):
            try:
                raw = yf.download(
                    chunk, period=period, interval="1d", group_by="ticker",
                    auto_adjust=True, threads=True, progress=False, timeout=30,
                )
                for t in chunk:
                    h = _history_from_bulk(raw, t)
                    if len(h) >= 5:
                        out[t] = h
                if len(out) >= max(1, int(len(chunk) * 0.7)):
                    break
            except Exception:
                time.sleep(1.0 + attempt)
        return out

    with ThreadPoolExecutor(max_workers=BULK_WORKERS) as ex:
        futs = [ex.submit(fetch, c) for c in chunks]
        for f in as_completed(futs):
            try:
                got = f.result()
            except Exception:
                continue
            for t, h in got.items():
                _save(f"hist_{t}_{period}", h)
                result[t] = h
            done["n"] = len(result)
            if progress:
                progress(done["n"], len(tickers))

    # Second pass: anything the bulk call missed, fetch one-by-one (cheap, rare).
    still = [t for t in missing if t not in result]
    if still:
        def solo(t: str):
            try:
                return t, get_history(t, period=period)
            except Exception:
                return t, None

        with ThreadPoolExecutor(max_workers=6) as ex:
            for fut in as_completed([ex.submit(solo, t) for t in still]):
                try:
                    t, h = fut.result()
                except Exception:
                    continue
                if h is not None and len(h) >= 5:
                    result[t] = h
                if progress:
                    progress(len(result), len(tickers))

    return result
