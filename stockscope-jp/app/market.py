"""市場分析模組：行業熱力圖、相對強弱、成交量異常、形態持續時間。"""
from __future__ import annotations

import threading
import time

import numpy as np
import pandas as pd

from .data import bulk_history
from .universe import DEFAULT_UNIVERSE, asset_type
from .screener import _PAT_CACHE, _patterns_for, load_names, _NAMES, display_name

BENCHMARK = "1306.T"

# GICS 11 個主要板塊（英文 → 中文）
SECTORS = {
    "Technology": "科技",
    "Communication Services": "通訊服務",
    "Consumer Cyclical": "非必需消費",
    "Consumer Defensive": "必需消費",
    "Financial Services": "金融",
    "Healthcare": "醫療保健",
    "Industrials": "工業",
    "Energy": "能源",
    "Utilities": "公用事業",
    "Real Estate": "房地產",
    "Basic Materials": "原材料",
}

# 上市公司所屬板塊的簡易對照（因為我們刻意唔逐隻 call .info）
# 用 ticker → sector 快取檔補充；冇資料就歸「其他」
_SECTOR_CACHE: dict[str, str] = {}
_SECTOR_LOCK = threading.Lock()


def _sector_of(ticker: str) -> str:
    with _SECTOR_LOCK:
        return _SECTOR_CACHE.get(ticker, "其他")


def set_sectors(mapping: dict[str, str]) -> None:
    with _SECTOR_LOCK:
        _SECTOR_CACHE.update(mapping)


def sectors_status() -> dict:
    with _SECTOR_LOCK:
        return {"known": len(_SECTOR_CACHE), "sectors": len(set(_SECTOR_CACHE.values()))}


# ------------------------------------------------------------------ 量能異常
def volume_anomaly(df: pd.DataFrame) -> dict:
    """今日成交量 vs 20 日平均。"""
    if df is None or len(df) < 25:
        return {"ratio": None, "level": "none"}
    vol = df["Volume"].to_numpy(dtype=float)
    avg = float(np.mean(vol[-21:-1]))
    if avg <= 0:
        return {"ratio": None, "level": "none"}
    ratio = float(vol[-1]) / avg
    if ratio >= 3:
        level = "extreme"     # 3 倍以上：重大消息 / 機構進場
    elif ratio >= 2:
        level = "high"
    elif ratio >= 1.5:
        level = "elevated"
    elif ratio <= 0.4:
        level = "quiet"
    else:
        level = "normal"
    return {"ratio": round(ratio, 2), "level": level}


VOLUME_ZH = {
    "extreme": "爆量 3x+",
    "high": "放量 2x+",
    "elevated": "略增 1.5x+",
    "normal": "正常",
    "quiet": "萎縮",
    "none": "冇數據",
}


# ------------------------------------------------------------------ 相對強弱
def relative_strength(df: pd.DataFrame, bench: pd.DataFrame) -> dict:
    """RS Line：股票 vs 1306.T 的相對表現。

    RS > 0 表示跑贏大市。O'Neil CANSLIM 用的 RS Rating 簡化版。
    """
    if df is None or bench is None or len(df) < 70:
        return {"rs_20": None, "rs_60": None, "rs_rating": None, "trend": None}

    def ret(series: pd.Series, n: int) -> float | None:
        if len(series) < n + 1:
            return None
        return (float(series.iloc[-1]) / float(series.iloc[-1 - n]) - 1) * 100

    rs20 = rs60 = rs120 = None
    s, b = df["Close"], bench["Close"]
    r20, b20 = ret(s, 20), ret(b, 20)
    if r20 is not None and b20 is not None:
        rs20 = round(r20 - b20, 2)
    r60, b60 = ret(s, 60), ret(b, 60)
    if r60 is not None and b60 is not None:
        rs60 = round(r60 - b60, 2)
    r120, b120 = ret(s, 120), ret(b, 120)
    if r120 is not None and b120 is not None:
        rs120 = round(r120 - b120, 2)

    # RS Rating（0-99）：加權 40/35/25
    rating = None
    if rs20 is not None and rs60 is not None:
        raw = 0.4 * rs20 + 0.35 * rs60 + 0.25 * (rs120 or rs60)
        # 對映到 0-99：+15% 超額 → 接近 99
        rating = int(max(0, min(99, round(50 + raw * 3.2))))

    trend = None
    if rs20 is not None and rs60 is not None:
        trend = "improving" if rs20 > rs60 / 3 else ("weakening" if rs20 < -1 else "stable")

    return {"rs_20": rs20, "rs_60": rs60, "rs_120": rs120,
            "rs_rating": rating, "trend": trend}


RS_TREND_ZH = {
    "improving": "改善中",
    "stable": "穩定",
    "weakening": "轉弱",
    None: "—",
}


# ------------------------------------------------------------------ 形態持續時間
def pattern_age(ticker: str, df: pd.DataFrame, patterns: list[str],
                max_lookback: int = 20) -> dict:
    """計每個形態連續出現咗幾多日。

    做法：由今日倒數，睇下每個形態連續出現幾多日。
    回傳 {pattern: days}，days=1 表示今日首次出現。
    """
    if not patterns or df is None or len(df) < 60:
        return {}

    from .patterns import detect_all

    ages: dict[str, int] = {p: 0 for p in patterns}
    limit = min(max_lookback, len(df) - 45)

    for back in range(0, limit):
        window = df.iloc[: len(df) - back]
        if len(window) < 40:
            break
        try:
            past = set(detect_all(window))
        except Exception:
            break
        for p in patterns:
            if p in past:
                ages[p] = back + 1
            elif ages[p] > 0:
                pass          # 已經斷咗，保留之前計到嘅日數

    return ages


def pattern_freshness(ages: dict[str, int]) -> dict:
    """分類形態新舊程度。"""
    if not ages:
        return {"new": [], "recent": [], "old": [], "new_count": 0}
    new = [p for p, a in ages.items() if a <= 3]
    recent = [p for p, a in ages.items() if 3 < a <= 10]
    old = [p for p, a in ages.items() if a > 10]
    return {"new": new, "recent": recent, "old": old,
            "new_count": len(new), "recent_count": len(recent), "old_count": len(old)}


# ------------------------------------------------------------------ 行業熱力圖
def sector_heatmap(tickers: list[str] | None = None, period: str = "1y") -> dict:
    """11 個板塊的平均評分 + 形態強度 + 資金流向。"""
    from .analysis import analyze_technical
    from .screener import _num, _return_pct

    tl = [t.upper() for t in (tickers or DEFAULT_UNIVERSE)]
    if BENCHMARK not in tl:
        tl.append(BENCHMARK)
    hist = bulk_history(tl, period=period)
    bench = hist.get(BENCHMARK)

    buckets: dict[str, list[dict]] = {}
    overall: list[dict] = []

    for t, df in hist.items():
        if df is None or len(df) < 60:
            continue
        if asset_type(t) != "stock":
            continue
        try:
            tech = analyze_technical(df, {})
            pinfo = _patterns_for(t, df)
            pats = pinfo["patterns"]
            reso = pinfo["resonance"]["score"]
            r1m = _return_pct(df["Close"], 21)
            rs = relative_strength(df, bench)
            va = volume_anomaly(df)
        except Exception:
            continue

        row = {
            "ticker": t,
            "name": display_name(t),
            "price": _num(float(df["Close"].iloc[-1])),
            "change_pct": _num((float(df["Close"].iloc[-1]) / float(df["Close"].iloc[-2]) - 1) * 100),
            "pattern_count": len(pats),
            "score": tech["score"],
            "resonance": reso,
            "r1m": _num(r1m),
            "rs_rating": rs["rs_rating"],
            "vol_ratio": va["ratio"],
        }
        overall.append(row)
        sec = _sector_of(t)
        buckets.setdefault(sec, []).append(row)

    rows = []
    for en, zh in SECTORS.items():
        items = buckets.get(en, [])
        if not items:
            rows.append({"sector": en, "name_zh": zh, "count": 0,
                         "avg_score": None, "avg_reso": None,
                         "hot_pct": None, "avg_r1m": None, "avg_rs": None})
            continue
        sc = [x["score"] for x in items]
        rs_ = [x["resonance"] for x in items]
        r1 = [x["r1m"] for x in items if x["r1m"] is not None]
        rsr = [x["rs_rating"] for x in items if x["rs_rating"] is not None]
        hot = sum(1 for x in items if x["resonance"] >= 75)
        rows.append({
            "sector": en, "name_zh": zh, "count": len(items),
            "avg_score": round(float(np.mean(sc)), 1),
            "avg_reso": round(float(np.mean(rs_)), 1),
            "hot_pct": round(hot / len(items) * 100, 1),
            "avg_r1m": round(float(np.mean(r1)), 2) if r1 else None,
            "avg_rs": round(float(np.mean(rsr)), 1) if rsr else None,
        })

    rows.sort(key=lambda r: -(r["avg_reso"] if r["avg_reso"] is not None else -1))

    # 排行榜
    top = sorted(overall, key=lambda x: -(x["rs_rating"] if x["rs_rating"] is not None else -1))[:25]
    vol_hot = [x for x in overall if (x["vol_ratio"] or 0) >= 2]
    vol_hot.sort(key=lambda x: -(x["vol_ratio"] or 0))

    return {
        "sectors": rows,
        "top_rs": top,
        "volume_anomalies": vol_hot[:30],
        "summary": {
            "stocks": len(overall),
            "known_sectors": sum(1 for r in rows if r["count"] > 0),
            "strong_sectors": [r["name_zh"] for r in rows
                               if r["avg_reso"] is not None and r["avg_reso"] >= 60],
            "vol_alerts": len(vol_hot),
        },
        "updated": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()),
    }


# ------------------------------------------------------------------ 行業資料載入
_SECTOR_FILE = None


def _sector_cache_file():
    global _SECTOR_FILE
    if _SECTOR_FILE is None:
        from .backtest import CACHE_DIR
        _SECTOR_FILE = CACHE_DIR / "sectors.json"
    return _SECTOR_FILE


def load_sector_cache() -> int:
    """由磁碟載入行業快取。"""
    import json
    f = _sector_cache_file()
    try:
        if not f.exists():
            return 0
        with open(f, encoding="utf-8") as fh:
            data = json.load(fh)
        set_sectors(data)
        return len(data)
    except Exception:
        return 0


def save_sector_cache() -> None:
    import json
    f = _sector_cache_file()
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        with _SECTOR_LOCK:
            data = dict(_SECTOR_CACHE)
        tmp = f.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False)
        tmp.replace(f)
    except Exception:
        pass


def fetch_sectors(tickers: list[str], workers: int = 10,
                  progress=None) -> int:
    """批量攞行業分類（每個 ticker 一次 .info，較慢但只需做一次）。"""
    from concurrent.futures import ThreadPoolExecutor, as_completed
    from .data import get_info

    todo = [t for t in tickers if _sector_of(t) == "其他"]
    if not todo:
        return 0

    got = 0
    done = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(get_info, t): t for t in todo}
        for fut in as_completed(futs):
            t = futs[fut]
            done += 1
            try:
                info = fut.result() or {}
                sec = info.get("sector") or ""
                if sec in SECTORS:
                    with _SECTOR_LOCK:
                        _SECTOR_CACHE[t] = sec
                    got += 1
            except Exception:
                pass
            if progress and done % 10 == 0:
                progress(done, len(todo))

    save_sector_cache()
    return got
