"""技術形態偵測引擎。

整合自用戶提供嘅 pattern scanner，但改用 bulk 下載嘅 DataFrame，
避免逐個 symbol 重新下載（快 100 倍以上）。

44 個形態分為 7 大類：
  chart       圖表形態（三角、雙底、杯柄…）
  ma          均線形態（黃金交叉、多頭排列…）
  momentum    動能指標（MACD、RSI、隨機指標…）
  trend       趨勢強度（ADX、更高高點…）
  volume      成交量（放量突破、OBV…）
  volatility  波動率（布林收縮、肯特納…）
  candle      K線形態（吞噬、錘子線…）
  breakout    突破形態（52週新高、整理突破…）
"""
from __future__ import annotations

import numpy as np
import pandas as pd


# ---------------------------------------------------------------- 共用工具
def _v(series) -> np.ndarray:
    """安全噉由 pandas/Series 抽出 numpy array。"""
    if isinstance(series, pd.Series):
        return series.to_numpy(dtype=float).ravel()
    if isinstance(series, np.ndarray):
        return series.astype(float).ravel()
    return np.asarray(series, dtype=float).ravel()


def _slope(y) -> float:
    y = _v(y)
    if len(y) < 2:
        return 0.0
    x = np.arange(len(y), dtype=float)
    try:
        m = np.polyfit(x, y, 1)[0]
        return float(m) if np.isfinite(m) else 0.0
    except Exception:
        return 0.0


def _slope_norm(y) -> float:
    """歸一化斜率（每期百分比變化）。"""
    y = _v(y)
    if len(y) < 2:
        return 0.0
    mean = float(np.mean(y))
    if mean == 0:
        return 0.0
    return _slope(y) / abs(mean) * 100


def _rsi(close: np.ndarray, period: int = 14) -> float:
    if len(close) < period + 1:
        return 50.0
    delta = np.diff(close)
    gain = np.where(delta > 0, delta, 0.0)
    loss = np.where(delta < 0, -delta, 0.0)
    ag, al = float(np.mean(gain[-period:])), float(np.mean(loss[-period:]))
    if al == 0:
        return 100.0
    rs = ag / al
    return float(100 - 100 / (1 + rs))


def _ema(s: np.ndarray, span: int) -> np.ndarray:
    return pd.Series(s).ewm(span=span, adjust=False).mean().to_numpy()


# ================================================================ 圖表形態
def chart_patterns(df: pd.DataFrame) -> list[str]:
    out: list[str] = []
    if len(df) < 10:
        return out
    high, low, close = _v(df["High"]), _v(df["Low"]), _v(df["Close"])

    # 上升三角形：平頂 + 抬底
    if len(df) >= 10:
        res = float(np.median(high[-10:]))
        flat = np.abs(high[-10:] - res) / (res + 1e-9) < 0.02
        if np.mean(flat) >= 0.6 and _slope_norm(low[-10:]) > 0.05:
            out.append("Triangle Ascending")

    # 水平阻力突破
    if len(df) >= 20 and float(close[-1]) > float(np.max(high[-20:-3])) * 1.005:
        out.append("Horizontal S/R Breakout")

    # 上升楔形
    if len(df) >= 10:
        hs, ls = _slope_norm(high[-10:]), _slope_norm(low[-10:])
        if hs > 0.005 and ls > 0.005 and hs < ls:
            out.append("Wedge Up")

    # 上升通道
    if len(df) >= 15:
        hs, ls = _slope_norm(high[-15:]), _slope_norm(low[-15:])
        mx = max(abs(hs), abs(ls))
        if mx > 0 and hs > 0.02 and ls > 0.02 and abs(hs - ls) / mx < 0.5:
            out.append("Channel Up")

    # 杯柄形態：左杯緣 -> 杯底 -> 右杯緣回升 -> 柄部小回調 -> 再次貼近右杯緣
    if len(df) >= 40:
        seg = close[-60:]
        min_idx = int(np.argmin(seg))
        left = seg[:min_idx]
        if len(left) >= 8 and len(seg) - min_idx >= 10:
            lip = float(np.max(left))
            bottom = float(seg[min_idx])
            right = seg[min_idx:]
            peak_rel = int(np.argmax(right))
            right_rim = float(right[peak_rel])
            handle = right[peak_rel:]
            cur = float(close[-1])
            depth = (lip - bottom) / (lip + 1e-9)
            if (0.12 <= depth <= 0.50 and right_rim >= lip * 0.95
                    and len(handle) >= 3):
                handle_low = float(np.min(handle))
                if (bottom * 1.05 <= handle_low <= right_rim * 0.97
                        and cur >= right_rim * 0.97):
                    out.append("Cup and Handle")

    # 雙底（W底）：最近 60 日內兩個相近低點，中間高過兩底至少 3%
    if len(df) >= 60:
        seg_low, seg_close = low[-60:], close[-60:]
        i1 = int(np.argmin(seg_low[:35]))
        i2 = 35 + int(np.argmin(seg_low[35:]))
        l1, l2 = float(seg_low[i1]), float(seg_low[i2])
        avg = (l1 + l2) / 2
        mid_peak = float(np.max(seg_close[i1:i2 + 1])) if i2 > i1 + 2 else 0.0
        if (i2 - i1 >= 10 and abs(l1 - l2) / (avg + 1e-9) < 0.05
                and mid_peak >= avg * 1.03
                and float(close[-1]) > max(l1, l2) * 1.02):
            out.append("Double Bottom")

    # 倒頭肩底：最近 90 日（左肩/頸/頭/頸/右肩），頭低過兩肩，現價企返頸線上
    if len(df) >= 90:
        w = low[-90:]
        sl = 18
        ls = float(np.min(w[:sl]))
        head = float(np.min(w[sl * 2:sl * 3]))
        rs = float(np.min(w[sl * 4:sl * 5]))
        avg_sh = (ls + rs) / 2
        neck = min(float(np.max(w[sl:sl * 2])), float(np.max(w[sl * 3:sl * 4])))
        if (head < ls * 0.98 and head < rs * 0.98
                and abs(ls - rs) / (avg_sh + 1e-9) < 0.08
                and float(close[-1]) > neck * 0.99):
            out.append("Inverse Head and Shoulders")

    # 牛旗：5 日內急升做旗桿，跟住 5 日窄幅消化
    if len(df) >= 16:
        pole_gain = float(close[-6] / (close[-11] + 1e-9) - 1.0)
        flag = close[-5:]
        flag_range = (float(np.max(flag)) - float(np.min(flag))) / (float(close[-6]) + 1e-9)
        if pole_gain >= 0.07 and flag_range <= 0.06 and abs(_slope_norm(flag)) < 0.3:
            out.append("Bull Flag")

    # 牛三角旗：急升之後，8 日內高點遞減、低點遞升收窄
    if len(df) >= 20:
        pole_gain = float(close[-9] / (close[-14] + 1e-9) - 1.0)
        wh, wl = high[-8:], low[-8:]
        contract = (float(np.max(wh[-4:])) - float(np.min(wl[-4:]))) < \
                   (float(np.max(wh[:4])) - float(np.min(wl[:4])))
        if (pole_gain >= 0.05 and _slope_norm(wh) < 0 and _slope_norm(wl) > 0
                and contract):
            out.append("Bull Pennant")

    # 圓弧底
    if len(df) >= 40:
        min_idx = int(np.argmin(close))
        if 0.2 < min_idx / len(close) < 0.8:
            left, right = close[:min_idx], close[min_idx:]
            if len(left) >= 5 and len(right) >= 5:
                if _slope_norm(left) < -0.005 and _slope_norm(right) > 0.005:
                    out.append("Rounding Bottom")

    # 三重底：最近 90 日三個相近低點，中間兩段高位回升過至少 3%
    if len(df) >= 90:
        w = low[-90:]
        wc = close[-90:]
        thirds = [w[:30], w[30:60], w[60:]]
        lows3 = [float(np.min(t)) for t in thirds]
        idx3 = [int(np.argmin(t)) for t in thirds]
        avg = float(np.mean(lows3))
        peak1 = float(np.max(wc[idx3[0]:idx3[1] + 1])) if idx3[1] > idx3[0] else 0.0
        peak2 = float(np.max(wc[30 + idx3[1]:60 + idx3[2] + 1])) if idx3[2] > idx3[1] else 0.0
        if (all(abs(x - avg) / (avg + 1e-9) < 0.05 for x in lows3)
                and peak1 >= avg * 1.03 and peak2 >= avg * 1.03
                and float(close[-1]) > max(lows3) * 1.02):
            out.append("Triple Bottom")

    return out


# ================================================================ 均線形態
def ma_patterns(df: pd.DataFrame) -> list[str]:
    out: list[str] = []
    close = _v(df["Close"])
    n = len(close)

    # 黃金交叉：50MA 升穿 200MA（最近 10 日內）
    if n >= 200:
        s = pd.Series(close)
        ma50 = s.rolling(50).mean().to_numpy()
        ma200 = s.rolling(200).mean().to_numpy()
        if np.isfinite(ma50[-1]) and np.isfinite(ma200[-1]) and ma50[-1] > ma200[-1]:
            recent = ma50[-10:-1] - ma200[-10:-1]
            if np.any(recent[np.isfinite(recent)] <= 0):
                out.append("Golden Cross")

    # 價格高於 20 同 50 日均線
    if n >= 50:
        cur = float(close[-1])
        if cur > float(np.mean(close[-20:])) and cur > float(np.mean(close[-50:])):
            out.append("Price Above MAs")

    # 均線多頭排列 10 > 20 > 50
    if n >= 50:
        if float(np.mean(close[-10:])) > float(np.mean(close[-20:])) > float(np.mean(close[-50:])):
            out.append("MA Bullish Alignment")

    # EMA 9/21 交叉
    if n >= 26:
        e9, e21 = _ema(close, 9), _ema(close, 21)
        if e9[-1] > e21[-1]:
            diff = e9[-5:-1] - e21[-5:-1]
            if np.any(diff <= 0):
                out.append("EMA Crossover")

    return out


# ================================================================ 動能指標
def momentum_patterns(df: pd.DataFrame) -> list[str]:
    out: list[str] = []
    close = _v(df["Close"])
    n = len(close)

    if n >= 35:
        e12, e26 = _ema(close, 12), _ema(close, 26)
        macd = e12 - e26
        signal = _ema(macd, 9)
        hist = macd - signal

        if macd[-1] > signal[-1]:
            out.append("MACD Bullish")
            recent = macd[-5:-1] - signal[-5:-1]
            if np.any(recent <= 0):
                out.append("MACD Crossover")

        if len(hist) >= 4 and hist[-1] > hist[-2] > hist[-3]:
            out.append("MACD Histogram Rising")

    # RSI
    if n >= 19:
        r = _rsi(close)
        if 45 <= r <= 75:
            out.append("RSI Bullish")
        if n >= 24:
            prev = _rsi(close[:-5])
            if r > 50 and prev < 50:
                out.append("RSI Breakout")

    # 隨機指標
    if n >= 22:
        high, low = _v(df["High"]), _v(df["Low"])
        k_period, d_period = 14, 3
        lo14 = pd.Series(low).rolling(k_period).min().to_numpy()
        hi14 = pd.Series(high).rolling(k_period).max().to_numpy()
        denom = hi14 - lo14 + 1e-9
        k = 100 * (close - lo14) / denom
        d = pd.Series(k).rolling(d_period).mean().to_numpy()
        if np.isfinite(k[-1]) and np.isfinite(d[-1]):
            if k[-1] > d[-1] and 20 < k[-1] < 80:
                out.append("Stochastic Bullish")

    return out


# ================================================================ 趨勢強度
def trend_patterns(df: pd.DataFrame) -> list[str]:
    out: list[str] = []
    close = _v(df["Close"])
    high, low = _v(df["High"]), _v(df["Low"])
    n = len(close)

    # ADX：計真 ADX（+DI/-DI 的 DX 再平滑），ADX >= 25 且 +DI > -DI 先算強勢
    if n >= 42:
        period = 14
        tr = np.maximum(high[1:] - low[1:],
                        np.maximum(np.abs(high[1:] - close[:-1]),
                                   np.abs(low[1:] - close[:-1])))
        up = high[1:] - high[:-1]
        dn = low[:-1] - low[1:]
        plus_dm = np.where((up > dn) & (up > 0), up, 0.0)
        minus_dm = np.where((dn > up) & (dn > 0), dn, 0.0)
        atr = pd.Series(tr).rolling(period).mean().to_numpy()
        pdi = 100 * pd.Series(plus_dm).rolling(period).mean().to_numpy() / (atr + 1e-9)
        mdi = 100 * pd.Series(minus_dm).rolling(period).mean().to_numpy() / (atr + 1e-9)
        denom = pdi + mdi + 1e-9
        dx = 100 * np.abs(pdi - mdi) / denom
        adx = pd.Series(dx).rolling(period).mean().to_numpy()
        if (np.isfinite(adx[-1]) and np.isfinite(pdi[-1]) and np.isfinite(mdi[-1])
                and adx[-1] >= 25 and pdi[-1] > mdi[-1]):
            out.append("ADX Strong Uptrend")

    # 更高高點 + 更高低點
    if n >= 15:
        p = 5
        rh1, rh2 = float(np.max(high[-p:])), float(np.max(high[-p * 2:-p]))
        rl1, rl2 = float(np.min(low[-p:])), float(np.min(low[-p * 2:-p]))
        if rh1 >= rh2 * 0.99 and rl1 >= rl2 * 0.99:
            out.append("Higher Highs Higher Lows")

    # Parabolic SAR（真演算法）：上升趨勢中 SAR 在價格之下為多頭
    if n >= 10:
        sar = float(low[0])
        ep = float(high[0])
        af = 0.02
        up_trend = True
        for i in range(1, n):
            sar = sar + af * (ep - sar)
            if up_trend:
                floor2 = float(low[i - 2]) if i >= 2 else float(low[i - 1])
                sar = min(sar, float(low[i - 1]), floor2)
                if low[i] < sar:
                    up_trend = False
                    sar = ep
                    ep = float(low[i])
                    af = 0.02
                elif high[i] > ep:
                    ep = float(high[i])
                    af = min(0.20, af + 0.02)
            else:
                cap2 = float(high[i - 2]) if i >= 2 else float(high[i - 1])
                sar = max(sar, float(high[i - 1]), cap2)
                if high[i] > sar:
                    up_trend = True
                    sar = ep
                    ep = float(low[i])
                    af = 0.02
                elif low[i] < ep:
                    ep = float(low[i])
                    af = min(0.20, af + 0.02)
        if up_trend and float(close[-1]) > sar:
            out.append("Parabolic SAR Bullish")

    return out


# ================================================================ 成交量
def volume_patterns(df: pd.DataFrame) -> list[str]:
    out: list[str] = []
    close = _v(df["Close"])
    high, low = _v(df["High"]), _v(df["Low"])
    vol = _v(df["Volume"])
    n = len(close)

    # 放量突破
    if n >= 25:
        avg_v = float(np.mean(vol[-20:-1]))
        if avg_v > 0:
            if float(close[-1]) > float(np.max(high[-15:-1])) and float(vol[-1]) > avg_v * 1.2:
                out.append("Volume Breakout")

    # OBV 上升
    if n >= 15:
        obv = np.zeros(n)
        obv[0] = vol[0]
        for i in range(1, n):
            if close[i] > close[i - 1]:
                obv[i] = obv[i - 1] + vol[i]
            elif close[i] < close[i - 1]:
                obv[i] = obv[i - 1] - vol[i]
            else:
                obv[i] = obv[i - 1]
        if _slope(obv[-10:]) > 0:
            out.append("OBV Rising")

    # A/D 線上升
    if n >= 15:
        rng = high - low + 1e-9
        mfm = ((close - low) - (high - close)) / rng
        ad = np.cumsum(mfm * vol)
        if _slope(ad[-10:]) > 0:
            out.append("A/D Bullish")

    # VPT 上升
    if n >= 15:
        vpt = np.zeros(n)
        for i in range(1, n):
            if close[i - 1] != 0:
                vpt[i] = vpt[i - 1] + vol[i] * (close[i] - close[i - 1]) / close[i - 1]
            else:
                vpt[i] = vpt[i - 1]
        if _slope(vpt[-10:]) > 0:
            out.append("VPT Bullish")

    return out


# ================================================================ 波動率
def volatility_patterns(df: pd.DataFrame) -> list[str]:
    out: list[str] = []
    close = _v(df["Close"])
    high, low = _v(df["High"]), _v(df["Low"])
    n = len(close)

    # 布林帶收窄後突破：帶寬處於近 30 日低位（收窄）兼收市升穿上軌
    if n >= 50:
        s = pd.Series(close)
        mid = s.rolling(20).mean().to_numpy()
        sd = s.rolling(20).std().to_numpy()
        upper = mid + 2 * sd
        lower = mid - 2 * sd
        width = (upper - lower) / (mid + 1e-9)
        w_recent = width[-30:]
        w_recent = w_recent[np.isfinite(w_recent)]
        if (np.isfinite(upper[-1]) and float(close[-1]) > float(upper[-1])
                and len(w_recent) >= 20
                and width[-1] <= float(np.percentile(w_recent, 25))):
            out.append("Bollinger Squeeze Breakout")

    # 肯特納通道突破
    if n >= 25:
        ema20 = _ema(close, 20)
        tr = np.maximum(high[1:] - low[1:],
                        np.maximum(np.abs(high[1:] - close[:-1]),
                                   np.abs(low[1:] - close[:-1])))
        atr = float(np.mean(tr[-10:]))
        if float(close[-1]) > float(ema20[-1]) + 2 * atr:
            out.append("Keltner Breakout")

    # ATR 擴張 + 價格上升
    if n >= 24:
        tr = np.maximum(high[1:] - low[1:],
                        np.maximum(np.abs(high[1:] - close[:-1]),
                                   np.abs(low[1:] - close[:-1])))
        cur_atr = float(np.mean(tr[-14:]))
        prev_atr = float(np.mean(tr[-19:-5]))
        if cur_atr > prev_atr and float(close[-1]) > float(close[-5]):
            out.append("ATR Expansion")

    return out


# ================================================================ K線形態
def candle_patterns(df: pd.DataFrame) -> list[str]:
    out: list[str] = []
    if len(df) < 4:
        return out
    o, c = _v(df["Open"]), _v(df["Close"])
    h, l = _v(df["High"]), _v(df["Low"])

    # 看漲吞噬
    if c[-2] < o[-2] and c[-1] > o[-1] and o[-1] <= c[-2] and c[-1] >= o[-2]:
        out.append("Bullish Engulfing")

    # 晨星
    first_bear = c[-3] < o[-3]
    first_body = abs(c[-3] - o[-3])
    small = abs(c[-2] - o[-2]) < first_body * 0.5
    if first_bear and small and c[-1] > o[-1]:
        out.append("Morning Star")

    # 錘子線
    body = abs(c[-1] - o[-1])
    rng = h[-1] - l[-1]
    if rng > 0:
        lower_sh = min(o[-1], c[-1]) - l[-1]
        upper_sh = h[-1] - max(o[-1], c[-1])
        if body < rng * 0.35 and lower_sh > body * 1.5 and upper_sh < body:
            out.append("Hammer")

    # 三白兵
    if (c[-3] > o[-3]) and (c[-2] > o[-2]) and (c[-1] > o[-1]) \
            and c[-1] > c[-2] > c[-3]:
        out.append("Three White Soldiers")

    # 看漲孕線
    if c[-2] < o[-2] and c[-1] > o[-1] and o[-1] >= c[-2] and c[-1] <= o[-2]:
        out.append("Bullish Harami")

    # 穿刺線
    if c[-2] < o[-2] and c[-1] > o[-1]:
        mid = (o[-2] + c[-2]) / 2
        if o[-1] < c[-2] or c[-1] > mid:
            out.append("Piercing Line")

    return out


# ================================================================ 突破形態
def breakout_patterns(df: pd.DataFrame) -> list[str]:
    out: list[str] = []
    close = _v(df["Close"])
    high, low = _v(df["High"]), _v(df["Low"])
    n = len(close)

    # 52 週新高突破：收市價要高過之前一年最高位（唔計最近 5 日）。
    # 以前用「距高位 5% 內」都算，會將一大批貼近高位（但未破）嘅股票標成突破。
    if n >= 200:
        lb = min(252, n)
        prev_high = float(np.max(high[-lb:-5]))
        if float(close[-1]) > prev_high:
            out.append("52-Week High Breakout")

    # 整理區突破
    if n >= 20:
        period = 15
        consol_high = float(np.max(high[-period:-3]))
        if float(close[-1]) > consol_high:
            out.append("Consolidation Breakout")

    # 回測支撐（上升趨勢中接近 20MA）
    if n >= 30:
        if float(close[-1]) > float(close[-30]):
            ma20 = float(np.mean(close[-20:]))
            if ma20 * 0.97 <= float(close[-1]) <= ma20 * 1.03:
                out.append("Pullback to Support")

    return out


# ================================================================ 簡單趨勢（保底）
def simple_trend_patterns(df: pd.DataFrame) -> list[str]:
    out: list[str] = []
    close = _v(df["Close"])
    n = len(close)

    if n >= 20 and float(close[-1]) > float(close[-20]) * 1.02:
        out.append("Uptrend")
    if n >= 10 and _slope_norm(close[-10:]) > 0.1:
        out.append("Price Rising")
    if n >= 20 and float(close[-1]) > float(np.mean(close[-20:])):
        out.append("Above 20 MA")
    if n >= 50 and float(close[-1]) > float(np.mean(close[-50:])):
        out.append("Above 50 MA")
    if n >= 14 and float(np.mean(close[-5:])) > float(np.mean(close[-14:-5])):
        out.append("Positive Momentum")

    return out


# ================================================================ 分類
GROUPS = {
    "chart": chart_patterns,
    "ma": ma_patterns,
    "momentum": momentum_patterns,
    "trend": trend_patterns,
    "volume": volume_patterns,
    "volatility": volatility_patterns,
    "candle": candle_patterns,
    "breakout": breakout_patterns,
    "trend_simple": simple_trend_patterns,
}

# 形態 → 分類（前端用嚟上色）
PATTERN_GROUP: dict[str, str] = {
    "Triangle Ascending": "chart", "Horizontal S/R Breakout": "chart",
    "Wedge Up": "chart", "Channel Up": "chart", "Cup and Handle": "chart",
    "Double Bottom": "chart", "Inverse Head and Shoulders": "chart",
    "Bull Flag": "chart", "Bull Pennant": "chart",
    "Rounding Bottom": "chart", "Triple Bottom": "chart",

    "Golden Cross": "ma", "Price Above MAs": "ma",
    "MA Bullish Alignment": "ma", "EMA Crossover": "ma",

    "MACD Bullish": "momentum", "MACD Crossover": "momentum",
    "MACD Histogram Rising": "momentum", "RSI Bullish": "momentum",
    "RSI Breakout": "momentum", "Stochastic Bullish": "momentum",

    "ADX Strong Uptrend": "trend", "Higher Highs Higher Lows": "trend",
    "Parabolic SAR Bullish": "trend",

    "Volume Breakout": "volume", "OBV Rising": "volume",
    "A/D Bullish": "volume", "VPT Bullish": "volume",

    "Bollinger Squeeze Breakout": "volatility", "Keltner Breakout": "volatility",
    "ATR Expansion": "volatility",

    "Bullish Engulfing": "candle", "Morning Star": "candle",
    "Hammer": "candle", "Three White Soldiers": "candle",
    "Bullish Harami": "candle", "Piercing Line": "candle",

    "52-Week High Breakout": "breakout", "Consolidation Breakout": "breakout",
    "Pullback to Support": "breakout",

    "Uptrend": "trend_simple", "Price Rising": "trend_simple",
    "Above 20 MA": "trend_simple", "Above 50 MA": "trend_simple",
    "Positive Momentum": "trend_simple",
}


def detect_all(df: pd.DataFrame) -> list[str]:
    """跑齊全部形態偵測，回傳偵測到嘅形態名（英文 key）。"""
    found: list[str] = []
    for fn in GROUPS.values():
        try:
            found.extend(fn(df))
        except Exception:
            continue
    # 去重但保留順序
    seen: set[str] = set()
    return [p for p in found if not (p in seen or seen.add(p))]


# ================================================================ 形態共振分數
# 8 個「互相獨立」嘅技術維度。同一維度內多個形態只計一次，
# 避免「上升趨勢 + 價格上升 + 正向動能」呢類重複概念虛增分數。
RESONANCE_GROUPS = ["chart", "ma", "momentum", "trend",
                    "volume", "volatility", "candle", "breakout"]

# 基本趨勢（trend_simple）同趨勢強度重疊，合併計
_GROUP_MERGE = {"trend_simple": "trend", "other": None}


def resonance(patterns: list[str]) -> dict:
    """計形態共振：8 個獨立維度有幾多個同時發出信號。

    回傳：
      score    0-100，= 命中維度 / 8 × 100
      hit      命中嘅維度（英文 key）
      missing  未命中嘅維度
      level    strong(≥6) / medium(≥4) / weak(<4)
      dup      重複概念嘅形態數量（有幾多個係同一維度）
    """
    hits: set[str] = set()
    for p in patterns:
        g = PATTERN_GROUP.get(p, "other")
        g = _GROUP_MERGE.get(g, g)
        if g and g in RESONANCE_GROUPS:
            hits.add(g)

    n = len(hits)
    total = len(RESONANCE_GROUPS)
    score = round(n / total * 100)

    if n >= 6:
        level = "strong"
    elif n >= 4:
        level = "medium"
    elif n >= 2:
        level = "weak"
    else:
        level = "none"

    return {
        "score": score,
        "hit": [g for g in RESONANCE_GROUPS if g in hits],
        "missing": [g for g in RESONANCE_GROUPS if g not in hits],
        "count": n,
        "total": total,
        "level": level,
        "dup": max(0, len(patterns) - n),
    }


# ================================================================ 加權共振
# 權重由回測結果自動計算（見 app/backtest.py derive_weights）。
# 預設值係基於 2026-11-17 首次全量回測嘅中位數排名。
DEFAULT_WEIGHTS: dict[str, float] = {
    "chart":      1.50,   # 倒頭肩底 +2.1%、雙底 +1.67% — 最可靠
    "breakout":   1.40,   # 回測支撐 +1.02%、52週新高 +1.14%
    "volume":     1.10,   # 放量突破 +1.3%
    "trend":      1.00,   # 中性基準
    "ma":         0.85,   # 均線多頭 +0.97%（但黃金交叉係 D 級）
    "volatility": 0.80,   # 肯特納 +1.71% 但布林帶弱，混合
    "candle":     0.70,   # 錘子線 +0.77% 但看漲吞噬 -0.88%
    "momentum":   0.60,   # MACD 交叉 -0.55%、RSI 突破 -0.69% — 最弱
}

_weights: dict[str, float] = dict(DEFAULT_WEIGHTS)


def get_weights() -> dict[str, float]:
    return dict(_weights)


def set_weights(w: dict[str, float]) -> dict[str, float]:
    """由回測動態更新權重（會 clamp 到 0.4-1.8 避免極端值）。"""
    global _weights
    clean = {}
    for g in RESONANCE_GROUPS:
        v = float(w.get(g, DEFAULT_WEIGHTS.get(g, 1.0)))
        clean[g] = round(max(0.4, min(1.8, v)), 2)
    _weights = clean
    return dict(_weights)


def weighted_resonance(patterns: list[str]) -> dict:
    """加權版本：每個維度按回測有效性乘上權重。

    分數 = 命中維度權重總和 / 全部維度權重總和 × 100

    比未加權版本更準：命中「圖表形態」（×1.5）比命中「動能」（×0.6）值錢。
    """
    hits: set[str] = set()
    for p in patterns:
        g = PATTERN_GROUP.get(p, "other")
        g = _GROUP_MERGE.get(g, g)
        if g and g in RESONANCE_GROUPS:
            hits.add(g)

    total_w = sum(_weights.get(g, 1.0) for g in RESONANCE_GROUPS) or 1.0
    hit_w = sum(_weights.get(g, 1.0) for g in hits)
    score = round(hit_w / total_w * 100)

    if score >= 75:
        level = "strong"
    elif score >= 50:
        level = "medium"
    elif score >= 25:
        level = "weak"
    else:
        level = "none"

    return {
        "score": score,
        "weighted_score": score,
        "hit": [g for g in RESONANCE_GROUPS if g in hits],
        "missing": [g for g in RESONANCE_GROUPS if g not in hits],
        "hit_weight": round(hit_w, 2),
        "total_weight": round(total_w, 2),
        "count": len(hits),
        "total": len(RESONANCE_GROUPS),
        "level": level,
        "dup": max(0, len(patterns) - len(hits)),
        "weights": dict(_weights),
        "weighted": True,
    }


def scan_dataframe(df: pd.DataFrame) -> dict:
    """回傳完整結果：形態清單 + 分類統計 + 共振分數。"""
    patterns = detect_all(df)
    by_group: dict[str, list[str]] = {}
    for p in patterns:
        g = PATTERN_GROUP.get(p, "other")
        by_group.setdefault(g, []).append(p)
    res = resonance(patterns)              # 未加權（維度數量）
    wres = weighted_resonance(patterns)    # 加權（按回測有效性）
    return {
        "patterns": patterns,
        "count": len(patterns),
        "groups": by_group,
        "strong": len(patterns) >= 10,
        "resonance": res,
        "resonance_score": res["score"],
        "weighted_resonance": wres,
        "weighted_score": wres["score"],
    }
