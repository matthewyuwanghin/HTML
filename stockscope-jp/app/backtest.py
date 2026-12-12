"""形態歷史回測引擎。

對每個形態，搵出歷史上一共觸發過幾多次，同埋觸發之後
5 / 10 / 20 個交易日嘅表現，計出勝率同平均回報。

用途：分辨邊個形態真係有預測力，邊個只係雜訊。

結果會快取到 .cache/backtest.json，唔使每次都重算。
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

import numpy as np
import pandas as pd

from .data import bulk_history
from .patterns import PATTERN_GROUP, RESONANCE_GROUPS, detect_all
from .universe import DEFAULT_UNIVERSE

CACHE_DIR = Path(os.environ.get("STOCK_CACHE", Path(__file__).parent.parent / ".cache"))
BT_FILE = CACHE_DIR / "backtest.json"

FORWARDS = (5, 10, 20)      # 之後幾多個交易日
STEP = 5                    # 每隔幾多日採樣一次（減少計算量）
START = 120                 # 至少要有幾多日歷史才開始採樣
TTL = 6 * 3600              # 快取 6 小時

_lock = threading.Lock()
_job: dict = {"running": False, "done": 0, "total": 0, "started": 0.0}

# 日股版基準：1306.T（TOPIX ETF）
BENCHMARK = "1306.T"


# ------------------------------------------------------------------ 統計工具
# 離群值門檻：20 日 ±60%（約 3 個標準差）。微型股單日 +200% 會嚴重污染平均值
CLIP = 60.0


def _stats(returns: list[float], clip: float = CLIP) -> dict:
    """統計。會剔除極端值，並提供中位數（較不受離群值影響）。"""
    if not returns:
        return {"n": 0, "n_raw": 0, "avg": None, "median": None, "p25": None,
                "p75": None, "win": None, "best": None, "worst": None, "trimmed": 0}
    arr = np.asarray(returns, dtype=float)
    n_raw = int(arr.size)
    keep = arr[np.abs(arr) <= clip]
    n_out = n_raw - int(keep.size)
    if keep.size == 0:
        keep = arr
    q25, q75 = np.percentile(keep, [25, 75])
    return {
        "n": int(keep.size),
        "n_raw": n_raw,
        "avg": round(float(keep.mean()), 2),
        "median": round(float(np.median(keep)), 2),
        "p25": round(float(q25), 2),
        "p75": round(float(q75), 2),
        "win": round(float((keep > 0).mean() * 100), 1),
        "best": round(float(keep.max()), 2),
        "worst": round(float(keep.min()), 2),
        "trimmed": n_out,
    }


def _grade(n: int, avg: float | None, win: float | None,
           median: float | None = None) -> str:
    """用「勝率 + 中位數」評級（比平均回報穩健）。

    A 有用：勝率 ≥ 57% 且中位數 ≥ +1.0%，樣本 ≥ 300
    B 一般：勝率 ≥ 53% 且中位數 ≥ 0，樣本 ≥ 300
    C 中性：勝率 ≥ 50%
    D 冇用：勝率 < 50% 或中位數 < 0
    ? 樣本不足：< 300 次
    """
    if n < 300 or win is None or median is None:
        return "?"
    if win >= 57 and median >= 1.0:
        return "A"
    if win >= 53 and median >= 0:
        return "B"
    if win >= 50:
        return "C"
    return "D"


# ------------------------------------------------------------------ 核心回測
def run_backtest(tickers: list[str] | None = None,
                 period: str = "2y",
                 step: int = STEP,
                 start: int = START,
                 progress=None) -> dict:
    """跑一次完整回測，回傳每個形態嘅統計。"""
    tl = [t.upper() for t in (tickers or DEFAULT_UNIVERSE)]
    hist = bulk_history(tl, period=period)
    have = {t: df for t, df in hist.items() if df is not None and len(df) >= start + max(FORWARDS) + 5}

    total = len(have)
    if progress:
        progress(0, total)

    # 每個形態收集 forward returns；同時收集維度級別
    per_pattern: dict[str, dict[int, list[float]]] = {}
    per_group: dict[str, dict[int, list[float]]] = {g: {f: [] for f in FORWARDS} for g in RESONANCE_GROUPS}
    # 共振分數 → forward returns（用嚟驗證共振分數自己有冇用）
    per_reso: dict[int, dict[int, list[float]]] = {k: {f: [] for f in FORWARDS} for k in range(9)}
    # 基準（同期所有股票平均）用嚟計超額回報
    baseline: dict[int, list[float]] = {f: [] for f in FORWARDS}

    done = 0
    for tk, df in have.items():
        closes = df["Close"].to_numpy(dtype=float)
        n = len(closes)
        last_i = n - max(FORWARDS) - 1          # 需要 forward 數據
        if last_i <= start:
            done += 1
            if progress:
                progress(done, total)
            continue

        seen: dict[str, list[float]] = {}        # 同一次觸發只計一次（避免重複）

        for i in range(start, last_i, step):
            window = df.iloc[: i + 1]
            try:
                pats = detect_all(window)
            except Exception:
                continue
            if not pats:
                continue

            rets = {f: (closes[i + f] / closes[i] - 1) * 100 for f in FORWARDS}

            # 基準
            for f in FORWARDS:
                baseline[f].append(rets[f])

            # 個別形態
            for p in pats:
                rec = per_pattern.setdefault(p, {f: [] for f in FORWARDS})
                for f in FORWARDS:
                    rec[f].append(rets[f])

            # 維度（同維度只計一次）
            hit_groups = set()
            for p in pats:
                g = PATTERN_GROUP.get(p, "other")
                if g == "trend_simple":
                    g = "trend"
                if g in RESONANCE_GROUPS:
                    hit_groups.add(g)
            for g in hit_groups:
                for f in FORWARDS:
                    per_group[g][f].append(rets[f])

            # 共振分數
            lvl = len(hit_groups)
            for f in FORWARDS:
                per_reso[lvl][f].append(rets[f])

            seen[tk] = rets  # noqa: F841  (保留語意)

        done += 1
        if progress:
            progress(done, total)

    return _build_report(per_pattern, per_group, per_reso, baseline, len(have))


def _build_report(per_pattern, per_group, per_reso, baseline, n_tickers) -> dict:
    from .i18n import PATTERN_HELP, PATTERN_NAME

    base = {str(f): _stats(baseline[f]) for f in FORWARDS}
    base20 = (base["20"]["avg"] or 0.0)

    patterns = []
    for p, rec in per_pattern.items():
        row = {"pattern": p,
               "name_zh": PATTERN_NAME.get(p, p),
               "group": PATTERN_GROUP.get(p, "other"),
               "help": PATTERN_HELP.get(p, "")}
        for f in FORWARDS:
            row[f"d{f}"] = _stats(rec[f])
        s20 = row["d20"]
        row["excess20"] = round((s20["avg"] or 0) - base20, 2) if s20["avg"] is not None else None
        row["grade"] = _grade(s20["n"], s20["avg"], s20["win"], s20["median"])
        patterns.append(row)

    patterns.sort(key=lambda r: (-(r["d20"]["median"] if r["d20"]["median"] is not None else -999),
                                 -r["d20"]["n"]))

    groups = []
    for g in RESONANCE_GROUPS:
        row = {"group": g}
        for f in FORWARDS:
            row[f"d{f}"] = _stats(per_group[g][f])
        s20 = row["d20"]
        row["excess20"] = round((s20["avg"] or 0) - base20, 2) if s20["avg"] is not None else None
        row["grade"] = _grade(s20["n"], s20["avg"], s20["win"], s20["median"])
        groups.append(row)
    groups.sort(key=lambda r: -(r["d20"]["avg"] if r["d20"]["avg"] is not None else -999))

    reso = []
    for k in range(9):
        rec = per_reso[k]
        total_n = len(rec[20])
        if total_n == 0:
            continue
        row = {"level": k, "n": total_n}
        for f in FORWARDS:
            row[f"d{f}"] = _stats(rec[f])
        s20 = row["d20"]
        row["excess20"] = round((s20["avg"] or 0) - base20, 2) if s20["avg"] is not None else None
        reso.append(row)

    return {
        "patterns": patterns,
        "groups": groups,
        "resonance": reso,
        "baseline": base,
        "tickers": n_tickers,
        "forwards": list(FORWARDS),
        "generated": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()),
    }


# ------------------------------------------------------------------ 快取讀寫
def load_cached() -> dict | None:
    try:
        if not BT_FILE.exists():
            return None
        if time.time() - BT_FILE.stat().st_mtime > TTL:
            return None
        with open(BT_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def save_cache(data: dict) -> None:
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        tmp = BT_FILE.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        tmp.replace(BT_FILE)
    except Exception:
        pass


def job_status() -> dict:
    with _lock:
        return dict(_job)


def start_job(tickers: list[str] | None = None, force: bool = False) -> dict:
    """喺背景跑回測（唔阻住 server）。"""
    with _lock:
        if _job["running"]:
            return {"started": False, "reason": "已有一個回測進行緊", **_job}
        _job.update(running=True, done=0, total=0, started=time.time())

    def work():
        try:
            def prog(done, total):
                with _lock:
                    _job["done"] = done
                    _job["total"] = total

            data = run_backtest(tickers, progress=prog)
            data["_force"] = force
            save_cache(data)
        except Exception as e:  # noqa: BLE001
            with _lock:
                _job["error"] = str(e)[:200]
        finally:
            with _lock:
                _job["running"] = False
                _job["finished"] = time.time()

    threading.Thread(target=work, daemon=True).start()
    return {"started": True, **_job}


def get_report(refresh: bool = False) -> dict:
    """攞回測報告：有快取用快取，冇就即場計（較慢）。"""
    if not refresh:
        cached = load_cached()
        if cached:
            cached["cached"] = True
            return cached
    data = run_backtest()
    save_cache(data)
    data["cached"] = False
    return data


# ------------------------------------------------------------------ 權重推導
def derive_weights(report: dict | None = None) -> dict[str, float]:
    """由回測結果自動推導共振維度權重。

    邏輯：
      1. 取每個維度嘅 20 日中位數回報
      2. 相對基準超額（正數 = 有用）
      3. 映射到 0.4 (最差) ~ 1.8 (最好) 嘅區間
      4. 樣本不足 300 次嘅維度維持中性 1.0
    """
    from .patterns import RESONANCE_GROUPS

    if report is None:
        report = get_report()

    base_med = (report.get("baseline", {}).get("20", {}) or {}).get("median") or 0.0

    raw: dict[str, float] = {}
    for g in RESONANCE_GROUPS:
        row = next((x for x in report.get("groups", []) if x["group"] == g), None)
        if not row:
            raw[g] = 0.0
            continue
        d20 = row.get("d20") or {}
        n = d20.get("n") or 0
        med = d20.get("median")
        if n < 300 or med is None:
            raw[g] = 0.0            # 樣本不足 → 中性
            continue
        raw[g] = float(med) - float(base_med)      # 相對超額（百分點）

    # 線性映射：最差 → 0.4，最好 → 1.8，中間 1.1
    if raw:
        lo, hi = min(raw.values()), max(raw.values())
        span = (hi - lo) or 1.0
        weights = {}
        for g, v in raw.items():
            t = (v - lo) / span                     # 0..1
            weights[g] = round(0.4 + t * 1.4, 2)    # 0.4 .. 1.8
    else:
        weights = {g: 1.0 for g in RESONANCE_GROUPS}

    return weights


WT_FILE = CACHE_DIR / "weights.json"


def save_weights(w: dict) -> None:
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        tmp = WT_FILE.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(w, f, ensure_ascii=False, indent=1)
        tmp.replace(WT_FILE)
    except Exception:
        pass


def load_weights() -> dict | None:
    try:
        if not WT_FILE.exists():
            return None
        with open(WT_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def apply_weights(refresh: bool = False) -> dict:
    """計算權重並套用到 patterns 模組。"""
    from .patterns import set_weights, get_weights

    report = get_report(refresh=refresh)
    new_w = derive_weights(report)
    old_w = get_weights()
    applied = set_weights(new_w)
    save_weights(applied)
    return {"weights": applied, "previous": old_w, "changed": applied != old_w}


# ------------------------------------------------------------------ 定期回測 + 等級變化
GRADE_HISTORY = CACHE_DIR / "grade_history.json"


def _load_grade_history() -> list[dict]:
    try:
        if not GRADE_HISTORY.exists():
            return []
        with open(GRADE_HISTORY, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _save_grade_history(hist: list[dict]) -> None:
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        tmp = GRADE_HISTORY.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(hist[-40:], f, ensure_ascii=False)   # 最多保留 40 次
        tmp.replace(GRADE_HISTORY)
    except Exception:
        pass


def record_grades(report: dict) -> dict:
    """記錄今次評級，同上次比較，搵出升級／降級嘅形態。"""
    from .i18n import PATTERN_NAME

    hist = _load_grade_history()
    now = {p["pattern"]: p["grade"] for p in report.get("patterns", [])}

    prev = hist[-1]["grades"] if hist else {}
    changes = []
    if prev:
        for p, g in now.items():
            old = prev.get(p)
            if old is None or old == g:
                continue
            # 只記錄有意義嘅變化（B↔D 之類）
            if old == g:
                continue
            order = {"A": 4, "B": 3, "C": 2, "D": 1, "?": 0}
            delta = order.get(g, 0) - order.get(old, 0)
            if delta == 0:
                continue
            changes.append({
                "pattern": p,
                "name_zh": PATTERN_NAME.get(p, p),
                "from": old,
                "to": g,
                "direction": "up" if delta > 0 else "down",
            })

    hist.append({
        "ts": time.time(),
        "date": time.strftime("%Y-%m-%d", time.gmtime()),
        "grades": now,
    })
    _save_grade_history(hist)

    return {
        "recorded": True,
        "first_run": not bool(prev),
        "changes": changes,
        "history_runs": len(hist),
        "last_run": hist[-1]["date"] if hist else None,
    }


def grade_changes() -> dict:
    """睇最近兩次回測嘅等級變化（唔會重新計算）。"""
    from .i18n import PATTERN_NAME
    hist = _load_grade_history()
    if len(hist) < 2:
        return {"available": False, "runs": len(hist), "changes": []}
    prev, cur = hist[-2]["grades"], hist[-1]["grades"]
    order = {"A": 4, "B": 3, "C": 2, "D": 1, "?": 0}
    changes = []
    for p, g in cur.items():
        old = prev.get(p)
        if old is None or old == g:
            continue
        delta = order.get(g, 0) - order.get(old, 0)
        if delta == 0:
            continue
        changes.append({
            "pattern": p,
            "name_zh": PATTERN_NAME.get(p, p),
            "from": old, "to": g,
            "direction": "up" if delta > 0 else "down",
        })
    changes.sort(key=lambda x: 0 if x["direction"] == "down" else 1)
    return {"available": True, "runs": len(hist),
            "prev_date": hist[-2]["date"], "cur_date": hist[-1]["date"],
            "changes": changes}


# ------------------------------------------------------------------ 自動排程
_auto: dict = {"enabled": False, "interval_hours": 168, "last": 0.0,
               "thread": None, "next": 0.0}


def auto_status() -> dict:
    with _lock:
        return {"enabled": _auto["enabled"],
                "interval_hours": _auto["interval_hours"],
                "last_run": _auto["last"] or None,
                "next_run": _auto["next"] or None}


def set_auto(enabled: bool, interval_hours: float = 168) -> dict:
    """開啟／關閉每週自動回測（168 小時 = 7 日）。"""
    global _auto
    with _lock:
        _auto["enabled"] = bool(enabled)
        _auto["interval_hours"] = max(1.0, float(interval_hours))
        if enabled and (not _auto["thread"] or not _auto["thread"].is_alive()):
            t = threading.Thread(target=_auto_loop, daemon=True)
            t.start()
            _auto["thread"] = t
        if not enabled:
            _auto["next"] = 0.0
    return auto_status()


def _auto_loop():
    while True:
        time.sleep(300)          # 每 5 分鐘檢查一次
        with _lock:
            if not _auto["enabled"]:
                return
            due = time.time() >= (_auto["last"] + _auto["interval_hours"] * 3600)
            _auto["next"] = (_auto["last"] + _auto["interval_hours"] * 3600)
        if not due:
            continue
        try:
            data = run_backtest()
            save_cache(data)
            rec = record_grades(data)
            apply_weights(refresh=False)
            with _lock:
                _auto["last"] = time.time()
                _auto["last_result"] = rec
        except Exception as e:  # noqa: BLE001
            with _lock:
                _auto["error"] = str(e)[:200]
