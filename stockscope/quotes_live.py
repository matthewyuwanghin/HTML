#!/usr/bin/env python3
"""最新報價（輕量）—— 只抓「最後成交價」，唔跑回測、唔抓圖、唔重寫網頁。

設計原因
--------
每晚一次嘅完整 export（`export_daily.py`）要跑回測 + 抓 400+ 張 Finviz 圖，
用 4 分鐘、寫 10 MB 頁面。要「價格貼近即時」冇理由每次都做咁重。

所以另開一條輕量線：
    quotes_live.py  →  data/live.json（幾十 KB）
前端每 60 秒 fetch 一次 live.json，直接改價位／漲跌／時間標籤，
唔使重建頁面，repo 亦唔會因為每 10 分鐘一個 10 MB HTML 而爆。

用法
----
    python3 stockscope/quotes_live.py                      # 美股（預設）
    python3 stockscope/quotes_live.py --market jp \
        --data stockscope-jp/data --tz Asia/Tokyo \
        --sessions 09:00-15:30 --prev-sessions 08:00-16:00

輸出格式（live.json）
--------------------
{
  "generated": "2026-12-26 01:12 HKT",
  "ts": 1798705920,
  "market": "us",
  "session": "regular",          # pre / regular / lunch / post / closed
  "asof": "2026-12-24",          # 最後完整交易日（嚟自 latest.json）
  "source": "intraday",          # intraday / daily / cache
  "count": 437,
  "quotes": {
    "MA": {"p": 682.4, "pc": 673.37, "c": 1.34, "t": "2026-12-24T10:57:00-05:00",
            "d": "2026-12-24", "o": 674.1, "h": 684.9, "l": 671.2, "v": 2413000}
  }
}
`p` 最後價、`pc` 前收市（對比基準）、`c` 漲跌 %、`t` 成交時間（ISO，當地時區）。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

HKT = timezone(timedelta(hours=8))

# 各市場交易時段（當地時間，分鐘表示）
MARKETS = {
    "us": {
        "tz": "America/New_York",
        "pre": (240, 570),        # 04:00–09:30
        "regular": (570, 960),    # 09:30–16:00
        "post": (960, 1200),      # 16:00–20:00
        "label": "美東",
    },
    "jp": {
        "tz": "Asia/Tokyo",
        "pre": (480, 540),        # 08:00–09:00
        "regular": (540, 930),    # 09:00–15:30（中間 11:30–12:30 休市，照當 regular）
        "post": (930, 1000),
        "label": "日本",
    },
}


def hkt_now() -> str:
    return datetime.now(HKT).strftime("%Y-%m-%d %H:%M HKT")


def session_state(market: str) -> str:
    """回傳 pre / regular / lunch / post / overnight / closed（按當地時間）。

    美股：2026 起有 23 小時／隔夜交易（Blue Ocean ATS、NYSE Arca、Nasdaq 延長時段）。
      20:00–04:00 美東 = overnight（週日至四晚；週五晚起停）。
    """
    cfg = MARKETS[market]
    now = datetime.now(ZoneInfo(cfg["tz"]))
    mins = now.hour * 60 + now.minute
    if now.weekday() >= 5:
        # 週日晚 20:00 起（美東）已經有隔夜交易
        if market == "us" and now.weekday() == 6 and mins >= 1200:
            return "overnight"
        return "closed"
    if market == "us" and (mins >= 1200 or mins < 240):   # 20:00–04:00 隔夜
        return "overnight"
    if market == "jp" and 690 <= mins < 750:      # 11:30–12:30 東京午休
        return "lunch"
    p0, p1 = cfg["pre"]
    r0, r1 = cfg["regular"]
    q0, q1 = cfg["post"]
    if p0 <= mins < p1:
        return "pre"
    if r0 <= mins < r1:
        return "regular"
    if q0 <= mins < q1:
        return "post"
    return "closed"


def _load_tickers(data_dir: Path) -> tuple[list[str], dict[str, float], str | None]:
    """由 latest.json 攞 ticker 清單、前收市價、asof。"""
    p = data_dir / "latest.json"
    if not p.exists():
        raise SystemExit(f"搵唔到 {p}")
    d = json.loads(p.read_text(encoding="utf-8"))
    rows = d.get("rows") or []
    tickers, prev = [], {}
    for r in rows:
        t = r.get("ticker")
        if not t or r.get("cash_like"):
            continue
        tickers.append(t)
        if r.get("price"):
            prev[t] = float(r["price"])
    return tickers, prev, d.get("asof") or d.get("price_date") or d.get("date")


def _chunks(seq: list[str], n: int):
    for i in range(0, len(seq), n):
        yield seq[i:i + n]


def _day_stats(sub):
    """由 1m / 1d 子表計「當日」O/H/L/V + 最後價 + 交易日期。

    回傳 {"p","t","d","o","h","l","v"} 或 None。
    有呢組數，前端就可以畫「今日呢根真 K 線」（唔止得個價）。
    """
    try:
        cl = sub["Close"].dropna()
        if not len(cl):
            return None
        last_ts = cl.index[-1]
        p = float(cl.iloc[-1])
        day_key = last_ts.date() if hasattr(last_ts, "date") else None
        try:
            same = sub[sub.index.map(lambda x: x.date() == day_key)]
        except Exception:                                   # noqa: BLE001
            same = sub
        if not len(same):
            same = sub

        def _f(col, how):
            if col not in same:
                return None
            sr = same[col].dropna()
            if not len(sr):
                return None
            return float({"first": sr.iloc[0], "max": sr.max(), "min": sr.min(),
                          "sum": sr.sum()}[how])

        o, hi, lo, vol = _f("Open", "first"), _f("High", "max"), _f("Low", "min"), _f("Volume", "sum")
        return {
            "p": round(p, 6), "t": last_ts.isoformat(),
            "d": day_key.isoformat() if day_key else None,
            "o": None if o is None else round(o, 6),
            "h": None if hi is None else round(hi, 6),
            "l": None if lo is None else round(lo, 6),
            "v": None if vol is None else round(vol, 2),
        }
    except Exception:                                        # noqa: BLE001
        return None


def _fetch_intraday(tickers: list[str], chunk: int = 50) -> dict[str, dict]:
    """最後一分鐘價 + 當日 OHLCV（含盤前盤後）。回傳 {ticker: {p,t,d,o,h,l,v}}。"""
    import yfinance as yf

    out: dict[str, dict] = {}
    for part in _chunks(tickers, chunk):
        try:
            df = yf.download(
                part, period="1d", interval="1m", group_by="ticker",
                prepost=True, progress=False, threads=True, auto_adjust=False,
            )
        except Exception as e:  # noqa: BLE001
            print(f"  ⚠️ 1m 批次失敗（{len(part)} 隻）：{e}", flush=True)
            continue
        if df is None or len(df) == 0:
            continue
        for t in part:
            try:
                sub = df[t] if getattr(df.columns, "nlevels", 1) > 1 else df
                st = _day_stats(sub)
                if st:
                    out[t] = st
            except Exception:  # noqa: BLE001
                continue
    return out


def _fetch_daily(tickers: list[str], chunk: int = 80) -> dict[str, dict]:
    """1m 冇數據（例如休市／被限流）時嘅後備：最近 5 日 OHLCV。"""
    import yfinance as yf

    out: dict[str, dict] = {}
    for part in _chunks(tickers, chunk):
        try:
            df = yf.download(
                part, period="5d", interval="1d", group_by="ticker",
                progress=False, threads=True, auto_adjust=False,
            )
        except Exception as e:  # noqa: BLE001
            print(f"  ⚠️ 1d 批次失敗（{len(part)} 隻）：{e}", flush=True)
            continue
        if df is None or len(df) == 0:
            continue
        for t in part:
            try:
                sub = df[t] if getattr(df.columns, "nlevels", 1) > 1 else df
                st = _day_stats(sub)
                if st:
                    out[t] = st
            except Exception:  # noqa: BLE001
                continue
    return out


def is_stale(st: dict, market: str, today: str | None,
             now: "datetime | None" = None, max_age_s: int = 1200) -> bool:
    """報價係唔係「舊」：交易日唔係今日，而且已經超過 20 分鐘冇新成交。

    隔夜時段會跨過午夜（美東 20:00–04:00），所以唔可以淨係睇日期 ——
    只要成交時間仍然新鮮（例如隔夜時段一路有成交），就唔算 stale。
    """
    if not today or not st.get("d") or str(st["d"]) == today:
        return False
    try:
        tz = ZoneInfo(MARKETS[market]["tz"])
        t = datetime.fromisoformat(str(st.get("t") or "").replace("Z", "+00:00"))
        if t.tzinfo is None:
            t = t.replace(tzinfo=tz)
        cur = now or datetime.now(tz)
        return (cur - t).total_seconds() > max_age_s
    except Exception:                                     # noqa: BLE001
        return True                                       # 冇成交時間 → 當舊


def build(market: str, data_dir: Path, out: Path) -> dict:
    tickers, prev, asof = _load_tickers(data_dir)
    state = session_state(market)
    print(f"[live] {market} · session={state} · {len(tickers)} 隻 · asof={asof}", flush=True)

    t0 = time.time()
    src = "intraday"
    raw = _fetch_intraday(tickers)
    if len(raw) < len(tickers) * 0.6:          # 太大量失敗 → 用日線後備補
        print(f"  ⚠️ 1m 只攞到 {len(raw)}/{len(tickers)}，用日線補 …", flush=True)
        fallback = _fetch_daily([t for t in tickers if t not in raw])
        if fallback:
            raw.update(fallback)
            src = "intraday+daily" if len(raw) > len(fallback) else "daily"
    print(f"[live] 攞到 {len(raw)}/{len(tickers)} 隻，用咗 {time.time() - t0:.0f}s", flush=True)

    # 重試漏咗嘅股（實測會有幾隻 timeout；MA 就係咁曾經整隻失蹤）
    missing = [t for t in tickers if t not in raw]
    for parts in (3, 2, 1):
        if not missing:
            break
        print(f"  \u21bb 重試漏咗嘅 {len(missing)} 隻（切 {parts} 批）…", flush=True)
        retry = _fetch_intraday(missing, chunk=max(1, -(-len(missing) // parts)))
        if retry:
            raw.update(retry)
            missing = [t for t in tickers if t not in raw]
    if missing:
        print(f"  \u26a0\ufe0f 仍然攞唔到：{', '.join(missing[:12])}", flush=True)

    # 當地「今日」日期：如果報價嘅交易日唔係今日，代表隔夜／延長時段冇新成交
    try:
        _today = datetime.now(ZoneInfo(MARKETS[market]["tz"])).date().isoformat()
    except Exception:                                     # noqa: BLE001
        _today = None

    quotes: dict[str, dict] = {}
    for t, st in raw.items():
        price = st.get("p")
        if price is None:
            continue
        pc = prev.get(t)
        chg = round((price / pc - 1) * 100, 3) if pc else None
        q = {"p": price, "pc": pc, "c": chg, "t": st.get("t")}
        # 當日 OHLCV —— 前端用嚟畫「今日」呢根真 K 線（同分數／形態同一刻）
        for k in ("o", "h", "l", "v", "d"):
            if st.get(k) is not None:
                q[k] = st[k]
        if is_stale(st, market, _today):
            q["stale"] = 1
        quotes[t] = q

    # 24/7 長跑保險：今輪攞唔到嘅股票，沿用上一輪報價（標記 stale），
    # 咁「某幾隻 timeout」或者「假期完全冇成交」都唔會令卡片突然冇價。
    prev_live = {}
    try:
        if out.exists():
            prev_live = (json.loads(out.read_text(encoding="utf-8")) or {}).get("quotes") or {}
    except Exception:                                     # noqa: BLE001
        prev_live = {}
    carried = 0
    if prev_live:
        for t, pq in prev_live.items():
            if t in quotes or t not in tickers or not isinstance(pq, dict):
                continue
            q = dict(pq)
            q["stale"] = 1                                # 今輪冇刷新 → 一定標舊
            quotes[t] = q
            carried += 1
        if carried:
            print(f"  \u21ba 沿用上一輪報價 {carried} 隻（標記為舊價）", flush=True)

    payload = {
        "generated": hkt_now(),
        # 前端靠呢個 epoch 計「報價幾多分鐘前」；唔好用字串 parse（HKT 字串瀏覽器唔一定識）
        "ts": int(time.time()),
        "market": market,
        "session": state,
        "asof": asof,
        "source": src,
        "count": len(quotes),
        "quotes": quotes,
    }
    # 今輪幾乎全軍覆沒（供應商出事）→ 寧願唔覆蓋，保留上一次好數據，
    # 前端會見到「報價 N 分鐘前」慢慢變大，好過假裝新鮮（ts 一改就變「0 分鐘前」）。
    fresh = len(quotes) - carried
    if fresh <= 3 and len(prev_live) > 20:
        print(f"  \u26a0\ufe0f 今輪只攞到 {fresh} 隻新報價 → 保留上一輪 live.json（唔覆蓋）", flush=True)
        payload.update({"count": len(prev_live), "quotes": prev_live, "error": "fetch_failed"})
        return payload

    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
                   encoding="utf-8")
    tmp.replace(out)
    print(f"[live] 寫入 {out} ({out.stat().st_size / 1024:.0f} KB)", flush=True)
    return payload


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--market", choices=["us", "jp"], default="us")
    ap.add_argument("--data", default=None, help="data 目錄（預設 stockscope/data）")
    ap.add_argument("--out", default=None, help="輸出路徑（預設 <data>/live.json）")
    ap.add_argument("--min-interval", type=int, default=0,
                    help="如果 live.json 新過 N 秒就唔重跑（避免連續手動觸發）")
    args = ap.parse_args()

    here = Path(__file__).resolve().parent
    data_dir = Path(args.data) if args.data else (here / "data")
    out = Path(args.out) if args.out else (data_dir / "live.json")

    if args.min_interval and out.exists():
        # ⚠️ 唔可以用檔案 mtime：GitHub Actions 每次 checkout 都會將 mtime 變成「剛剛」，
        #    咁就會永遠 skip，報價永遠唔會更新。要用檔案內容入面嘅 ts。
        prev_ts = None
        try:
            prev = json.loads(out.read_text(encoding="utf-8"))
            prev_ts = prev.get("ts")
            if not isinstance(prev_ts, (int, float)):
                prev_ts = None
        except Exception:  # noqa: BLE001
            prev_ts = None
        if prev_ts is not None:
            age = time.time() - prev_ts
            if age < args.min_interval:
                print(f"[live] live.json 內容只係 {age:.0f}s 前（ts），跳過（--min-interval）")
                return 0
            print(f"[live] 上次報價 {age / 60:.0f} 分鐘前，照跑")
        else:
            print("[live] 舊檔冇 ts → 照跑")

    try:
        build(args.market, data_dir, out)
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001
        print(f"❌ 失敗：{e}", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
