"""追蹤清單 + 價格警示。

前端負責儲存（localStorage），後端負責評估條件：
  - 價格高於 / 低於某個價
  - RSI 高於 / 低於
  - 形態數量 ≥ N
  - 共振 ≥ N/8
  - 相對強弱評分 ≥ N
  - 量能倍數 ≥ N
  - 新出現形態（3 日內）
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .analysis import analyze_technical
from .data import bulk_history, get_raw
from .patterns import PATTERN_GROUP
from . import market as mkt

# 可用條件（前端動態生成表單）
CONDITIONS = [
    {"key": "price_above", "label": "股價高於", "unit": "USD", "type": "number", "step": 0.01},
    {"key": "price_below", "label": "股價低於", "unit": "USD", "type": "number", "step": 0.01},
    {"key": "rsi_above", "label": "RSI 高於", "unit": "", "type": "number", "step": 1, "min": 0, "max": 100},
    {"key": "rsi_below", "label": "RSI 低於", "unit": "", "type": "number", "step": 1, "min": 0, "max": 100},
    {"key": "patterns_min", "label": "形態至少", "unit": "個", "type": "number", "step": 1, "min": 0, "max": 45},
    {"key": "resonance_min", "label": "共振至少", "unit": "/8", "type": "number", "step": 1, "min": 0, "max": 8},
    {"key": "rs_min", "label": "相對強弱 ≥", "unit": "", "type": "number", "step": 1, "min": 0, "max": 99},
    {"key": "volume_min", "label": "量能倍數 ≥", "unit": "x", "type": "number", "step": 0.1, "min": 0},
    {"key": "new_patterns", "label": "有新形態出現（3 日內）", "type": "bool"},
]


def evaluate(tickers: list[str], rules: dict[str, dict]) -> dict:
    """評估每隻股票是否符合佢自己嘅警示條件。

    rules 格式：{"AAPL": {"price_above": 200, "resonance_min": 6}, ...}
    回傳：{"triggered": [...], "watching": [...], "errors": [...]}
    """
    if not tickers:
        return {"triggered": [], "watching": [], "errors": [], "checked": 0}

    hist = bulk_history(tickers + [mkt.BENCHMARK], period="1y")
    bench = hist.get(mkt.BENCHMARK)

    triggered, watching, errors = [], [], []

    for t in tickers:
        df = hist.get(t)
        if df is None or len(df) < 60:
            errors.append({"ticker": t, "error": "冇價格數據"})
            continue

        try:
            price = float(df["Close"].iloc[-1])
            prev = float(df["Close"].iloc[-2])
            chg = (price / prev - 1) * 100 if prev else None
            tech = analyze_technical(df, {})
            pinfo = mkt._patterns_for(t, df)
            pats = pinfo["patterns"]
            reso = pinfo["resonance"]
            rs = mkt.relative_strength(df, bench)
            va = mkt.volume_anomaly(df)
            ages = mkt.pattern_age(t, df, pats)
            fresh = mkt.pattern_freshness(ages)
        except Exception as e:  # noqa: BLE001
            errors.append({"ticker": t, "error": str(e)[:100]})
            continue

        r = rules.get(t) or {}
        hits, misses = [], []

        def chk(key, ok, desc):
            (hits if ok else misses).append({"key": key, "desc": desc})

        if r.get("price_above") is not None:
            v = float(r["price_above"])
            chk("price_above", price >= v, f"股價 {'>=' if price >= v else '<'} ${v:.2f}（現 ${price:.2f}）")
        if r.get("price_below") is not None:
            v = float(r["price_below"])
            chk("price_below", price <= v, f"股價 {'<=' if price <= v else '>'} ${v:.2f}（現 ${price:.2f}）")
        if r.get("rsi_above") is not None:
            v = float(r["rsi_above"])
            cur = tech.get("rsi")
            if cur is not None:
                chk("rsi_above", cur >= v, f"RSI {'>=' if cur >= v else '<'} {v:.0f}（現 {cur:.0f}）")
        if r.get("rsi_below") is not None:
            v = float(r["rsi_below"])
            cur = tech.get("rsi")
            if cur is not None:
                chk("rsi_below", cur <= v, f"RSI {'<=' if cur <= v else '>'} {v:.0f}（現 {cur:.0f}）")
        if r.get("patterns_min") is not None:
            v = int(r["patterns_min"])
            chk("patterns_min", len(pats) >= v, f"形態 {len(pats)} 個（要求 ≥ {v}）")
        if r.get("resonance_min") is not None:
            v = int(r["resonance_min"])
            chk("resonance_min", reso["count"] >= v, f"共振 {reso['count']}/8（要求 ≥ {v}）")
        if r.get("rs_min") is not None:
            v = int(r["rs_min"])
            cur = rs.get("rs_rating")
            if cur is not None:
                chk("rs_min", cur >= v, f"相對強弱 {cur}（要求 ≥ {v}）")
        if r.get("volume_min") is not None:
            v = float(r["volume_min"])
            cur = va.get("ratio")
            if cur is not None:
                chk("volume_min", cur >= v, f"量能 {cur}x（要求 ≥ {v}x）")
        if r.get("new_patterns"):
            n = fresh.get("new_count", 0)
            chk("new_patterns", n > 0, f"新形態 {n} 個（3 日內）")

        item = {
            "ticker": t,
            "price": round(price, 2),
            "change_pct": round(chg, 2) if chg is not None else None,
            "rsi": round(tech["rsi"], 1) if tech.get("rsi") is not None else None,
            "pattern_count": len(pats),
            "resonance": reso["count"],
            "rs_rating": rs.get("rs_rating"),
            "volume_ratio": va.get("ratio"),
            "new_patterns": fresh.get("new_patterns") if isinstance(fresh, dict) else [],
            "new_pattern_count": fresh.get("new_count", 0),
            "hits": hits,
            "misses": misses,
            "rules": r,
        }
        if hits and not misses:
            item["status"] = "triggered"
            triggered.append(item)
        elif hits:
            item["status"] = "partial"
            watching.append(item)
        else:
            item["status"] = "waiting"
            watching.append(item)

    return {
        "triggered": triggered,
        "watching": watching,
        "errors": errors,
        "checked": len(tickers),
    }
