#!/usr/bin/env python3
"""補充訊號回測（面板用）。

用 latest.json 嘅 160 日 OHLC 同 mpf.json 嘅 80 日 NAV 序列，回測
app/backtest 未覆蓋嘅訊號：RSI 極值入場、MA50 交叉、MACD 交叉、
突破/跌穿 60 日新高低、OBV 量價背離。
輸出 data/signals_stats.json，畀 build_page 嵌入做 window.__SIGSTATS__，
面板會顯示「歷史10日勝率 x%（n=..）」並按相對 baseline 嘅 lift 微調候選權重。

事件定義刻意同面板 JS 嘅偵測邏輯一致（尤其 OBV 背離嘅窗口），
每個訊號同股票有冷卻期避免重疊事件灌水。
"""
import json
import pathlib
import time

HERE = pathlib.Path(__file__).parent
DATA = HERE / "data"


def _rsi_series(c, period=14):
    n = len(c)
    out = [None] * n
    if n <= period:
        return out
    g = l = 0.0
    for i in range(1, period + 1):
        d = c[i] - c[i - 1]
        g += max(d, 0)
        l += max(-d, 0)
    g /= period
    l /= period
    out[period] = 100.0 if l == 0 else 100 - 100 / (1 + g / l)
    for i in range(period + 1, n):
        d = c[i] - c[i - 1]
        g = (g * (period - 1) + max(d, 0)) / period
        l = (l * (period - 1) + max(-d, 0)) / period
        out[i] = 100.0 if l == 0 else 100 - 100 / (1 + g / l)
    return out


def _obv_series(c, v):
    out = []
    s = 0.0
    for i in range(len(c)):
        if i > 0:
            d = c[i] - c[i - 1]
            s += (1 if d > 0 else -1 if d < 0 else 0) * (v[i] or 0)
        out.append(s)
    return out


def _obv_div_at(h, l, obv, t):
    """同面板 JS usObvDivergence 一字不差嘅窗口邏輯（t = 當日 bar index）。"""
    n = t + 1
    if n < 70:
        return None
    start = n - 60

    def _hv(i):
        return h[i] if h[i] is not None else -1e18

    def _lv(i):
        return l[i] if l[i] is not None else 1e18

    hi = max(range(start, n), key=_hv)
    lo = min(range(start, n), key=_lv)

    def prev_ext(idx, is_hi):
        a = max(0, idx - 45)
        b = idx - 6
        if b < a:
            return -1
        return max(range(a, b + 1), key=_hv) if is_hi else min(range(a, b + 1), key=_lv)

    if hi >= n - 6:
        ph = prev_ext(hi, True)
        if ph >= 0 and h[hi] is not None and h[ph] is not None \
                and h[hi] >= h[ph] * 0.995 and obv[hi] < obv[ph]:
            return 'bear'
    if lo >= n - 6:
        pl = prev_ext(lo, False)
        if pl >= 0 and l[lo] is not None and l[pl] is not None \
                and l[lo] <= l[pl] * 1.005 and obv[lo] > obv[pl]:
            return 'bull'
    return None


def _fwd(c, t):
    out = {}
    for hh in (5, 10):
        out[hh] = (c[t + hh] / c[t] - 1) * 100 if t + hh < len(c) and c[t] else None
    return out


SIGNAL_NAMES = ['macd_up', 'macd_dn', 'ma50_up', 'ma50_dn', 'rsi_hi', 'rsi_lo',
                'breakout60', 'breakdown60', 'obv_bear', 'obv_bull']


def _collect(c, h, l, v, m, sg, s50):
    n = len(c)
    rsi = _rsi_series(c)
    obv = _obv_series(c, v) if v else None
    ev = {k: [] for k in SIGNAL_NAMES}
    base = []
    last = {}

    def fire(name, t, cd):
        if name in last and t - last[name] < cd:
            return
        f = _fwd(c, t)
        if f[10] is None:
            return
        ev[name].append(f)
        last[name] = t

    for t in range(1, n):
        if t >= 20 and _fwd(c, t)[10] is not None:
            base.append(_fwd(c, t))
        if m and sg and m[t] is not None and sg[t] is not None \
                and m[t - 1] is not None and sg[t - 1] is not None:
            if m[t - 1] < sg[t - 1] and m[t] >= sg[t]:
                fire('macd_up', t, 10)
            elif m[t - 1] >= sg[t - 1] and m[t] < sg[t]:
                fire('macd_dn', t, 10)
        if s50 and s50[t] is not None and s50[t - 1] is not None:
            if c[t - 1] < s50[t - 1] and c[t] >= s50[t]:
                fire('ma50_up', t, 10)
            elif c[t - 1] >= s50[t - 1] and c[t] < s50[t]:
                fire('ma50_dn', t, 10)
        if rsi[t] is not None and rsi[t - 1] is not None:
            if rsi[t] >= 75 and rsi[t - 1] < 75:
                fire('rsi_hi', t, 10)
            if rsi[t] <= 30 and rsi[t - 1] > 30:
                fire('rsi_lo', t, 10)
        if t >= 60:
            prior = c[t - 60:t]
            if c[t] is not None and max(prior) is not None and c[t] > max(prior):
                fire('breakout60', t, 10)
            if c[t] is not None and min(prior) is not None and c[t] < min(prior):
                fire('breakdown60', t, 10)
        if obv:
            d = _obv_div_at(h, l, obv, t)
            if d == 'bear':
                fire('obv_bear', t, 15)
            elif d == 'bull':
                fire('obv_bull', t, 15)
    return ev, base


def _summarize(fwds):
    def _win(hh):
        vals = [f[hh] for f in fwds if f[hh] is not None]
        if not vals:
            return None, 0
        return round(sum(1 for x in vals if x > 0) / len(vals) * 100, 1), len(vals)

    w5, n5 = _win(5)
    w10, n10 = _win(10)
    v10 = sorted(f[10] for f in fwds if f[10] is not None)
    med10 = round(v10[len(v10) // 2], 2) if v10 else None
    avg10 = round(sum(v10) / len(v10), 2) if v10 else None
    return {'win5': w5, 'win10': w10, 'n10': n10, 'n5': n5, 'med10': med10, 'avg10': avg10}


def _run(series_list):
    agg = {k: [] for k in SIGNAL_NAMES}
    base_all = []
    bars = 0
    for c, h, l, v, m, sg, s50 in series_list:
        if not c or len(c) < 70:
            continue
        bars = max(bars, len(c))
        ev, base = _collect(c, h, l, v, m, sg, s50)
        for k in SIGNAL_NAMES:
            agg[k].extend(ev[k])
        base_all.extend(base)
    b = _summarize(base_all)
    out = {
        'bars': bars,
        'baseline': {'win5': b['win5'], 'win10': b['win10'], 'n': b['n10']},
        'signals': {},
    }
    for k in SIGNAL_NAMES:
        s = _summarize(agg[k])
        if s['n10'] > 0:
            out['signals'][k] = s
    return out


def main():
    us_series = []
    latest = json.loads((DATA / 'latest.json').read_text(encoding='utf-8'))
    for r in latest.get('rows', []):
        o = r.get('ohlc') or {}
        c = o.get('c') or []
        if len(c) >= 70:
            us_series.append((c, o.get('h') or c, o.get('l') or c, o.get('v'),
                              o.get('m'), o.get('sg'), o.get('s50')))
    mpf_series = []
    mpf_path = DATA / 'mpf.json'
    if mpf_path.exists():
        for f in json.loads(mpf_path.read_text(encoding='utf-8')).get('funds', []):
            t = f.get('tech') or {}
            c = t.get('c') or []
            if len(c) >= 70:
                mpf_series.append((c, c, c, None, t.get('m'), t.get('sg'), t.get('s50')))

    stats = {
        'generated': time.strftime('%Y-%m-%d %H:%M HKT', time.gmtime(time.time() + 8 * 3600)),
        'method': '事件後5/10日收升%（win），冷卻期10-15bar；US=160日OHLC，MPF=80日NAV',
        'us': _run(us_series),
        'mpf': _run(mpf_series),
    }
    # 樣本期間（AI 面板要講明勝率只係用幾多數據計）
    days = max((r['ohlc'].get('t') or [] for r in latest.get('rows', [])
                if r.get('type') != 'crypto' and r.get('ohlc')), key=len, default=[])
    if len(days) > 11:
        stats['us']['window'] = [days[1], days[-11]]
    (DATA / 'signals_stats.json').write_text(
        json.dumps(stats, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')

    for scope in ('us', 'mpf'):
        s = stats[scope]
        print(f"[{scope}] bars={s['bars']} baseline win10={s['baseline']['win10']}% (n={s['baseline']['n']})")
        for k, v in s['signals'].items():
            print(f"  {k:12s} n10={v['n10']:6d} win5={v['win5']} win10={v['win10']} med10={v['med10']} avg10={v['avg10']}")
    print('✅ signals_stats.json 已寫入')


if __name__ == '__main__':
    main()
