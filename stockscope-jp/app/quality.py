"""數據質素：唔好將半日數據當收市價，亦唔好漏咗交易日。

兩個都係 2026-12 審核搵到嘅問題：
  * 東京未收市時跑 pipeline，當日嘅半日 K 線被當成收市價發佈。
  * Yahoo 間中漏咗某啲股票／ETF 嘅一日，「一日升跌」就靜靜咁變咗兩日。
"""
from __future__ import annotations

import datetime as dt
import json
import statistics
from collections import Counter
from pathlib import Path

import pandas as pd

JST = dt.timezone(dt.timedelta(hours=9))
# 東證 15:30 收市；Yahoo 日股報價延遲約 20 分鐘，16:00 之後先當係收市價。
SESSION_FINAL = dt.time(16, 0)


def last_complete_date(now: dt.datetime | None = None) -> dt.date:
    """最近一個「當日數據已經定案」嘅日本日期。"""
    now = (now or dt.datetime.now(dt.timezone.utc)).astimezone(JST)
    return now.date() if now.time() >= SESSION_FINAL else now.date() - dt.timedelta(days=1)


def drop_unfinished(ticker: str, df: pd.DataFrame, now: dt.datetime | None = None) -> pd.DataFrame:
    """日股：剔走未收市嘅當日 K 線。"""
    if df is None or len(df) == 0 or not ticker.upper().endswith(".T"):
        return df
    return df[df.index.date <= last_complete_date(now)]


def _label_dates(labels: list[str], end: dt.date) -> list[dt.date]:
    """快照嘅 ohlc.t 只有 "MM-DD"；由快照日期倒推返年份。"""
    out: list[dt.date] = []
    year, prev = end.year, (end.month, end.day)
    for label in reversed(labels):
        md = (int(label[:2]), int(label[3:5]))
        if md > prev:
            year -= 1
        out.append(dt.date(year, *md))
        prev = md
    return out[::-1]


def load_snapshots(paths: list[Path]) -> list[dict]:
    """讀舊快照 → [{ticker: {date: (o, h, l, c, v)}}]，新嘅排先。

    只收「快照生成時已經收咗市」嘅 K 線，舊版出過嘅半日數據唔會攞返嚟用。
    """
    snaps = []
    for path in paths:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            made = dt.datetime.strptime(data["generated"], "%Y-%m-%d %H:%M UTC")
            made = made.replace(tzinfo=dt.timezone.utc)
            final = last_complete_date(made)
            bars = {}
            for row in data.get("rows", []):
                o = row.get("ohlc") or {}
                if not o.get("t"):
                    continue
                dates = _label_dates(o["t"], made.astimezone(JST).date())
                bars[row["ticker"]] = {
                    d: (o["o"][i], o["h"][i], o["l"][i], o["c"][i], o["v"][i])
                    for i, d in enumerate(dates)
                    if d <= final and o["c"][i]
                }
        except Exception:
            continue
        snaps.append((made, bars))
    snaps.sort(key=lambda s: s[0], reverse=True)
    return [bars for _, bars in snaps]


def _bar_from_snapshots(snapshots: list[dict], ticker: str, day: dt.date,
                        df: pd.DataFrame) -> dict | None:
    """由舊快照攞返嗰日，按重疊日子嘅收市價比例換算（處理除息後嘅價格調整）。"""
    close = {d: float(c) for d, c in zip(df.index.date, df["Close"])}
    for snap in snapshots:
        bars = snap.get(ticker) or {}
        if day not in bars:
            continue
        near = sorted((d for d in bars if d in close), key=lambda d: abs((d - day).days))[:5]
        if not near:
            continue
        k = statistics.median(close[d] / bars[d][3] for d in near)
        o, h, l, c, v = bars[day]
        return {"Open": o * k, "High": h * k, "Low": l * k, "Close": c * k, "Volume": v}
    return None


def repair_gaps(hist: dict[str, pd.DataFrame], snapshots: list[dict], refetch=None,
                lookback: int = 160, now: dt.datetime | None = None) -> dict[str, list[dt.date]]:
    """就地補返缺咗嘅交易日，回傳仍然補唔到嘅 {ticker: [date]}。

    應該有嘅日子 = 過半股票有嘅日子 ∪ 舊快照出過嘅日子（出過就唔可以消失）。
    """
    cutoff = last_complete_date(now)
    counts = Counter(d for df in hist.values() for d in df.index.date[-lookback:])
    calendar = {d for d, n in counts.items() if n * 2 >= len(hist)}
    unresolved: dict[str, list[dt.date]] = {}
    for ticker, df in list(hist.items()):
        have = sorted(set(df.index.date))
        if not have:
            continue
        start = have[-lookback:][0]
        expected = set(calendar)
        for snap in snapshots:
            expected.update(snap.get(ticker) or {})
        missing = sorted(d for d in expected.difference(have) if start < d <= cutoff)
        if not missing:
            continue

        if refetch:  # 批量下載漏咗嘅，單隻再抓一次通常就有
            try:
                fresh = refetch(ticker)
                add = fresh[[d in missing for d in fresh.index.date]]
                if len(add):
                    df = pd.concat([df, add[[c for c in df.columns if c in add.columns]]]).sort_index()
            except Exception:
                pass

        for day in [d for d in missing if d not in set(df.index.date)]:
            bar = _bar_from_snapshots(snapshots, ticker, day, df)
            if bar:
                row = pd.DataFrame([bar], index=pd.DatetimeIndex([pd.Timestamp(day)]))
                df = pd.concat([df, row[[c for c in df.columns if c in row.columns]]]).sort_index()

        hist[ticker] = df
        still = [d for d in missing if d not in set(df.index.date)]
        if still:
            unresolved[ticker] = still
    return unresolved
