#!/usr/bin/env python3
"""即時重算分數／形態（配合 quotes_live.py）—— 令網站所有內容同股價一樣「即時」。

做法
----
1. 讀 `data/latest.json`（每隻股票最近 160 根日線 + 現成指標）
2. 讀 `data/live.json`（10 分鐘前抓到嘅即時價）
3. 將即時價當成「臨時最後一根 K 線」（provisional bar，未收市）接上去
4. 用返同每晚一樣嘅引擎（analyze_technical / detect_all）重新計分數、形態、MA、RSI
5. 寫 `data/live_score.json`（幾百 KB）——前端 fetch 到就即刻換走所有數字

用法
----
    python3 stockscope/live_score.py --data stockscope/data
    python3 stockscope/live_score.py --data stockscope-jp/data --market jp
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from app.analysis import analyze_technical          # noqa: E402
from app.patterns import detect_all                 # noqa: E402
from export_daily import _ohlc, _tdx_topbottom      # noqa: E402  （同每晚同一套指標）


def hkt_now() -> str:
    return time.strftime("%Y-%m-%d %H:%M HKT", time.gmtime(time.time() + 8 * 3600))


def grade_of(score: float | None) -> str:
    """同網站用嘅 gradeOf 完全一樣（78/68/55/42）。"""
    s = score or 0
    return "A" if s >= 78 else "B" if s >= 68 else "C" if s >= 55 else "D" if s >= 42 else "F"


def _frame(ohlc: dict, asof: str):
    """由 latest.json 嘅精簡 ohlc 重建 DataFrame（指標只睇次序，唔理真實日期）。"""
    c = ohlc.get("c") or []
    n = len(c)
    if n < 30:
        return None
    idx = pd.date_range(end=pd.Timestamp(asof), periods=n, freq="B")
    df = pd.DataFrame({
        "Open": ohlc.get("o") or c,
        "High": ohlc.get("h") or c,
        "Low": ohlc.get("l") or c,
        "Close": c,
        "Volume": ohlc.get("v") or [0] * n,
    }, index=idx)
    return df


def build(data_dir: Path, market: str) -> dict:
    latest = json.loads((data_dir / "latest.json").read_text(encoding="utf-8"))
    rows = latest.get("rows") or []
    asof = latest.get("asof") or latest.get("date") or ""
    live_path = data_dir / "live.json"
    live = json.loads(live_path.read_text(encoding="utf-8")) if live_path.exists() else {}
    quotes = live.get("quotes") or {}
    session = live.get("session") or ""

    out: dict[str, dict] = {}
    miss = 0
    for r in rows:
        tk = r.get("ticker")
        ohlc = r.get("ohlc") or {}
        q = quotes.get(tk)
        if not tk or not ohlc.get("c") or not q or not q.get("p"):
            miss += 1
            continue
        df0 = _frame(ohlc, asof or "2026-01-01")
        if df0 is None:
            miss += 1
            continue
        p = float(q["p"])
        pc = float(q.get("pc") or df0["Close"].iloc[-1])
        d_o = float(q.get("o") or pc)
        d_h = max(float(q.get("h") or max(p, pc)), p, d_o)
        d_l = min(float(q.get("l") or min(p, pc)), p, d_o)
        d_v = float(q.get("v") or 0)

        # 基準 = 同一份 160 根日線（同每晚一樣嘅收市價），用嚟做「delta」
        try:
            base_t = analyze_technical(df0, {})
            base_p = detect_all(df0)
        except Exception:                        # noqa: BLE001
            miss += 1
            continue

        # 隔夜時段（美東 20:00–04:00）：供應商多數未更新，報價只係上一日收市
        # → 唔好加假 K 線，亦唔好覆蓋已收市嗰根（等真數據嚟到先算）
        _qd0 = q.get("d")
        if session == "overnight" and _qd0 and pd.Timestamp(str(_qd0)) <= df0.index[-1]:
            miss += 1
            continue

        # 新 K 線要用「報價真正嘅交易日」（q.d）；冇就靠 +1 日估
        nxt = df0.index[-1] + pd.Timedelta(days=1)
        qd = q.get("d")
        if qd:
            try:
                _qd = pd.Timestamp(str(qd))
                if _qd > df0.index[-1]:
                    nxt = _qd
                elif _qd == df0.index[-1].normalize():
                    # 日線已經有呢一日 → 唔好再加一根重複 K 線（只更新最後一根）
                    nxt = None
            except Exception:                        # noqa: BLE001
                pass
        if nxt is None:
            df = df0.copy()
            _li = df.index[-1]
            df.loc[_li, "Close"] = p
            df.loc[_li, "High"] = max(float(df.loc[_li, "High"]), p, d_h)
            df.loc[_li, "Low"] = min(float(df.loc[_li, "Low"]), p, d_l)
            if d_v:
                df.loc[_li, "Volume"] = d_v
        else:
            new_row = pd.DataFrame({"Open": [d_o], "High": [d_h], "Low": [d_l],
                                    "Close": [p], "Volume": [d_v]}, index=[nxt])
            df = pd.concat([df0, new_row])
        try:
            tech = analyze_technical(df, {})
        except Exception as e:                   # noqa: BLE001
            print(f"  ⚠️ {tk}: analyze 失敗 {e}", flush=True)
            miss += 1
            continue
        try:
            pats_live = detect_all(df)
        except Exception:                        # noqa: BLE001
            pats_live = list(base_p)

        # 分數：每晚分數 + (即時 bar 帶嚟嘅變化)；形態：每晚清單 + 新增 - 消失
        base_score = base_t.get("score")
        live_delta = (tech.get("score") or 0) - (base_score or 0)
        nightly_score = r.get("score")
        if nightly_score is None:
            score = tech.get("score")
        else:
            score = max(0.0, min(100.0, float(nightly_score) + live_delta))
        nightly_pats = list(r.get("patterns") or [])
        gone = set(base_p) - set(pats_live)
        added = [x for x in pats_live if x not in set(base_p)]
        pats = [x for x in nightly_pats if x not in gone]
        for x in added:
            if x not in pats:
                pats.append(x)

        # 最後一點（新 bar）嘅 OHLC／均線／MACD／頂底 —— 前端直接 push 落現有陣列
        last = None
        try:
            oh = _ohlc(df)
            tb = _tdx_topbottom(df) or {}
            if oh:
                last = {
                    "o": oh["o"][-1], "h": oh["h"][-1], "l": oh["l"][-1], "c": oh["c"][-1],
                    "v": oh["v"][-1], "t": oh["t"][-1],

                    "s20": oh["s20"][-1] if oh["s20"][-1] is not None else (r["ohlc"].get("s20") or [None])[-1],
                    "s50": oh["s50"][-1] if oh["s50"][-1] is not None else (r["ohlc"].get("s50") or [None])[-1],
                    "s200": oh["s200"][-1] if oh["s200"][-1] is not None else (r["ohlc"].get("s200") or [None])[-1],
                    "m": oh["m"][-1], "sg": oh["sg"][-1], "mh": oh["mh"][-1],
                    "tb": (tb.get("tb") or [None])[-1],
                }
        except Exception:                        # noqa: BLE001
            _t = (nxt if nxt is not None else df0.index[-1])
            last = {"o": d_o, "h": d_h, "l": d_l, "c": p, "v": d_v,
                    "t": pd.Timestamp(_t).strftime("%m-%d")}

        ma = tech.get("ma") or {}
        ma50 = ma.get("MA50")
        out[tk] = {
            "score": round(float(score), 0) if score is not None else None,
            "grade": grade_of(score),
            "delta": round(live_delta, 1),
            "rsi": tech.get("rsi"),
            "patterns": pats,
            "last": last,
            "d_ma50": None if not ma50 or pd.isna(ma50) else round((p / float(ma50) - 1) * 100, 2),
        }

    return {
        "generated": hkt_now(),
        "ts": int(time.time()),
        "market": market,
        "asof": asof,
        "source": "live",
        "count": len(out),
        "miss": miss,
        "tickers": out,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="stockscope/data")
    ap.add_argument("--market", default="us")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    data_dir = Path(a.data)
    payload = build(data_dir, a.market)
    out = Path(a.out) if a.out else data_dir / "live_score.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
                   encoding="utf-8")
    kb = out.stat().st_size / 1024
    print(f"✅ {out}  {payload['count']} 隻（miss {payload['miss']}） {kb:.0f} KB")
    ex = next(iter(payload["tickers"].items()), None)
    if ex:
        tk, v = ex
        print(f"   例：{tk} 分 {v['score']} {v['grade']} · 形態 {len(v['patterns'])} 個 · "
              f"最後 bar {v['last']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
