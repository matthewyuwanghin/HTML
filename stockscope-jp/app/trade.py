#!/usr/bin/env python3
"""交易決策五指標 —— 回答買股票真正要知嘅五條問題。

  ① 流動性 買唔買到？        20 日平均日圓成交額
  ② 時機   係唔係好時機？     距 MA50 %（延伸度）+ RSI
  ③ 新鮮度 形態有冇過期？     幾多個交易日前創 60 日新高
  ④ 止蝕   蝕幾多要走？       價 − 2×U（U = min(ATR, 價×6%)，即最多 −12%）
  ⑤ 倉位   買幾多股？         本金 × 風險% ÷ 每股風險

另外計「市場環境」（breadth）：幾多 % 股票站上 MA50 / MA200。
"""
from __future__ import annotations

import statistics as st

# 風險單位上限：止蝕、目標都用同一個 U = min(ATR, 價×6%)。
# 以前只有止蝕封頂（−12%），目標照用原本 ATR → 波幅愈大「風險回報」愈靚，
# R:R ≥1.5 實際上變成「揀最高波幅嗰批」。而家 R:R 恆定 1.25，唔再用嚟分邊。
ATR_UNIT_CAP = 0.06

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


def _dollar_vol(ohlc: dict, n: int = 20) -> float | None:
    c, v = ohlc.get("c"), ohlc.get("v")
    if not (c and v) or len(c) < n:
        return None
    return st.mean([c[i] * v[i] for i in range(len(c) - n, len(c))])


def days_since_high(ohlc: dict, look: int = 60) -> int | None:
    """最高位係幾多個交易日前（0 = 今日創新高）。"""
    h = ohlc.get("h")
    if not h or len(h) < 10:
        return None
    seg = h[-min(look, len(h)):]
    return seg[::-1].index(max(seg))


# 日圓成交額門檻（原本係美元數字，按 1 美元 ≈ 150 日圓換算）
LIQ_GREAT = 7.5e9   # 75 億円
LIQ_OK = 1.5e9      # 15 億円
LIQ_THIN = 3e8      #  3 億円
LIQ_POOR = 7.5e7    # 7500 萬円


def liquidity_tier(dv: float | None) -> tuple[str, str]:
    if dv is None:
        return "na", "—"
    if dv >= LIQ_GREAT:
        return "great", "充足"
    if dv >= LIQ_OK:
        return "ok", "可以"
    if dv >= LIQ_THIN:
        return "thin", "偏薄"
    if dv >= LIQ_POOR:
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
    atr_pct = A / price * 100 if A else None
    dv = _dollar_vol(ohlc)
    s50 = ohlc.get("s50")
    d_ma50 = ((c[-1] / s50[-1] - 1) * 100) if s50 and s50[-1] else None
    ds = days_since_high(ohlc)
    rsi = row.get("rsi")

    # 止蝕 / 目標（同一個風險單位 U）
    if A:
        unit = min(A, price * ATR_UNIT_CAP)
        stop = price - 2.0 * unit
        t1 = price + 2.5 * unit
        t2 = price + 4.0 * unit
        rr = (t1 - price) / (price - stop) if price > stop else None
    else:
        stop = t1 = t2 = rr = None

    # 警告旗
    flags = []
    if d_ma50 is not None:
        if d_ma50 >= 30:
            flags.append(["extreme", f"距MA50 +{d_ma50:.0f}% 過熱"])
        elif d_ma50 >= 18:
            flags.append(["warn", f"距MA50 +{d_ma50:.0f}%"])
    if rsi is not None:
        if rsi >= 80:
            flags.append(["extreme", f"RSI {rsi:.0f} 超買"])
        elif rsi >= 72:
            flags.append(["warn", f"RSI {rsi:.0f}"])
    if atr_pct is not None:
        if atr_pct >= 10:
            flags.append(["extreme", f"日波幅 {atr_pct:.0f}%"])
        elif atr_pct >= 6:
            flags.append(["warn", f"日波幅 {atr_pct:.1f}%"])
    if dv is not None and dv < LIQ_THIN:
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
    return {
        "dv": round(dv, 0) if dv else None,
        "liq": tier,
        "liq_lbl": lbl,
        "d_ma50": round(d_ma50, 2) if d_ma50 is not None else None,
        "ds": ds,
        "atr_pct": round(atr_pct, 2) if atr_pct is not None else None,
        "stop": round(stop, 2) if stop else None,
        "t1": round(t1, 2) if t1 else None,
        "t2": round(t2, 2) if t2 else None,
        "rr": round(rr, 2) if rr else None,
        "pos": pos,
        "flags": flags,
    }


def market_regime(rows: list[dict]) -> dict:
    """市場環境：breadth（幾多 % 站上 MA50 / MA200）+ 中位回報。"""
    n = len(rows) or 1
    above50 = above200 = up = 0
    for r in rows:
        ohlc = r.get("ohlc") or {}
        c, s50, s200 = ohlc.get("c"), ohlc.get("s50"), ohlc.get("s200")
        if c and s50 and s50[-1] and c[-1] > s50[-1]:
            above50 += 1
        if c and s200 and s200[-1] and c[-1] > s200[-1]:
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
        "pct200": round(above200 / n * 100, 1),
        "up": round(up / n * 100, 1),
        "med3": round(med3, 2) if med3 is not None else None,
        "n": n,
        "name": name,
        "tone": tone,
    }
