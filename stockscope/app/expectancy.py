"""預期回報計算。

用回測結果回答：「呢隻股票而家嘅形態組合，歷史上 20 日之後平均點？」

做法：
  1. 由回測報告取每個形態嘅 20 日統計（n / median / win）
  2. 按形態出現次數加權平均（樣本越多越可信）
  3. 同時計算「共振級別」嘅歷史表現做第二重參考
"""
from __future__ import annotations

from . import backtest as bt


# 最少樣本要求（低於此值不參與計算）
MIN_N = 100


def _wavg(items: list[tuple[float, float]]) -> float | None:
    """樣本數加權平均。items = [(值, 權重)]"""
    tot_w = sum(w for _, w in items)
    if tot_w <= 0:
        return None
    return sum(v * w for v, w in items) / tot_w


def compute(patterns: list[str], resonance_count: int,
            report: dict | None = None) -> dict:
    """計算一隻股票嘅歷史預期回報。

    回傳：
      exp20        20 日預期中位數回報（%）
      exp5/exp10   5 / 10 日
      win_rate     預期勝率（%）
      range_low    最壞情況（後 10 百分位近似 = worst 的四分一）
      range_high   最好情況
      sample       總樣本數
      confidence   high / medium / low
      by_pattern   每個形態嘅貢獻
    """
    if report is None:
        report = bt.get_report()

    if not patterns:
        return {"exp5": None, "exp10": None, "exp20": None, "win_rate": None,
                "range_low": None, "range_high": None, "sample": 0,
                "confidence": "none", "by_pattern": [], "resonance_hist": None}

    pmap = {p["pattern"]: p for p in report.get("patterns", [])}

    med_items, win_items, lo_items, hi_items, n_items = [], [], [], [], []
    by_pattern = []

    for p in patterns:
        row = pmap.get(p)
        if not row:
            continue
        d20 = row.get("d20") or {}
        n = d20.get("n") or 0
        med = d20.get("median")
        win = d20.get("win")
        if n < MIN_N or med is None:
            continue
        med_items.append((med, n))
        if win is not None:
            win_items.append((win, n))
        if d20.get("p25") is not None:
            lo_items.append((d20["p25"], n))
        if d20.get("p75") is not None:
            hi_items.append((d20["p75"], n))
        n_items.append(n)
        by_pattern.append({
            "pattern": p,
            "median20": med,
            "win": win,
            "n": n,
            "grade": row.get("grade"),
        })

    if not med_items:
        return {"exp5": None, "exp10": None, "exp20": None, "win_rate": None,
                "range_low": None, "range_high": None, "sample": 0,
                "confidence": "low", "by_pattern": [], "resonance_hist": None}

    exp20 = _wavg(med_items)
    win_rate = _wavg(win_items)
    sample = sum(n_items)

    # 5 / 10 日：用同一批形態
    med5, med10 = [], []
    for p in patterns:
        row = pmap.get(p)
        if not row:
            continue
        for key, bucket in (("d5", med5), ("d10", med10)):
            dd = row.get(key) or {}
            if (dd.get("n") or 0) >= MIN_N and dd.get("median") is not None:
                bucket.append((dd["median"], dd["n"]))

    # 合理區間：用 25/75 百分位（即 50% 情況會落喺範圍內）
    range_low = round(_wavg(lo_items), 2) if lo_items else None
    range_high = round(_wavg(hi_items), 2) if hi_items else None

    # 共振級別歷史表現（第二重參考）
    reso_hist = None
    for r in report.get("resonance", []):
        if r.get("level") == resonance_count:
            d = r.get("d20") or {}
            if (d.get("n") or 0) >= 300:
                reso_hist = {"level": resonance_count, "median20": d.get("median"),
                             "win": d.get("win"), "n": d.get("n")}
            break

    # 信心程度：樣本數 + 形態數量
    if sample >= 8000 and len(by_pattern) >= 5:
        confidence = "high"
    elif sample >= 2000 and len(by_pattern) >= 3:
        confidence = "medium"
    else:
        confidence = "low"

    # 排序：貢獻最大先
    by_pattern.sort(key=lambda x: -(x["n"]))

    return {
        "exp5": round(_wavg(med5), 2) if med5 else None,
        "exp10": round(_wavg(med10), 2) if med10 else None,
        "exp20": round(exp20, 2),
        "win_rate": round(win_rate, 1) if win_rate is not None else None,
        "range_low": range_low,
        "range_high": range_high,
        "sample": sample,
        "confidence": confidence,
        "matched": len(by_pattern),
        "total_patterns": len(patterns),
        "by_pattern": by_pattern[:8],
        "resonance_hist": reso_hist,
    }


CONFIDENCE_ZH = {
    "high": "高",
    "medium": "中",
    "low": "低",
    "none": "—",
}
