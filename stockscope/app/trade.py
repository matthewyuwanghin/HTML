#!/usr/bin/env python3
"""交易決策五指標 —— 回答買股票真正要知嘅五條問題。

  ① 流動性 買唔買到？        20 日平均美元成交額
  ② 時機   係唔係好時機？     距 MA50 %（延伸度）+ RSI
  ③ 新鮮度 形態有冇過期？     幾多個交易日前創 60 日新高
  ④ 止蝕   蝕幾多要走？       價 − 2×U（U = min(ATR, 價×6%)，即最多 −12%）
  ⑤ 倉位   買幾多股？         本金 × 風險% ÷ 每股風險

另外計「市場環境」（breadth）：幾多 % 股票站上 MA50 / MA200。
"""
from __future__ import annotations

import statistics as st

# 風險單位上限：止蝕、目標都用同一個 U = min(ATR, 價×6%)。
# 以前只有止蝕封頂（−12%），目標照用原本 ATR → 波幅愈大「風險回報」愈靚
# （SXTC 出過 +5550% 目標、R:R 462），令 R:R ≥1.8 變成「日波幅 >8.7%」。
ATR_UNIT_CAP = 0.06

# 年化波幅低過呢個 % = 現金類（例如 SGOV 短期國庫券 ETF ≈0.2%）。
# 價格幾乎只升唔跌，RSI / 趨勢評分 / 止蝕目標全部冇意義。
CASH_LIKE_VOL = 1.0


def price_digits(price: float) -> int:
    """細價股用多啲小數位，避免 2 位小數令止蝕位失真。"""
    return 4 if price < 1 else 3 if price < 10 else 2

# ⚠️ 重要 bug 紀錄（2026-12）：
#    days_since_high 曾經寫成 len(seg)-1-seg[::-1].index(mx)
#    seg[::-1].index() 本身已經係「由尾數」= 幾多日前，
#    再 len-1- 就變反 → RCL 今日破頂會顯示「59 日前」。
#    正確：seg[::-1].index(max(seg))


def _atr(ohlc: dict, n: int = 14) -> float | None:
    h, l, c = ohlc.get("h"), ohlc.get("l"), ohlc.get("c")
    if not (h and l and c) or len(c) < n + 1:
        return None
    trs = []
    for i in range(len(c) - n, len(c)):
        trs.append(max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])))
    return st.mean(trs)


def _atr_pct(ohlc: dict, price: float, atr: float | None, n: int = 14) -> float | None:
    """日波幅 %（ATR ÷ 現價）。

    如果 14 日內股價跌超過一半（暴跌），用跌市前嘅波幅除跌完嘅現價會出到
    2000% 呢類數字 → 改用「每日波幅 ÷ 前一日收市價」嘅平均。
    """
    if not atr or price <= 0:
        return None
    h, l, c = ohlc["h"], ohlc["l"], ohlc["c"]
    if max(c[-n - 1:-1]) < 2 * price:
        return atr / price * 100
    return st.mean([max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])) / c[i - 1]
                    for i in range(len(c) - n, len(c)) if c[i - 1]]) * 100


def _dollar_vol(ohlc: dict, n: int = 20, in_usd: bool = False) -> float | None:
    """in_usd=True：成交量本身已經係美元（Yahoo 嘅加密貨幣），唔好再乘價。"""
    c, v = ohlc.get("c"), ohlc.get("v")
    if not (c and v) or len(c) < n:
        return None
    return st.mean([(1 if in_usd else c[i]) * v[i] for i in range(len(c) - n, len(c))])


def days_since_high(ohlc: dict, look: int = 60) -> int | None:
    """最高位係幾多個交易日前（0 = 今日創新高）。"""
    h = ohlc.get("h")
    if not h or len(h) < 10:
        return None
    seg = h[-min(look, len(h)):]
    return seg[::-1].index(max(seg))


def liquidity_tier(dv: float | None) -> tuple[str, str]:
    if dv is None:
        return "na", "—"
    if dv >= 50e6:
        return "great", "充足"
    if dv >= 10e6:
        return "ok", "可以"
    if dv >= 2e6:
        return "thin", "偏薄"
    if dv >= 0.5e6:
        return "poor", "差"
    return "dead", "買唔到"


def compute_row(row: dict) -> dict | None:
    """計一隻股票嘅五個指標。回傳要 merge 落 row 嘅 dict。"""
    ohlc = row.get("ohlc") or {}
    c = ohlc.get("c")
    if not c or len(c) < 30:
        return None
    price = float(row["price"])

    A = _atr(ohlc)
    atr_pct = _atr_pct(ohlc, price, A)
    kind = row.get("type")
    is_index = kind == "index"                      # 板塊指數：唔可以直接買賣
    vol = row.get("volatility")
    cash_like = vol is not None and vol < CASH_LIKE_VOL
    dv = None if is_index else _dollar_vol(ohlc, in_usd=kind == "crypto")
    s50 = ohlc.get("s50")
    d_ma50 = ((c[-1] / s50[-1] - 1) * 100) if s50 and s50[-1] else None
    ds = days_since_high(ohlc)
    rsi = row.get("rsi")

    # 止蝕 / 目標
    if A and not (is_index or cash_like):
        unit = min(A, price * ATR_UNIT_CAP)
        stop = price - 2.0 * unit
        t1 = price + 2.5 * unit
        t2 = price + 4.0 * unit
        rr = (t1 - price) / (price - stop) if price > stop else None
    else:
        stop = t1 = t2 = rr = None

    # 警告旗
    flags = []
    if d_ma50 is not None and not cash_like:
        if d_ma50 >= 30:
            flags.append(["extreme", f"距MA50 +{d_ma50:.0f}% 過熱"])
        elif d_ma50 >= 18:
            flags.append(["warn", f"距MA50 +{d_ma50:.0f}%"])
    if rsi is not None and not cash_like:
        if rsi >= 80:
            flags.append(["extreme", f"RSI {rsi:.0f} 超買"])
        elif rsi >= 72:
            flags.append(["warn", f"RSI {rsi:.0f}"])
    if atr_pct is not None:
        if atr_pct >= 10:
            flags.append(["extreme", f"日波幅 {atr_pct:.0f}%"])
        elif atr_pct >= 6:
            flags.append(["warn", f"日波幅 {atr_pct:.1f}%"])
    if dv is not None and dv < 2e6:
        flags.append(["extreme", "流動性差"])
    if ds is not None and ds >= 26:
        flags.append(["warn", f"{ds}日前創60日高 已老化"])

    # 倉位（本金 $100,000、風險 1%）
    pos = None
    if stop and price > stop:
        cap = 100000.0
        shares = int((cap * 0.01) / (price - stop))
        if shares > 0:
            pos = {"shares": shares, "cost": round(shares * price, 2),
                   "pct": round(shares * price / cap * 100, 2)}

    tier, lbl = liquidity_tier(dv)
    if is_index:
        tier, lbl = "na", "指數"
    nd = price_digits(price)

    def rp(x):
        return round(x, nd) if x else None

    out = {
        "dv": round(dv, 0) if dv else None,
        "liq": tier,
        "liq_lbl": lbl,
        "d_ma50": round(d_ma50, 2) if d_ma50 is not None else None,
        "ds": ds,
        "atr_pct": round(atr_pct, 2) if atr_pct is not None else None,
        "stop": rp(stop),
        "t1": rp(t1),
        "t2": rp(t2),
        "rr": round(rr, 2) if rr else None,
        "pos": pos,
        "flags": flags,
    }
    if cash_like:
        # 現金類：趨勢評分 / 等級唔適用（唔好排喺「80 分以上」或者「最高分」）
        out.update({"cash_like": True, "score": None, "grade": None, "label_zh": "現金類",
                    "patterns": [], "pattern_count": 0, "pattern_groups": [],
                    "resonance": None, "weighted_resonance": None,
                    "resonance_level": "none", "resonance_hit": []})
    return out


def market_regime(rows: list[dict]) -> dict:
    """市場環境：breadth（幾多 % 站上 MA50 / MA200）+ 中位回報。"""
    rows = [r for r in rows if r.get("type") not in ("crypto", "index")]   # 只計美股 / ETF
    n = len(rows) or 1
    above50 = above200 = has200 = up = 0
    for r in rows:
        ohlc = r.get("ohlc") or {}
        c, s50, s200 = ohlc.get("c"), ohlc.get("s50"), ohlc.get("s200")
        if c and s50 and s50[-1] and c[-1] > s50[-1]:
            above50 += 1
        if c and s200 and s200[-1]:                 # 上市未夠 200 日嘅唔計入分母
            has200 += 1
            if c[-1] > s200[-1]:
                above200 += 1
        if (r.get("change_pct") or 0) > 0:
            up += 1

    ret3 = []
    for r in rows:
        c = (r.get("ohlc") or {}).get("c")
        if c and len(c) > 64:
            ret3.append((c[-1] / c[-64] - 1) * 100)
    med3 = st.median(ret3) if ret3 else None

    pct50 = above50 / n * 100
    if pct50 >= 60:
        name, tone = "強勢（順風）", "good"
    elif pct50 >= 40:
        name, tone = "中性", "mid"
    else:
        name, tone = "弱勢（逆風）", "bad"

    return {
        "pct50": round(pct50, 1),
        "pct200": round(above200 / (has200 or 1) * 100, 1),
        "up": round(up / n * 100, 1),
        "med3": round(med3, 2) if med3 is not None else None,
        "n": n,
        "name": name,
        "tone": tone,
    }
