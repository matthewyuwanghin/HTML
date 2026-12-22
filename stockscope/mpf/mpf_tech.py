#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MPF 基金技術指標 —— 同美股 card 一樣嘅 MACD / 頂底 / 評分 / 止蝕 / NAV 分布。

MPF 基金每個工作日只有一個 NAV（單一價格），所以：
  · close = NAV，high = low = NAV（擺動指標會退化成「NAV 喺 N 日區間嘅位置」）
  · MACD(12,26,9)、SMA 20/50/200、通達信「頂底」公式同 export_daily.py 完全一致

輸出（每隻基金一個 dict，塞落 fund["tech"]）：
  t/c/s20/s50/s200          最後 80 日（圖表用，同美股 Finviz 圖同一個 466×219 座標系）
  m/sg/mh                   MACD / Signal / Histogram（最後 80 日）
  tb/tb_yjd/tb_tr/tb_top    頂底 4 條線（最後 80 日）
  score/grade               綜合評分 0–100、A–F
  rsi/vol/atr_wk/atr_wk_pct  RSI14、年化波幅、14 週 ATR（金額 / %）
  dma50/ds/from_hi          距 MA50 %、幾多日前創 250 日新高、距 250 日高位 %
  stop/t1/t2/rr             止蝕 / 目標 1 / 目標 2 / 風險回報
  r1/r3/r6/r12              1/3/6/12 個月回報（%）
  prof                      NAV 分布（最近 250 日，時長加權）
  sigs                      訊號清單 [[中文名, 分類], …]
  flags                     警告 [[級別, 文字], …]
"""
from __future__ import annotations

import math

CHART_N = 80      # 圖表顯示最後 80 個 NAV（同美股 Finviz 圖一致）
PROF_N = 250      # NAV 分布用最近 250 個 NAV
HI_N = 250        # 高位 / 回撤用 250 日
# 年化波幅（1 位小數）≤ 呢個 % = 現金類：保守基金 0.1–0.2%、貨幣市場 / 港元儲蓄
# 0.8–1.0%（債券基金由 1.1% 起）。NAV 幾乎只升唔跌，RSI 長期偏高、止蝕位得 −0.2%
# → 技術評分 / 超買超賣 / 止蝕目標 / 訊號全部唔適用。
CASH_LIKE_VOL = 1.0

# 評分等級（同美股一致）
GRADE_CUT = ((78, "A"), (68, "B"), (55, "C"), (42, "D"))


# ── 基礎數列工具（唔用 pandas，純 Python）────────────────────────────
def _ema(xs, span: int):
    """EMA（同 pandas ewm(span=, adjust=False) 一致；None 位保留 None 並延續上一個值）。"""
    a = 2.0 / (span + 1.0)
    v = None
    out = []
    for x in xs:
        if x is None:
            out.append(None)
            continue
        v = x if v is None else a * x + (1.0 - a) * v
        out.append(v)
    return out


def _sma(xs, n: int):
    out = [None] * len(xs)
    s = 0.0
    for i, x in enumerate(xs):
        s += x
        if i >= n:
            s -= xs[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


def _sma_rec(xs, n: int, m: int = 1):
    """通達信 SMA(X,N,M)：Y = (M*X + (N-M)*Y_prev) / N  → alpha = M/N。"""
    a = m / float(n)
    v = None
    out = []
    for x in xs:
        if x is None:
            out.append(None)
            continue
        v = x if v is None else a * x + (1.0 - a) * v
        out.append(v)
    return out


def _swing(c, n: int):
    """通達信式擺動：(C − LLV(C,n)) / (HHV(C,n) − LLV(C,n)) × 100（MPF 冇高低價 → 用 NAV）。"""
    out = [None] * len(c)
    for i in range(n - 1, len(c)):
        seg = c[i - n + 1: i + 1]
        lo, hi = min(seg), max(seg)
        d = hi - lo
        out[i] = (c[i] - lo) / d * 100.0 if d > 0 else 50.0
    return out


def _rsi_last(c, n: int = 14):
    """Wilder RSI（同 app/analysis.py 一樣：ewm(alpha=1/n)）。"""
    if len(c) < 3:
        return None
    a = 1.0 / n
    up = dn = None
    for i in range(1, len(c)):
        ch = c[i] - c[i - 1]
        uu, dd = (ch, 0.0) if ch > 0 else (0.0, -ch)
        up = uu if up is None else a * uu + (1.0 - a) * up
        dn = dd if dn is None else a * dd + (1.0 - a) * dn
    if up is None or dn is None:
        return None
    if dn == 0:
        return 100.0
    if up == 0:
        return 0.0
    return 100.0 - 100.0 / (1.0 + up / dn)


def _ret(c, k: int):
    """k 個交易日前至今回報 %。"""
    if len(c) <= k + 1:
        return None
    base = c[-1 - k]
    return (c[-1] / base - 1.0) * 100.0 if base else None


def _r(v, nd=4):
    """安全四捨五入（None / NaN / inf → None）。"""
    if v is None:
        return None
    try:
        f = float(v)
    except Exception:  # noqa: BLE001
        return None
    if not math.isfinite(f):
        return None
    return round(f, nd)


def _rtail(a, i0, nd=4):
    return [_r(v, nd) for v in a[i0:]]


# ── NAV 分布（時長加權，代替美股嘅成交量分布）────────────────────────
def _profile(c, price, n_bins=20, look=PROF_N):
    seg = c[-look:]
    if len(seg) < 20:
        return None
    lo, hi = min(seg), max(seg)
    if hi <= lo:
        return None
    step = (hi - lo) / n_bins
    bins = [0] * n_bins
    for v in seg:
        b = int((v - lo) / step)
        if b >= n_bins:
            b = n_bins - 1
        if b < 0:
            b = 0
        bins[b] += 1
    tot = float(sum(bins))
    if tot <= 0:
        return None
    vp = [[_r(lo + i * step, 4), _r(lo + (i + 1) * step, 4), _r(bins[i] / tot * 100.0, 2)]
          for i in range(n_bins)]
    ac = sum(seg) / len(seg)
    ac_dist = (price / ac - 1.0) * 100.0 if ac else None
    trapped = sum(b[2] for b in vp if (b[0] + b[1]) / 2.0 > price)
    profit = 100.0 - trapped
    poc_bin = max(vp, key=lambda b: b[2])
    poc = (poc_bin[0] + poc_bin[1]) / 2.0
    conc = sum((b[2] / 100.0) ** 2 for b in vp)

    if trapped >= 65:
        label = f"{trapped:.0f}% 時間 NAV 高過現價 — 高位蟹貨多，反彈有解套壓力"
    elif trapped <= 25:
        label = f"只有 {trapped:.0f}% 時間高過現價 — 上方阻力細"
    else:
        label = f"{trapped:.0f}% 時間高過現價 / {profit:.0f}% 低過"
    if ac_dist is not None:
        if abs(ac_dist) < 0.5:
            label += " · 現價喺平均 NAV 附近（平衡區）"
        elif ac_dist >= 2:
            label += f" · 高過平均 NAV {ac_dist:.1f}%（有回吐壓力）"
        elif ac_dist <= -2:
            label += f" · 低過平均 NAV {abs(ac_dist):.1f}%（多人蝕錢）"

    return {
        "vp": vp,
        "poc": _r(poc, 4),
        "ac": _r(ac, 4),
        "ac_dist": _r(ac_dist, 2),
        "trapped": _r(trapped, 1),
        "profit": _r(profit, 1),
        "conc": _r(conc, 3),
        "label": label,
    }


# ── 評分（0–100）──────────────────────────────────────────────────
def _score_full(nav, s20, s50, s200, m, sg, mh, mh_prev, rsi, vol,
                r1, r3, r6, r12, ytd, cy3, from_hi):
    tr = 0
    if nav > s50:
        tr += 10
    if s200 is not None:
        tr += 8 if s50 > s200 else (3 if (r6 or 0) > 0 else 0)
    elif (r6 or 0) > 0:
        tr += 8
    if s20 > s50:
        tr += 7
    if s200 is not None:
        tr += 5 if s20 > s200 else 0
    elif (r3 or 0) > 0:
        tr += 5
    if (r12 or 0) > 0:
        tr += 5

    mo = 0
    if m > sg:
        mo += 8
    if mh > 0:
        mo += 6
    if mh_prev is not None and mh > mh_prev:
        mo += 3
    if rsi is not None:
        if 45 <= rsi <= 65:
            mo += 3
        elif (35 <= rsi < 45) or (65 < rsi <= 72):
            mo += 2

    if vol is None:
        vp = 0
    elif vol <= 3:
        vp = 15
    elif vol <= 6:
        vp = 12
    elif vol <= 10:
        vp = 9
    elif vol <= 15:
        vp = 5
    elif vol <= 22:
        vp = 2
    else:
        vp = 0

    rp = 0
    if (r12 or 0) > 0:
        rp += 5
    if (cy3 or 0) > 0:
        rp += 5
    if (r6 or 0) > 0:
        rp += 3
    if (ytd or 0) > 0:
        rp += 2

    if from_hi is None:
        nr = 0
    elif from_hi >= -2:
        nr = 15
    elif from_hi >= -5:
        nr = 11
    elif from_hi >= -10:
        nr = 7
    elif from_hi >= -18:
        nr = 3
    else:
        nr = 0

    return min(100, int(round(tr + mo + vp + rp + nr)))


def _grade(score: int) -> str:
    for cut, g in GRADE_CUT:
        if score >= cut:
            return g
    return "F"


# ── 主程式 ────────────────────────────────────────────────────────
def compute(fund: dict) -> dict | None:
    hist = fund.get("history") or []
    dates, c = [], []
    for p in hist:
        if not p or len(p) < 2:
            continue
        v = p[1]
        if v is None or v <= 0:
            continue
        dates.append(str(p[0]))
        c.append(float(v))
    n = len(c)
    if n < 70:
        return None

    s20 = _sma(c, 20)
    s50 = _sma(c, 50)
    s200 = _sma(c, 200)

    e12 = _ema(c, 12)
    e26 = _ema(c, 26)
    m = [a - b for a, b in zip(e12, e26)]
    sg = _ema(m, 9)
    mh = [a - b for a, b in zip(m, sg)]

    yjd = _ema(_swing(c, 8), 3)
    s5 = _sma_rec(_swing(c, 27), 5)
    s3 = _sma_rec(s5, 3)
    tr = [None if (s5[i] is None or s3[i] is None) else 3.0 * s5[i] - 2.0 * s3[i]
          for i in range(n)]
    top = _ema(_swing(c, 60), 5)
    tb = [None if (yjd[i] is None or tr[i] is None or top[i] is None)
          else (yjd[i] + tr[i] + top[i]) / 3.0 for i in range(n)]

    rsi = _rsi_last(c, 14)
    nav = c[-1]

    # 年化波幅（最近 120 個交易日回報的標準差）
    chgs = [c[i] / c[i - 1] - 1.0 for i in range(max(1, n - 120), n) if c[i - 1]]
    if len(chgs) >= 10:
        mu = sum(chgs) / len(chgs)
        var = sum((x - mu) ** 2 for x in chgs) / max(1, len(chgs) - 1)
        vol = math.sqrt(var) * math.sqrt(252.0) * 100.0
    else:
        vol = None

    # 14 週 ATR（每 5 個 NAV 取樣）—— 基金波動慢，用週線計止蝕合理啲
    wk = [c[k] for k in range(n - 1, -1, -5)][::-1]
    if len(wk) >= 3:
        k0 = max(1, len(wk) - 14)
        diffs = [abs(wk[j] - wk[j - 1]) for j in range(k0, len(wk))]
        atr_wk = sum(diffs) / len(diffs) if diffs else None
    else:
        atr_wk = None
    atr_wk_pct = (atr_wk / nav * 100.0) if (atr_wk and nav) else None

    s20v, s50v, s200v = s20[-1], s50[-1], s200[-1]
    dma50 = ((nav / s50v - 1.0) * 100.0) if s50v else None

    seg = c[-HI_N:]
    hi, lo_hi = max(seg), min(seg)
    ds = len(seg) - 1 - seg[::-1].index(hi)
    from_hi = (nav / hi - 1.0) * 100.0 if hi else None

    cv = fund.get("cum_return") or {}
    r1, r3, r6, r12 = _ret(c, 21), _ret(c, 63), _ret(c, 126), _ret(c, 252)
    if r12 is None and cv.get("1Y") is not None:
        r12 = float(cv["1Y"])          # 永明歷史只有 245 點 → 用官方 1 年回報代替
    ytd = cv.get("YTD")
    cy3 = cv.get("3Y")

    cash_like = vol is not None and round(vol, 1) <= CASH_LIKE_VOL

    # 止蝕 / 目標（2× 止蝕、2.5× / 4× 目標；風險單位 = 週ATR，最多 5%）
    if atr_wk and not cash_like:
        unit = min(atr_wk, nav * 0.05)
        stop = nav - 2.0 * unit
        t1 = nav + 2.5 * unit
        t2 = nav + 4.0 * unit
        rr = (t1 - nav) / (nav - stop) if nav > stop else None
    else:
        stop = t1 = t2 = rr = None

    if cash_like:
        sc = grade = None
    else:
        sc = _score_full(nav, s20v, s50v, s200v, m[-1], sg[-1], mh[-1], mh[-2], rsi, vol,
                         r1, r3, r6, r12, ytd, cy3, from_hi)
        grade = _grade(sc)

    prof = _profile(c, nav)

    # ── 訊號清單 ────────────────────────────────────────────────
    sigs = []
    if s50v:
        sigs.append(["站上 MA50" if nav > s50v else "跌穿 MA50", "ma"])
    if s200v:
        sigs.append(["站上 MA200" if nav > s200v else "跌穿 MA200", "ma"])
    if s20v and s50v and s200v:
        if s20v > s50v > s200v:
            sigs.append(["均線多頭排列", "ma"])
        elif s20v < s50v < s200v:
            sigs.append(["均線空頭排列", "ma"])
        elif s20v > s50v:
            sigs.append(["MA20 上穿 MA50", "ma"])
    elif s20v and s50v and s20v > s50v:
        sigs.append(["MA20 上穿 MA50", "ma"])
    sigs.append(["MACD 偏多" if m[-1] > sg[-1] else "MACD 偏空", "momentum"])
    if mh[-1] > 0 and mh[-1] > mh[-2]:
        sigs.append(["MACD 柱走強", "momentum"])
    elif mh[-1] < 0 and mh[-1] < mh[-2]:
        sigs.append(["MACD 柱走弱", "momentum"])
    if rsi is not None and not cash_like:
        if rsi >= 72:
            sigs.append([f"RSI {rsi:.0f} 超買", "momentum"])
        elif rsi <= 30:
            sigs.append([f"RSI {rsi:.0f} 超賣", "momentum"])
    if ds <= 5:
        sigs.append(["創 250 日新高", "breakout"])
    elif from_hi is not None and from_hi >= -5:
        sigs.append(["近 250 日高位", "breakout"])
    if from_hi is not None and from_hi <= -20:
        sigs.append(["深度回撤", "volatility"])
    if vol is not None:
        if vol <= 6:
            sigs.append(["低波幅", "volatility"])
        elif vol >= 18:
            sigs.append(["高波幅", "volatility"])
    if r12 is not None:
        if r12 > 0:
            sigs.append(["1 年正回報", "trend"])
        else:
            sigs.append(["1 年負回報", "trend"])
    if (cy3 or 0) > 0:
        sigs.append(["3 年正回報", "trend"])

    # ── 警告旗（同美股 card 一樣有 .flags 一行）──────────────────
    flags = []
    # 貨幣市場 / 極低波幅基金嘅 NAV 幾乎只升唔跌 → RSI 長期 100，冇意義 → 唔出 RSI 警告
    if rsi is not None and (vol is None or vol >= 3.0):
        if rsi >= 85:
            flags.append(["extreme", f"RSI {rsi:.0f} 超買"])
        elif rsi >= 72:
            flags.append(["warn", f"RSI {rsi:.0f} 偏高"])
        elif rsi <= 25:
            flags.append(["extreme", f"RSI {rsi:.0f} 超賣"])
        elif rsi <= 30:
            flags.append(["warn", f"RSI {rsi:.0f} 偏低"])
    if from_hi is not None:
        if from_hi <= -20:
            flags.append(["extreme", f"距高位 {from_hi:.0f}%"])
        elif from_hi <= -12:
            flags.append(["warn", f"距高位 {from_hi:.0f}%"])
    if vol is not None:
        if vol >= 24:
            flags.append(["extreme", f"年波幅 {vol:.0f}%"])
        elif vol >= 16:
            flags.append(["warn", f"年波幅 {vol:.0f}%"])
    if r12 is not None and r12 <= -10:
        flags.append(["warn", f"1 年 {r12:.0f}%"])

    i0 = max(0, n - CHART_N)
    tech = {
        # 圖表序列（最後 80 日）
        "t": [dates[i][5:] for i in range(i0, n)],
        "c": [_r(v, 4) for v in c[i0:]],
        "s20": _rtail(s20, i0, 4),
        "s50": _rtail(s50, i0, 4),
        "s200": _rtail(s200, i0, 4),
        "m": _rtail(m, i0, 5),
        "sg": _rtail(sg, i0, 5),
        "mh": _rtail(mh, i0, 5),
        "tb": _rtail(tb, i0, 1),
        "tb_yjd": _rtail(yjd, i0, 1),
        "tb_tr": _rtail(tr, i0, 1),
        "tb_top": _rtail(top, i0, 1),
        # 純量指標
        "score": sc,
        "grade": grade,
        "cash_like": cash_like,
        "rsi": _r(rsi, 1),
        "vol": _r(vol, 1),
        "atr_wk": _r(atr_wk, 4),
        "atr_wk_pct": _r(atr_wk_pct, 2),
        "dma50": _r(dma50, 2),
        "ds": ds,
        "from_hi": _r(from_hi, 1),
        "hi250": _r(hi, 4),
        "stop": _r(stop, 4),
        "t1": _r(t1, 4),
        "t2": _r(t2, 4),
        "rr": _r(rr, 2),
        "r1": _r(r1, 2),
        "r3": _r(r3, 2),
        "r6": _r(r6, 2),
        "r12": _r(r12, 2),
        "prof": prof,
        "sigs": [] if cash_like else sigs,
        "flags": [] if cash_like else flags,
    }
    return tech


def attach_tech(funds: list) -> list:
    for f in funds:
        try:
            f["tech"] = compute(f)
        except Exception as e:  # noqa: BLE001
            print(f"    ⚠ {f.get('code')} 技術指標失敗：{e}")
            f["tech"] = None
    return funds
