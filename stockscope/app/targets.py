"""止蝕 / 目標價建議。

結合三個來源：
  1. ATR 波幅（避免止蝕太貼被震走）
  2. 技術支持／阻力（保力加通道）
  3. 回測歷史分布（P25 / 中位數 / P75 換算成價格）

輸出 4 個價位：
  stop_loss   止蝕（跌穿即走）
  target_1    第一目標（保守，回測中位數）
  target_2    第二目標（樂觀，回測 P75）
  risk_reward 風險回報比
"""
from __future__ import annotations

from . import backtest as bt
from . import expectancy as exp


def _round_price(p: float) -> float:
    if p >= 100:
        return round(p, 2)
    if p >= 10:
        return round(p, 2)
    return round(p, 3)


def compute(price: float, atr: float | None, technical: dict,
            patterns: list[str], resonance_count: int,
            report: dict | None = None) -> dict:
    """計算建議價位。

    atr 用 14 日平均真實波幅。如果冇，用 2% 股價代替。
    """
    if not price or price <= 0:
        return {}

    atr = float(atr) if atr else price * 0.02
    atr = max(atr, price * 0.005)     # 最少 0.5%

    # ---- 止蝕：2 ATR，但唔好超過 -12%
    stop_atr = price - 2.0 * atr
    stop_floor = price * 0.88         # 最多蝕 12%
    stop = max(stop_atr, stop_floor)

    # 支持位（保力加下軌）如果喺止蝕以上、現價以下，用作參考
    support = None
    try:
        boll = technical.get("bollinger") or {}
        lo = boll.get("lower")
        if lo and 0 < float(lo) < price:
            support = float(lo)
    except Exception:
        support = None

    # ---- 目標價
    e = exp.compute(patterns, resonance_count, report=report)

    # 目標1（保守）：回測中位數 同 2.5 ATR 兩者取較高（唔好太細）
    # 目標2（樂觀）：回測 P75 同 4 ATR 兩者取較高
    bt1 = price * (1 + e["exp20"] / 100) if e.get("exp20") is not None else None
    bt2 = price * (1 + e["range_high"] / 100) if e.get("range_high") is not None else None
    atr1, atr2 = price + 2.5 * atr, price + 4.0 * atr

    t1 = max(x for x in (bt1, atr1) if x is not None)
    t2 = max(x for x in (bt2, atr2) if x is not None)
    t2 = max(t2, t1 * 1.02)     # 目標2 一定要高過目標1

    risk = price - stop
    reward = t1 - price
    rr = round(reward / risk, 2) if risk > 0 else None

    # ---- 評語
    if rr is None:
        verdict = "unknown"
    elif rr >= 2.5:
        verdict = "excellent"
    elif rr >= 1.8:
        verdict = "good"
    elif rr >= 1.2:
        verdict = "fair"
    else:
        verdict = "poor"

    return {
        "price": _round_price(price),
        "atr": _round_price(atr),
        "atr_pct": round(atr / price * 100, 2),
        "stop_loss": _round_price(stop),
        "stop_pct": round((stop / price - 1) * 100, 2),
        "support": _round_price(support) if support else None,
        "target_1": _round_price(t1),
        "target_1_pct": round((t1 / price - 1) * 100, 2),
        "target_2": _round_price(t2),
        "target_2_pct": round((t2 / price - 1) * 100, 2),
        "risk": _round_price(risk),
        "reward": _round_price(reward),
        "risk_reward": rr,
        "verdict": verdict,
        "expectancy": e,
    }


VERDICT_ZH = {
    "excellent": "風險回報極佳",
    "good": "風險回報良好",
    "fair": "風險回報一般",
    "poor": "風險回報差",
    "unknown": "資料不足",
}
