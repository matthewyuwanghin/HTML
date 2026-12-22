"""Analysis engine: technical indicators, fundamental metrics, scoring, SVG charts."""
from __future__ import annotations

import math
from datetime import datetime, timezone

import numpy as np
import pandas as pd


# ---------------------------------------------------------------- helpers
def _num(v):
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if (math.isnan(f) or math.isinf(f)) else f


def _clip(x: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, x))


def _r(x, n=2):
    v = _num(x)
    return None if v is None else round(v, n)


# ---------------------------------------------------------------- indicators
def sma(s: pd.Series, n: int) -> pd.Series:
    return s.rolling(n).mean()


def ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False).mean()


def rsi(close: pd.Series, n: int = 14) -> pd.Series:
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    rs = up / dn.replace(0, np.nan)
    return 100 - 100 / (1 + rs)


def macd(close: pd.Series, fast: int = 12, slow: int = 26, sig: int = 9):
    line = ema(close, fast) - ema(close, slow)
    signal = ema(line, sig)
    return line, signal, line - signal


def bollinger(close: pd.Series, n: int = 20, k: float = 2.0):
    mid = sma(close, n)
    sd = close.rolling(n).std()
    return mid - k * sd, mid, mid + k * sd


def atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    hl = df["High"] - df["Low"]
    hc = (df["High"] - df["Close"].shift()).abs()
    lc = (df["Low"] - df["Close"].shift()).abs()
    tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


def obv(df: pd.DataFrame) -> pd.Series:
    sign = np.sign(df["Close"].diff()).fillna(0)
    return (sign * df["Volume"]).cumsum()


def _slope_pct(series: pd.Series, n: int = 20) -> float | None:
    s = series.dropna()
    if len(s) < 2:
        return None
    y = s.tail(n).to_numpy(dtype=float)
    if len(y) < 2 or y[0] == 0:
        return None
    x = np.arange(len(y), dtype=float)
    m = np.polyfit(x, y, 1)[0]
    return float(m / abs(y[0]) * 100)


# ---------------------------------------------------------------- 交易日曆
# 股票一年約 252 支日K；加密貨幣 24/7，一年 365 支。用同一個 bar 數會令
# BTC 嘅「1年回報 / 52週高低」變成約 8 個月，所以要分開計。
def bars_per_year(index) -> int:
    if len(index) < 30:
        return 252
    return 365 if (index[-1] - index[-30]).days <= 32 else 252


def return_since(c: pd.Series, days: int) -> float | None:
    """同 `days` 個曆日前嘅收市比較（%）。歷史唔夠長回 None。"""
    if not len(c):
        return None
    target = c.index[-1] - pd.Timedelta(days=days)
    # yfinance period="1y" 由一年前「嗰日或之後第一個交易日」開始 → 容許 7 日誤差
    if c.index[0] > target + pd.Timedelta(days=7):
        return None
    base = float(c.iloc[max(c.index.searchsorted(target, side="right") - 1, 0)])
    return _num((float(c.iloc[-1]) / base - 1) * 100) if base else None


_STOCK_BARS = {"1D": 1, "1W": 5, "1M": 21, "3M": 63, "6M": 126, "3Y": 756}
_CAL_DAYS = {"1D": 1, "1W": 7, "1M": 30, "3M": 91, "6M": 182, "1Y": 365, "3Y": 1095}


def period_return(c: pd.Series, label: str) -> float | None:
    # 1Y 一定用曆日（股票一年通常只得 ~251 支，用 252 支永遠唔夠數）
    if label == "1Y" or bars_per_year(c.index) == 365:
        return return_since(c, _CAL_DAYS[label])
    n = _STOCK_BARS[label]
    if len(c) <= n:
        return None
    base = float(c.iloc[-1 - n])
    return _num((float(c.iloc[-1]) / base - 1) * 100) if base else None


def week52_range(df: pd.DataFrame) -> tuple[float, float]:
    """52 週最高 / 最低（用盤中 High / Low，唔淨係收市價）。"""
    sub = df.tail(bars_per_year(df.index))
    return float(sub["High"].max()), float(sub["Low"].min())


def week52_position(close: float, hi: float | None, lo: float | None) -> float | None:
    if hi is None or lo is None or hi <= lo:
        return None
    return _clip((close - lo) / (hi - lo) * 100)


# ---------------------------------------------------------------- technical analysis
def analyze_technical(df: pd.DataFrame, info: dict) -> dict:
    df = df.copy()
    c = df["Close"]
    last = float(c.iloc[-1])
    prev = float(c.iloc[-2]) if len(c) > 1 else last

    ret = {}
    for label in ("1D", "1W", "1M", "3M", "6M", "1Y", "3Y"):
        v = period_return(c, label)
        if v is not None:
            ret[label] = _r(v)

    ma_defs = {"MA20": 20, "MA50": 50, "MA100": 100, "MA200": 200}
    mas = {k: (sma(c, n) if len(c) >= max(n, 2) else pd.Series(dtype=float)) for k, n in ma_defs.items()}
    ma_values = {k: (_r(s.iloc[-1]) if len(s.dropna()) else None) for k, s in mas.items()}
    ma_state = {}
    for k, s in mas.items():
        prev_s = s.iloc[-2] if len(s.dropna()) > 1 else None
        v = s.iloc[-1] if len(s.dropna()) else None
        if v is None or pd.isna(v):
            ma_state[k] = None
            continue
        ma_state[k] = {
            "above": bool(last > float(v)),
            "rising": bool(prev_s is not None and not pd.isna(prev_s) and v > prev_s),
        }

    r = rsi(c)
    rsi_val = _r(r.iloc[-1]) if len(r.dropna()) else None
    m_line, m_sig, m_hist = macd(c)
    macd_val = {"line": _r(m_line.iloc[-1]), "signal": _r(m_sig.iloc[-1]), "hist": _r(m_hist.iloc[-1])}
    b_lo, b_mid, b_hi = bollinger(c)
    boll = {"lower": _r(b_lo.iloc[-1]), "mid": _r(b_mid.iloc[-1]), "upper": _r(b_hi.iloc[-1])}
    a = atr(df)
    atr_val = _r(a.iloc[-1])
    atr_pct = _r(a.iloc[-1] / last * 100) if _num(a.iloc[-1]) else None

    range_hi, range_lo = week52_range(df)
    # Yahoo 嘅 fiftyTwoWeekHigh/Low 有時係未調整拆股（或者係壞數據），同我哋自己
    # 條歷史可以差幾個數量級（例：SXTC 報 209,400,000、FGL 報 3,163）。
    # 只信「同自己計出嚟相差 3 倍之內」嘅官方值，否則用自己嘅。
    _info_hi, _info_lo = _num(info.get("fiftyTwoWeekHigh")), _num(info.get("fiftyTwoWeekLow"))
    _hi_ok = _info_hi and _info_hi > 0 and (_info_hi <= range_hi * 3 or range_hi <= 0)
    _lo_ok = _info_lo and _info_lo > 0 and (_info_lo * 3 >= range_lo or range_lo <= 0)
    hi52 = (_info_hi if _hi_ok else None) or _num(range_hi) or last
    lo52 = (_info_lo if _lo_ok else None) or _num(range_lo) or last
    w52pos = _r(week52_position(last, hi52, lo52), 0)

    o = obv(df)
    obv_up = None
    if len(o.dropna()) > 21:
        obv_up = bool(o.iloc[-1] > o.iloc[-21])

    vol_s = df["Volume"].tail(20)
    vol_avg = float(vol_s.mean()) if len(vol_s) else 0.0

    # ---- signals & score
    score = 50.0
    signals: list[dict] = []

    def sig(name, verdict, detail, pts, tone, data=None):
        nonlocal score
        score += pts
        signals.append({"name": name, "verdict": verdict, "detail": detail,
                        "points": pts, "tone": tone, "data": data or {}})

    ms = ma_state or {}
    st50, st200 = (ms.get("MA50") or {}), (ms.get("MA200") or {})
    a50, a200 = bool(st50.get("above")), bool(st200.get("above"))
    r50, r200 = bool(st50.get("rising")), bool(st200.get("rising"))
    golden = bool(ma_values.get("MA50") and ma_values.get("MA200") and ma_values["MA50"] > ma_values["MA200"])

    if a50 and a200:
        pts = 18 if (r50 and r200) else 13
        sig("Trend", "Bullish", "Price above the 50 and 200-day averages", pts, "good")
    elif a200 and not a50:
        sig("Trend", "Caution", "Above the 200-day but below the 50-day – momentum fading", -4, "warn")
    elif a50 and not a200:
        sig("Trend", "Caution", "Long-term trend broken, but short-term bounce underway", -10, "warn")
    else:
        sig("Trend", "Bearish", "Price below the 50 and 200-day averages", -16, "bad")

    if rsi_val is not None:
        if rsi_val >= 70:
            sig("RSI (14)", "Overbought", f"RSI at {rsi_val:.0f} – stretched, buy pullbacks instead of chasing", -6, "warn",
                data={"rsi": rsi_val})
        elif rsi_val >= 55:
            sig("RSI (14)", "Positive", f"RSI at {rsi_val:.0f} – momentum with room to run", 8, "good",
                data={"rsi": rsi_val})
        elif rsi_val >= 45:
            sig("RSI (14)", "Neutral", f"RSI at {rsi_val:.0f} – balanced", 0, "neutral",
                data={"rsi": rsi_val})
        elif rsi_val >= 30:
            sig("RSI (14)", "Soft", f"RSI at {rsi_val:.0f} – weak, watch for a turn", -5, "warn",
                data={"rsi": rsi_val})
        else:
            sig("RSI (14)", "Oversold", f"RSI at {rsi_val:.0f} – washout zone, a bounce is likely", 4, "warn",
                data={"rsi": rsi_val})

    mh = m_hist.iloc[-1] if len(m_hist.dropna()) else None
    mp = m_hist.iloc[-2] if len(m_hist.dropna()) > 1 else None
    if mh is not None and not pd.isna(mh):
        if mh > 0 and (mp is None or mh >= mp):
            sig("MACD", "Bullish", "MACD above signal, histogram expanding", 10, "good")
        elif mh > 0:
            sig("MACD", "Cooling", "MACD above signal but fading", 3, "neutral")
        elif mp is not None and not pd.isna(mp) and mh > mp:
            sig("MACD", "Improving", "Histogram turning up from below zero", 5, "warn")
        else:
            sig("MACD", "Bearish", "MACD below signal, downward pressure", -10, "bad")

    if w52pos is not None and hi52:
        dist = (last / hi52 - 1) * 100
        if dist > -3:
            sig("52-Week Range", "At highs", f"Within {abs(dist):.1f}% of the 52-week high (${hi52:,.2f})", 7, "good",
            data={"dist": abs(dist), "hi52": hi52})
        elif w52pos >= 60:
            sig("52-Week Range", "Strong", f"In the top {round(100 - w52pos):.0f}% of its 52-week range", 4, "good",
            data={"top_pct": round(100 - w52pos)})
        elif w52pos >= 30:
            sig("52-Week Range", "Mid-range", f"{w52pos:.0f}% up the 52-week range", 0, "neutral",
            data={"pos": w52pos})
        else:
            sig("52-Week Range", "Weak", f"Only {w52pos:.0f}% up the 52-week range, {abs(dist):.0f}% off highs", -7, "bad",
            data={"pos": w52pos, "dist": abs(dist)})

    if golden:
        sig("50/200-day cross", "Golden", "50-day average above the 200-day (bullish regime)", 5, "good")
    elif ma_values.get("MA50") and ma_values.get("MA200"):
        sig("50/200-day cross", "Death cross", "50-day average below the 200-day (bearish regime)", -8, "bad")

    if obv_up is not None:
        price_up = len(c) > 21 and c.iloc[-1] > c.iloc[-21]
        if obv_up and price_up:
            sig("Volume (OBV)", "Confirming", "Volume flow supports the advance", 4, "good")
        elif not obv_up and not price_up:
            sig("Volume (OBV)", "Confirming", "Volume flow confirms the pullback", 0, "neutral")
        elif obv_up and not price_up:
            sig("Volume (OBV)", "Divergence +", "Accumulation while price dips – often leads higher", 3, "warn")
        else:
            sig("Volume (OBV)", "Divergence −", "Distribution into strength – watch out", -4, "warn")

    if vol_avg > 0 and len(c) > 1:
        ratio = float(df["Volume"].iloc[-1]) / vol_avg
        sig("Rel. Volume", "Active" if ratio > 1.3 else "Normal",
            f"Latest session traded {ratio * 100:.0f}% of the 20-day average", 0, "neutral",
            data={"ratio": ratio * 100})

    score = _clip(50 + (score - 50) * 0.85, 4, 96)  # slight compression so nothing pins at the rails
    label = ("Strong uptrend" if score >= 75 else "Uptrend" if score >= 62 else
             "Mixed / ranging" if score >= 42 else "Downtrend" if score >= 28 else "Strong downtrend")

    perf_3y = _r((last / float(c.iloc[0]) - 1) * 100) if len(c) > 100 else None

    return {
        "price": _r(last), "prev_close": _r(prev),
        "change": _r(last - prev), "change_pct": _r((last / prev - 1) * 100 if prev else None),
        "returns": ret, "perf_3y": perf_3y,
        "ma": ma_values, "ma_state": ma_state,
        "rsi": rsi_val, "macd": macd_val, "bollinger": boll, "atr": atr_val, "atr_pct": atr_pct,
        "w52": {"high": _r(hi52), "low": _r(lo52), "pos": w52pos},
        "obv_trend": obv_up, "vol_avg": round(vol_avg) if vol_avg else None,
        "avg_volume": _num(info.get("averageVolume")),
        "score": round(score, 0), "label": label,
        "signals": signals,
        "last_date": df.index[-1].strftime("%Y-%m-%d"),
    }


# ---------------------------------------------------------------- fundamentals
def analyze_fundamentals(info: dict, price: float, div12: float, tech: dict) -> dict:
    cur = info.get("currency") or "USD"
    mcap = _num(info.get("marketCap"))
    pe = _num(info.get("trailingPE"))
    fpe = _num(info.get("forwardPE"))
    ps = _num(info.get("priceToSalesTrailing12Months"))
    pb = _num(info.get("priceToBook"))  # exposed via metrics for context
    ev_ebitda = _num(info.get("enterpriseToEbitda"))
    peg = _num(info.get("pegRatio"))
    eg = _num(info.get("earningsGrowth"))
    rg = _num(info.get("revenueGrowth"))
    pm = _num(info.get("profitMargins"))
    om = _num(info.get("operatingMargins"))  # available for extension
    gm = _num(info.get("grossMargins"))
    roe = _num(info.get("returnOnEquity"))
    fcf = _num(info.get("freeCashflow"))
    de = _num(info.get("debtToEquity"))
    cr = _num(info.get("currentRatio"))
    dq = _num(info.get("earningsQuarterlyGrowth"))
    # Prefer the actual 12-month cash dividend; yfinance's dividendYield is unit-inconsistent
    # across tickers (0.3 = 0.3% for AAPL but 0.019 = 1.9% for JPM), so only trust it as a fallback.
    dy = None
    if price and div12 and div12 > 0:
        dy = div12 / price
    if not dy:
        cand = _num(info.get("trailingAnnualDividendYield"))
        if cand and 0 < cand < 0.25:
            dy = cand
        else:
            cand = _num(info.get("dividendYield"))
            if cand and 0 < cand < 25:
                dy = cand / 100.0

    tgt_mean = _num(info.get("targetMeanPrice"))
    tgt_hi = _num(info.get("targetHighPrice"))
    tgt_lo = _num(info.get("targetLowPrice"))
    rec_mean = _num(info.get("recommendationMean"))
    n_an = _num(info.get("numberOfAnalystOpinions"))

    raw = 50.0
    metrics: list[dict] = []

    def m(name, value, fmt, verdict, pts, tone, hint=None):
        nonlocal raw
        raw += pts
        metrics.append({"name": name, "value": value, "fmt": fmt, "verdict": verdict,
                        "points": pts, "tone": tone, "hint": hint})

    # Valuation — judged relative to the market's own multiple (~22x TTM), floored by absolute levels
    def pe_points(p: float) -> tuple[int, str, str]:
        ratio = p / 22.0
        if ratio <= 0.55:
            return 12, "Deep value", "good"
        if ratio <= 0.8:
            return 9, "Cheap vs market", "good"
        if ratio <= 1.1:
            return 5, "In line with market", "good"
        if ratio <= 1.6:
            return -3, "Rich vs market", "neutral"
        if ratio <= 2.3:
            return -8, "Expensive vs market", "warn"
        return -12, "Priced for perfection", "bad"

    if pe is not None and pe > 0:
        pts, verdict, tone = pe_points(pe)
        if pe < 15 and pts < 12:
            pts, verdict, tone = 12, "Cheap in absolute terms", "good"
        m("P/E (TTM)", pe, "x", verdict, pts, tone, "大市約 22 倍")
    else:
        m("P/E (TTM)", None, "x", "n/a", 0, "neutral", "No positive TTM earnings")

    if ps is not None and ps > 0:
        if ps < 3:
            m("P/S", ps, "x", "Low", 8, "good")
        elif ps < 8:
            m("P/S", ps, "x", "Moderate", 4, "good")
        elif ps < 15:
            m("P/S", ps, "x", "High", -3, "neutral")
        else:
            m("P/S", ps, "x", "Very high", -7, "warn")

    if ev_ebitda is not None and ev_ebitda > 0:
        if ev_ebitda < 10:
            m("EV/EBITDA", ev_ebitda, "x", "Attractive", 7, "good")
        elif ev_ebitda < 16:
            m("EV/EBITDA", ev_ebitda, "x", "Fair", 4, "good")
        elif ev_ebitda < 24:
            m("EV/EBITDA", ev_ebitda, "x", "Elevated", -2, "neutral")
        elif ev_ebitda < 32:
            m("EV/EBITDA", ev_ebitda, "x", "Stretched", -5, "warn")
        else:
            m("EV/EBITDA", ev_ebitda, "x", "Very stretched", -8, "bad")

    if fpe is not None and fpe > 0 and pe is not None and pe > 0:
        if fpe < pe * 0.85:
            m("Forward vs TTM P/E", fpe, "x", "Earnings expected to grow", 4, "good",
              f"預測 {_r(fpe)}x vs 往績 {_r(pe)}x")
        elif fpe > pe * 1.1:
            m("Forward vs TTM P/E", fpe, "x", "Earnings expected to fall", -3, "warn")

    # Growth
    if rg is not None:
        if rg >= 0.15:
            m("Revenue growth (YoY)", rg * 100, "%", "Fast", 10, "good")
        elif rg >= 0.05:
            m("Revenue growth (YoY)", rg * 100, "%", "Solid", 7, "good")
        elif rg >= 0:
            m("Revenue growth (YoY)", rg * 100, "%", "Slow", 2, "neutral")
        else:
            m("Revenue growth (YoY)", rg * 100, "%", "Declining", -8, "bad")

    if eg is not None:
        if eg >= 0.2:
            m("Earnings growth (YoY)", eg * 100, "%", "Explosive", 8, "good")
        elif eg >= 0.05:
            m("Earnings growth (YoY)", eg * 100, "%", "Growing", 6, "good")
        elif eg >= -0.05:
            m("Earnings growth (YoY)", eg * 100, "%", "Flat", 0, "neutral")
        else:
            m("Earnings growth (YoY)", eg * 100, "%", "Shrinking", -8, "bad")
    elif dq is not None:
        pts = 8 if dq >= 0.1 else (3 if dq >= 0 else -8)
        m("Earnings growth (QoQ)", dq * 100, "%", "Growing" if dq >= 0 else "Shrinking", pts,
          "good" if dq >= 0 else "bad")

    if peg is not None and peg > 0:
        if peg < 1.0:
            m("PEG ratio", peg, "", "Growth at a discount", 6, "good")
        elif peg < 1.8:
            m("PEG ratio", peg, "", "Fairly priced growth", 3, "good")
        elif peg < 3.0:
            m("PEG ratio", peg, "", "Paying up for growth", -3, "neutral")
        else:
            m("PEG ratio", peg, "", "Expensive vs growth", -6, "warn")

    # Quality / profitability
    if pm is not None:
        if pm >= 0.2:
            m("Net margin", pm * 100, "%", "Excellent", 8, "good")
        elif pm >= 0.1:
            m("Net margin", pm * 100, "%", "Good", 6, "good")
        elif pm >= 0.03:
            m("Net margin", pm * 100, "%", "Thin", 0, "neutral")
        else:
            m("Net margin", pm * 100, "%", "Very thin", -6, "bad")

    if om is not None:
        if om >= 0.25:
            m("Operating margin", om * 100, "%", "Excellent", 6, "good")
        elif om >= 0.12:
            m("Operating margin", om * 100, "%", "Healthy", 4, "good")
        elif om >= 0.05:
            m("Operating margin", om * 100, "%", "Modest", 1, "neutral")
        else:
            m("Operating margin", om * 100, "%", "Thin", -3, "warn")

    if pb is not None and pb > 0:
        if pb < 2:
            m("P/B", pb, "x", "Asset-cheap", 3, "good")
        elif pb < 6:
            m("P/B", pb, "x", "Normal", 1, "neutral")
        else:
            m("P/B", pb, "x", "Asset-rich", -1, "neutral")

    if gm is not None:
        if gm >= 0.5:
            m("Gross margin", gm * 100, "%", "Pricing power", 5, "good")
        elif gm >= 0.3:
            m("Gross margin", gm * 100, "%", "Decent", 2, "neutral")
        else:
            m("Gross margin", gm * 100, "%", "Low-margin business", -2, "warn")

    if roe is not None:
        if roe >= 0.2:
            m("Return on equity", roe * 100, "%", "Compounding machine", 8, "good")
        elif roe >= 0.1:
            m("Return on equity", roe * 100, "%", "Solid", 6, "good")
        elif roe >= 0:
            m("Return on equity", roe * 100, "%", "Weak", 0, "neutral")
        else:
            m("Return on equity", roe * 100, "%", "Negative", -7, "bad")

    # Balance sheet
    if de is not None:
        de_ratio = de / 100 if de > 5 else de  # yfinance reports percent
        if de_ratio < 0.4:
            m("Debt / Equity", de_ratio, "x", "Fortress balance sheet", 6, "good")
        elif de_ratio < 1.0:
            m("Debt / Equity", de_ratio, "x", "Manageable", 3, "good")
        elif de_ratio < 2.0:
            m("Debt / Equity", de_ratio, "x", "Leveraged", -4, "warn")
        else:
            m("Debt / Equity", de_ratio, "x", "Heavily leveraged", -8, "bad")

    if cr is not None:
        if cr >= 1.5:
            m("Current ratio", cr, "x", "Liquid", 4, "good")
        elif cr >= 1.0:
            m("Current ratio", cr, "x", "Adequate", 2, "neutral")
        else:
            m("Current ratio", cr, "x", "Tight liquidity", -4, "warn")

    # Cash & dividends
    fcf_yield = (fcf / mcap * 100) if (fcf and mcap) else None
    if fcf_yield is not None:
        if fcf_yield >= 4:
            m("FCF yield", fcf_yield, "%", "Cash machine", 8, "good")
        elif fcf_yield >= 1.5:
            m("FCF yield", fcf_yield, "%", "Positive", 5, "good")
        elif fcf_yield >= 0:
            m("FCF yield", fcf_yield, "%", "Thin", 1, "neutral")
        else:
            m("FCF yield", fcf_yield, "%", "Burning cash", -5, "bad")

    if dy is not None and dy > 0:
        m("Dividend yield", dy * 100, "%", "Pays a dividend" if dy < 0.04 else "High yield", 3, "good")
    else:
        m("Dividend yield", None, "%", "No dividend", 0, "neutral")

    # Analyst view
    if rec_mean is not None:
        verdict = ("Strong buy" if rec_mean <= 1.6 else "Buy" if rec_mean <= 2.4 else
                   "Hold" if rec_mean <= 3.2 else "Sell")
        tone = "good" if rec_mean <= 2.4 else "neutral" if rec_mean <= 3.2 else "bad"
        m("Analyst consensus", rec_mean, "/5", verdict, 0 if rec_mean <= 2.4 else -4 if rec_mean > 3.2 else -1,
          tone, f"{int(n_an) if n_an else '—'} 位分析師 · 1=強力買入, 5=沽出")

    score = _clip(50 + (raw - 50) * 0.62)  # keep differentiation, cap runaway stacking
    val_label = ""
    vmults = [x for x in (pe, fpe, ps, ev_ebitda) if x is not None and x > 0]
    if vmults:
        rich = (sum(1 for x in (pe, fpe) if x is not None and x > 30)
                + (1 if (ps is not None and ps > 10) else 0)
                + (1 if (ev_ebitda is not None and ev_ebitda > 25) else 0))
        cheap = (sum(1 for x in (pe, fpe) if x is not None and x < 15)
                 + (1 if (ps is not None and ps < 3) else 0)
                 + (1 if (ev_ebitda is not None and ev_ebitda < 10) else 0))
        if rich >= 2:
            val_label = "Premium valuation"
        elif rich == 1:
            val_label = "Rich valuation"
        elif cheap >= 2:
            val_label = "Cheap valuation"
        else:
            val_label = "Reasonable valuation"
    label = val_label or ("Quality improving" if score >= 62 else "Mixed picture" if score >= 42 else "Deteriorating")

    upside = _r((tgt_mean / price - 1) * 100) if (tgt_mean and price) else None

    # Fair value (justified P/E + forward P/E blend, guard-railed)
    fair_candidates, notes = [], []
    ttm_eps = _num(info.get("trailingEps"))
    fwd_eps = _num(info.get("forwardEps"))
    # Earnings growth arrives as a fraction (0.14) or a percent (14.0) depending on the field/ticker.
    if eg is None:
        g_pct = 0.0
    elif abs(eg) <= 1.5:
        g_pct = eg * 100
    else:
        g_pct = eg
    g_pct = max(0.0, min(g_pct, 40.0))  # cap so a single blowout year can't justify any multiple
    roe_pct = ((roe * 100) if roe is not None else 0.0)
    roe_pct = max(0.0, min(roe_pct, 50.0))
    # Justified multiple stands on its own (growth + quality), NOT capped at the stock's own P/E —
    # otherwise the model could never conclude a stock is undervalued.
    justified = _clip(7 + 0.5 * g_pct + 0.3 * roe_pct, 7, 40)
    if price and ttm_eps and ttm_eps > 0:
        own_pe = price / ttm_eps
        # stay within a sane band around the market's own multiple for this name
        justified = _clip(justified, own_pe * 0.5, own_pe * 1.5)
    if ttm_eps and ttm_eps > 0 and price:
        fair_candidates.append(ttm_eps * justified)
        notes.append(f"TTM EPS ${ttm_eps:.2f} × {justified:.1f}x justified multiple")
    if fwd_eps and fwd_eps > 0 and price:
        fwd_mult = _clip(justified + 1.5, 10, 32)  # forward earnings get a modest premium
        fair_candidates.append(fwd_eps * fwd_mult)
        notes.append(f"Forward EPS ${fwd_eps:.2f} × {fwd_mult:.1f}x multiple")
    fair_value, fair_pinned, fair_raw = None, False, None
    if fair_candidates and price:
        fair_raw = sum(fair_candidates) / len(fair_candidates)
        # guard-rail: don't stray more than 45% from market price
        fair_value = min(max(fair_raw, price * 0.55), price * 1.45)
        fair_pinned = abs(fair_value - fair_raw) > 0.01  # model wanted to go outside the rail
        if fair_pinned:
            notes.append("Model estimate hit the ±45% guard rail — treat it as directional only.")
        notes.append(f"Estimated on {len(fair_candidates)} valuation model(s); never a price target.")
    margin_of_safety = _r((fair_value / price - 1) * 100) if (fair_value and price) else None

    return {
        "currency": cur, "score": round(score, 0), "label": label,
        "metrics": metrics, "fair_value": _r(fair_value), "fair_notes": notes,
        "fair_pinned": fair_pinned,
        "margin_of_safety": margin_of_safety, "fcf_yield": _r(fcf_yield),
        "up": {"mean": _r(tgt_mean), "high": _r(tgt_hi), "low": _r(tgt_lo), "upside": upside,
               "rec": _r(rec_mean), "n": int(n_an) if n_an else None,
               "key": info.get("recommendationKey")},
        "market_cap": mcap, "dividend_yield": _r(dy * 100) if dy else None,
        "beta": _r(_num(info.get("beta"))), "sector": info.get("sector"),
        "industry": info.get("industry"), "exchange": info.get("fullExchangeName") or info.get("exchange"),
    }


def combined_verdict(tscore: float, fscore: float, tech_available: bool = True) -> dict:
    if tech_available:
        total = tscore * 0.55 + fscore * 0.45
    else:
        total = fscore
    total = _clip(total)
    if total >= 78:
        grade, label = "A", "Strong setup"
    elif total >= 68:
        grade, label = "B", "Constructive"
    elif total >= 55:
        grade, label = "C", "Neutral"
    elif total >= 42:
        grade, label = "D", "Caution"
    else:
        grade, label = "F", "Weak setup"
    return {"score": round(total, 0), "grade": grade, "label": label,
            "tech_weight": 0.55 if tech_available else 0, "fund_weight": 0.45 if tech_available else 1}


# ---------------------------------------------------------------- SVG charts (inline, no JS libs)
PAL = {"up": "#22c55e", "down": "#ef4444", "line": "#5b8def", "purple": "#a78bfa",
       "grid": "#1e293b", "text": "#94a3b8", "faint": "#475569", "accent": "#38bdf8"}


def _fmt_money(v: float) -> str:
    if v is None:
        return "—"
    a = abs(v)
    if a >= 1e12:
        return f"${v / 1e12:.2f}T"
    if a >= 1e9:
        return f"${v / 1e9:.2f}B"
    if a >= 1e6:
        return f"${v / 1e6:.1f}M"
    if a >= 1e3:
        return f"${v / 1e3:.1f}K"
    return f"${v:,.2f}"


def _nice_ticks(lo: float, hi: float, n: int = 4):
    if hi <= lo:
        hi = lo + 1
    span = hi - lo
    raw = span / n
    mag = 10 ** math.floor(math.log10(raw))
    norm = raw / mag
    step = mag * (1 if norm < 1.5 else 2 if norm < 3 else 2.5 if norm < 7 else 10)
    start = math.ceil(lo / step) * step
    ticks = []
    v = start
    while v <= hi + step * 0.01:
        ticks.append(round(v, 6))
        v += step
    return ticks


def _path(points) -> str:
    return "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in points)


def chart_price(df: pd.DataFrame, ts: dict, width: int = 1000, height: int = 260) -> str:
    sub = df.tail(252)
    c = sub["Close"]
    n = len(c)
    if n < 2:
        return "<svg></svg>"
    pad_l, pad_r, pad_t, pad_b = 6, 54, 10, 20
    W, H = width, height
    iw, ih = W - pad_l - pad_r, H - pad_t - pad_b
    lo, hi = float(c.min()), float(c.max())
    lo, hi = lo - (hi - lo) * 0.06, hi + (hi - lo) * 0.06

    def X(i): return pad_l + iw * i / (n - 1)
    def Y(v): return pad_t + ih * (1 - (v - lo) / (hi - lo))

    last_y = Y(float(c.iloc[-1]))
    parts = [f'<svg viewBox="0 0 {W} {H}" preserveAspectRatio="none" class="svg-chart">']
    for t in _nice_ticks(lo, hi, 4):
        y = Y(t)
        parts.append(f'<line x1="{pad_l}" x2="{W - pad_r}" y1="{y:.1f}" y2="{y:.1f}" stroke="{PAL["grid"]}" stroke-width="1"/>')
        if abs(y - last_y) > 13:  # avoid colliding with the last-price badge
            parts.append(f'<text x="{W - pad_r + 6}" y="{y + 3.5:.1f}" fill="{PAL["text"]}" font-size="10">{t:,.0f}</text>')
    # MA lines
    for ma_n, col in ((20, "#f59e0b"), (50, "#38bdf8"), (200, "#a78bfa")):
        if len(df) >= ma_n:
            s = sma(df["Close"], ma_n).tail(252).reindex(sub.index)
            pts = [(X(i), Y(float(v))) for i, v in enumerate(s) if not pd.isna(v)]
            if len(pts) > 1:
                parts.append(f'<path d="{_path(pts)}" fill="none" stroke="{col}" stroke-width="1.6" opacity="0.9"/>')
    pts = [(X(i), Y(float(v))) for i, v in enumerate(c)]
    area = _path(pts) + f" L{X(n - 1):.1f},{pad_t + ih:.1f} L{X(0):.1f},{pad_t + ih:.1f} Z"
    grad = "gPrice"
    parts.append(f'<defs><linearGradient id="{grad}" x1="0" y1="0" x2="0" y2="1">'
                 f'<stop offset="0%" stop-color="{PAL["line"]}" stop-opacity="0.28"/>'
                 f'<stop offset="100%" stop-color="{PAL["line"]}" stop-opacity="0.02"/></linearGradient></defs>')
    parts.append(f'<path d="{area}" fill="url(#{grad})"/>')
    parts.append(f'<path d="{_path(pts)}" fill="none" stroke="{PAL["line"]}" stroke-width="2" stroke-linejoin="round"/>')
    # last price marker
    ly = Y(float(c.iloc[-1]))
    chg = (float(c.iloc[-1]) / float(c.iloc[-2]) - 1) * 100 if n > 1 else 0
    col = PAL["up"] if chg >= 0 else PAL["down"]
    parts.append(f'<line x1="{pad_l}" x2="{W - pad_r}" y1="{ly:.1f}" y2="{ly:.1f}" stroke="{col}" stroke-width="0.8" stroke-dasharray="3 4" opacity="0.6"/>')
    parts.append(f'<circle cx="{X(n - 1):.1f}" cy="{ly:.1f}" r="3.5" fill="{col}"/>')
    parts.append(f'<rect x="{W - pad_r + 2}" y="{ly - 9:.1f}" width="48" height="18" rx="3" fill="{col}"/>')
    parts.append(f'<text x="{W - pad_r + 26}" y="{ly + 4:.1f}" fill="#04121f" font-size="9.5" font-weight="700" text-anchor="middle">{float(c.iloc[-1]):,.0f}</text>')
    # x labels
    lbl_idx = [0, n // 4, n // 2, 3 * n // 4, n - 1]
    for i in lbl_idx:
        anchor = "start" if i == 0 else "end" if i == n - 1 else "middle"
        parts.append(f'<text x="{X(i):.1f}" y="{H - 4}" fill="{PAL["text"]}" font-size="10" text-anchor="{anchor}">{sub.index[i].strftime("%b %y")}</text>')
    parts.append("</svg>")
    return "".join(parts)


def chart_rsi(df: pd.DataFrame, width: int = 1000, height: int = 84) -> str:
    r = rsi(df["Close"]).tail(252)
    n = len(r)
    if n < 2:
        return "<svg></svg>"
    pad_l, pad_r, pad_t, pad_b = 6, 54, 6, 6
    W, H = width, height
    iw, ih = W - pad_l - pad_r, H - pad_t - pad_b

    def X(i): return pad_l + iw * i / (n - 1)
    def Y(v): return pad_t + ih * (1 - v / 100)

    parts = [f'<svg viewBox="0 0 {W} {H}" preserveAspectRatio="none" class="svg-chart">']
    for level, col in ((70, "#ef4444"), (30, "#22c55e"), (50, "#334155")):
        parts.append(f'<line x1="{pad_l}" x2="{W - pad_r}" y1="{Y(level):.1f}" y2="{Y(level):.1f}" stroke="{col}" stroke-width="0.8" stroke-dasharray="{"" if level == 50 else "3 4"}" opacity="{0.35 if level == 50 else 0.5}"/>')
    pts = [(X(i), Y(float(v))) for i, v in enumerate(r.values) if not math.isnan(v)]
    if len(pts) > 1:
        parts.append(f'<path d="{_path(pts)}" fill="none" stroke="{PAL["purple"]}" stroke-width="1.6"/>')
        last = r.dropna()
        if len(last):
            col = "#ef4444" if last.iloc[-1] >= 70 else "#22c55e" if last.iloc[-1] <= 30 else PAL["purple"]
            parts.append(f'<circle cx="{pts[-1][0]:.1f}" cy="{pts[-1][1]:.1f}" r="3" fill="{col}"/>')
    parts.append(f'<text x="{W - pad_r + 6}" y="{Y(70) + 3.5:.1f}" fill="{PAL["faint"]}" font-size="9">70</text>')
    parts.append(f'<text x="{W - pad_r + 6}" y="{Y(30) + 3.5:.1f}" fill="{PAL["faint"]}" font-size="9">30</text>')
    parts.append("</svg>")
    return "".join(parts)


def chart_macd(df: pd.DataFrame, width: int = 1000, height: int = 92) -> str:
    line, sig, hist = macd(df["Close"])
    line, sig, hist = line.tail(252), sig.tail(252), hist.tail(252)
    n = len(hist)
    if n < 2:
        return "<svg></svg>"
    pad_l, pad_r, pad_t, pad_b = 6, 54, 6, 6
    W, H = width, height
    iw, ih = W - pad_l - pad_r, H - pad_t - pad_b
    vals = pd.concat([line, sig]).dropna()
    m = max(abs(vals.min()), abs(vals.max())) * 1.15 if len(vals) else 1

    def X(i): return pad_l + iw * i / (n - 1)
    def Y(v): return pad_t + ih * (0.5 - v / (2 * m))

    parts = [f'<svg viewBox="0 0 {W} {H}" preserveAspectRatio="none" class="svg-chart">']
    parts.append(f'<line x1="{pad_l}" x2="{W - pad_r}" y1="{Y(0):.1f}" y2="{Y(0):.1f}" stroke="{PAL["grid"]}" stroke-width="1"/>')
    bw = max(1.0, iw / n * 0.55)
    for i, v in enumerate(hist.values):
        if math.isnan(v):
            continue
        col = "#22c55e" if v >= 0 else "#ef4444"
        y0, y1 = Y(0), Y(float(v))
        parts.append(f'<rect x="{X(i) - bw / 2:.1f}" y="{min(y0, y1):.1f}" width="{bw:.1f}" height="{max(0.8, abs(y1 - y0)):.1f}" fill="{col}" opacity="0.55"/>')
    for s, col in ((line, PAL["line"]), (sig, "#f59e0b")):
        pts = [(X(i), Y(float(v))) for i, v in enumerate(s.values) if not math.isnan(v)]
        if len(pts) > 1:
            parts.append(f'<path d="{_path(pts)}" fill="none" stroke="{col}" stroke-width="1.5"/>')
    parts.append("</svg>")
    return "".join(parts)


# ---------------------------------------------------------------- headline assembly
def build_analysis(raw: dict) -> dict:
    info = raw.get("info") or {}
    df = raw["history"]
    tech = analyze_technical(df, info)
    price = tech["price"] or _num(info.get("currentPrice")) or _num(info.get("regularMarketPrice"))
    fund = analyze_fundamentals(info, price, raw.get("div12") or 0.0, tech)
    verdict = combined_verdict(tech["score"], fund["score"])

    name = info.get("longName") or info.get("shortName") or raw["ticker"]
    return {
        "ticker": raw["ticker"], "name": name,
        "exchange": fund.pop("exchange", None) or "",
        "sector": fund.get("sector"), "industry": fund.get("industry"),
        "currency": fund.get("currency") or "USD",
        "price": tech["price"], "change": tech["change"], "change_pct": tech["change_pct"],
        "prev_close": tech["prev_close"],
        "market_cap": _fmt_money(fund.get("market_cap")),
        "market_cap_raw": fund.get("market_cap"),
        "technical": tech, "fundamental": fund, "verdict": verdict,
        "charts": {
            "price": chart_price(df, tech),
            "rsi": chart_rsi(df),
            "macd": chart_macd(df),
        },
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "as_of": tech["last_date"],
    }
