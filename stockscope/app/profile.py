#!/usr/bin/env python3
"""籌碼分布（Volume Profile / Cost Basis Distribution）—— 睇邊個價位有人坐貨。

原理
────
我哋冇真實嘅逐筆成交紀錄（要 Level 2 / tick data），但可以用 120 日 OHLCV
做「成交量加權價格分布」估算：假設每日成交量平均分佈喺當日嘅 最高–最低 之間，
按價格分箱累加，就得出「邊個價位最多人買入」＝ 最多人嘅成本區。

⚠ 呢個係估算，唔係真實籌碼（真實要經紀商數據）。
   但對「邊啲價位有支持/阻力」「幾多人蝕錢」「平均成本喺邊」已經好有用。

輸出
────
  vp      : [[low, high, vol], ...]  價格分布（20 個箱）
  poc     : 最大成交量價位（Point of Control）
  vah/val : 價值區上下緣（70% 成交量）
  ac      : 平均成本（成交量加權均價）
  ac_dist : 現價距平均成本 %
  trapped : 套牢盤比例（成本高過現價嘅成交量 %）
  profit  : 獲利盤比例
  sup/res : 支持位 / 阻力位（最大成交量嘅下方 / 上方）
  conc    : 集中度（HHI 0-1，越高越集中）
  label   : 一句總結
"""
from __future__ import annotations

import statistics as st

from .trade import price_digits


def _bins(n: int = 20) -> int:
    return n


def volume_profile(ohlc: dict, n_bins: int = 20) -> list[list[float]] | None:
    """把 120 日 OHLCV 攤成價格 × 成交量嘅分布。

    每日成交量假設平均分布喺 [low, high]，用「箱中心距離」
    做線性權重分配（近似梯形分佈），比純「全部塞一個箱」準。
    """
    h, l, c, v = ohlc.get("h"), ohlc.get("l"), ohlc.get("c"), ohlc.get("v")
    if not (h and l and c and v):
        return None
    n = len(c)
    if n < 30:
        return None

    lo = min(l)
    hi = max(h)
    if hi <= lo:
        return None
    step = (hi - lo) / n_bins
    bins = [0.0] * n_bins

    for i in range(n):
        d_lo, d_hi, vol = float(l[i]), float(h[i]), float(v[i])
        if d_hi <= d_lo or vol <= 0:
            continue
        # 呢日橫跨邊幾個箱
        b0 = min(int((d_lo - lo) / step), n_bins - 1)
        b1 = min(int((d_hi - lo) / step), n_bins - 1)
        span = b1 - b0 + 1
        if span <= 0:
            continue
        # 平均分到橫跨嘅箱（簡化：等分）
        per = vol / span
        for b in range(b0, b1 + 1):
            bins[b] += per

    total = sum(bins)
    if total <= 0:
        return None

    nd = price_digits(float(c[-1]))
    return [
        [round(lo + i * step, nd), round(lo + (i + 1) * step, nd), round(bins[i] / total * 100, 2)]
        for i in range(n_bins)
    ]


# 圖表期內最高價係現價呢個倍數或以上（暴跌 / 合股調整）→ 20 個價位箱每個
# 都闊過現價一半，籌碼分布冇意義（SXTC 出過 POC $14,640、現價 $0.71）
DISTORTED_RATIO = 10


def compute_profile(row: dict) -> dict | None:
    """計一隻股票嘅籌碼分布指標。"""
    ohlc = row.get("ohlc") or {}
    c = ohlc.get("c")
    if not c or len(c) < 30:
        return None
    price = float(row["price"])
    if price > 0 and ohlc.get("h") and max(ohlc["h"]) >= DISTORTED_RATIO * price:
        return {"distorted": True}

    vp = volume_profile(ohlc, 20)
    if not vp:
        return None

    # ── 平均成本（成交量加權）────────────────────────
    tot_v = 0.0
    sum_pv = 0.0
    h, l, v = ohlc.get("h"), ohlc.get("l"), ohlc.get("v")
    for i in range(len(c)):
        mid = (float(h[i]) + float(l[i])) / 2.0
        vol = float(v[i])
        sum_pv += mid * vol
        tot_v += vol
    ac = sum_pv / tot_v if tot_v else price
    ac_dist = (price / ac - 1) * 100 if ac else None

    # ── 套牢 / 獲利盤 ─────────────────────────────────
    trapped = sum(b[2] for b in vp if (b[0] + b[1]) / 2 > price)
    profit = 100.0 - trapped

    # ── POC（最大成交量價位）─────────────────────────
    poc_bin = max(vp, key=lambda b: b[2])
    poc = (poc_bin[0] + poc_bin[1]) / 2

    # ── 價值區（70% 成交量，由 POC 向兩邊擴）────────
    idx = vp.index(poc_bin)
    acc = poc_bin[2]
    lo_i = hi_i = idx
    target = 70.0
    while acc < target and (lo_i > 0 or hi_i < len(vp) - 1):
        left = vp[lo_i - 1][2] if lo_i > 0 else -1
        right = vp[hi_i + 1][2] if hi_i < len(vp) - 1 else -1
        if right >= left:
            hi_i += 1
            acc += right
        else:
            lo_i -= 1
            acc += left
    val = vp[lo_i][0]
    vah = vp[hi_i][1]

    # ── 支持 / 阻力（現價下方 / 上方最大成交量）──────
    below = [b for b in vp if b[1] <= price]
    above = [b for b in vp if b[0] >= price]
    sup = max(below, key=lambda b: b[2]) if below else None
    res = max(above, key=lambda b: b[2]) if above else None

    # ── 集中度 HHI（0-1，越高越集中）─────────────────
    hhi = sum((b[2] / 100.0) ** 2 for b in vp)

    # ── 一句總結 ─────────────────────────────────────
    if trapped >= 65:
        label = f"{trapped:.0f}% 坐貨貴過現價 — 反彈有解套盤壓力"
    elif trapped <= 25:
        label = f"只有 {trapped:.0f}% 蝕錢 — 上方阻力細"
    else:
        label = f"{trapped:.0f}% 套牢 / {profit:.0f}% 獲利"

    if ac_dist is not None and abs(ac_dist) < 1.5:
        label += " · 現價喺平均成本附近（平衡區）"
    elif ac_dist is not None and ac_dist > 8:
        label += f" · 高過成本 {ac_dist:.0f}%（有回吐壓力）"
    elif ac_dist is not None and ac_dist < -8:
        label += f" · 低過成本 {abs(ac_dist):.0f}%（多人蝕錢）"

    nd = price_digits(price)
    return {
        "vp": vp,
        "poc": round(poc, nd),
        "vah": round(vah, nd),
        "val": round(val, nd),
        "ac": round(ac, nd),
        "ac_dist": round(ac_dist, 2) if ac_dist is not None else None,
        "trapped": round(trapped, 1),
        "profit": round(profit, 1),
        "sup": round((sup[0] + sup[1]) / 2, nd) if sup else None,
        "res": round((res[0] + res[1]) / 2, nd) if res else None,
        "conc": round(hhi, 3),
        "label": label,
    }
