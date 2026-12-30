#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MACD 正訊號篩選器 — DEMO server

用法：
    python3 preview/macd-demo/serve.py          # http://localhost:8099
    PORT=8111 python3 preview/macd-demo/serve.py

做啲乜：
  * 直接讀現成 build 好嘅 stockscope/index.html、stockscope-jp/index.html
  * 喺 **記憶體** 改三處（唔會寫入任何檔案）：
      1) filtered() 開頭  → 加 MACD 過濾
      2) draw()     開頭  → 記低顯示幾多隻
      3) </body> 前       → 注入 /_demo/macd.js（chip + 浮動面板）
  * 其餘所有檔案由 repo 根目錄直出（data/live.json 等照常運作）

production 檔案零改動。
"""
import json
import mimetypes
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))          # repo root
PORT = int(os.environ.get('PORT', '8099'))

PAGES = {
    '/stockscope/':            ('stockscope/index.html',    '美股'),
    '/stockscope/index.html':  ('stockscope/index.html',    '美股'),
    '/stockscope-jp/':         ('stockscope-jp/index.html', '日股'),
    '/stockscope-jp/index.html': ('stockscope-jp/index.html', '日股'),
}
ALIAS = {'/stockscope': '/stockscope/', '/stockscope-jp': '/stockscope-jp/'}

A_FILTER = "function filtered(){\n  let o=DATA.rows||[];"
P_FILTER = (
    A_FILTER +
    "\n  window.__DATA=DATA;"
    "\n  if(!Q&&window.__MACDF__&&window.__MACDF__!=='off')"
    "{o=o.filter(function(r){return window.__macdOk(r,window.__MACDF__)});}"
)
A_DRAW = "function draw(){\n  const rows=filtered();"
P_DRAW = (
    A_DRAW +
    "\n  window.__SHOWN__=rows.length;if(window.__macdPaint)window.__macdPaint();"
)

_cache = {}


def transform(rel):
    """讀 build 好嘅 HTML，改三處注入 demo（只喺記憶體）。"""
    path = os.path.join(ROOT, rel)
    st = os.stat(path)
    key = (rel, st.st_mtime_ns, st.st_size)
    if key in _cache:
        return _cache[key]

    with open(path, encoding='utf-8') as f:
        html = f.read()

    if html.count(A_FILTER) != 1 or html.count(A_DRAW) != 1 or html.count('</body>') != 1:
        raise RuntimeError('注入位置對唔上（%s）：filtered=%d draw=%d body=%d' % (
            rel, html.count(A_FILTER), html.count(A_DRAW), html.count('</body>')))

    html = html.replace(A_FILTER, P_FILTER, 1)
    html = html.replace(A_DRAW, P_DRAW, 1)
    html = html.replace(
        '</body>', '<script src="/_demo/macd.js"></script>\n</body>', 1)

    data = html.encode('utf-8')
    _cache[key] = data
    return data


def site_stats(rel_json):
    try:
        with open(os.path.join(ROOT, rel_json), encoding='utf-8') as f:
            rows = [r for r in json.load(f)['rows'] if r.get('type') != 'index']
    except Exception:
        return None
    c = {'bull': 0, 'cool': 0, 'impr': 0, 'bear': 0, 'na': 0}
    for r in rows:
        mh = (r.get('ohlc') or {}).get('mh') or []
        if len(mh) < 1 or mh[-1] is None:
            c['na'] += 1
            continue
        cur = mh[-1]
        prev = mh[-2] if len(mh) > 1 else None
        if cur > 0:
            c['bull' if (prev is None or cur >= prev) else 'cool'] += 1
        else:
            c['impr' if (prev is not None and cur > prev) else 'bear'] += 1
    n = len(rows)
    return {'n': n, 'c': c, 'strict': n - c['impr'] - c['bear'],
            'loose': n - c['bear']}


_bt_cache = {}


def backtest(rel_json):
    """用 latest.json 內置嘅 ~160 日 OHLC＋MACD 柱狀序列，計每個狀態嘅
    未來 5／10 日勝率同平均回報（重疊窗口，只作方向參考）。"""
    path = os.path.join(ROOT, rel_json)
    try:
        st = os.stat(path)
        key = (rel_json, st.st_mtime_ns, st.st_size)
        if key in _bt_cache:
            return _bt_cache[key]
        with open(path, encoding='utf-8') as f:
            rows = [r for r in json.load(f)['rows'] if r.get('type') != 'index']
    except Exception:
        return None

    names = ('bull', 'cool', 'impr', 'bear')
    agg = {k: [0, 0, 0.0, 0, 0, 0.0] for k in names}   # n, win5, sum5, win10, sum10
    n5 = w5 = s5 = n10 = w10 = s10 = 0

    for r in rows:
        o = r.get('ohlc') or {}
        c, mh = o.get('c'), o.get('mh')
        if not c or not mh or len(c) != len(mh):
            continue
        for i in range(2, len(c) - 10):
            cur, prev = mh[i], mh[i - 1]
            ci = c[i]
            if cur is None or prev is None or not ci:
                continue
            r5 = (c[i + 5] / ci - 1) * 100
            r10 = (c[i + 10] / ci - 1) * 100
            n5 += 1; s5 += r5
            if r5 > 0:
                w5 += 1
            n10 += 1; s10 += r10
            if r10 > 0:
                w10 += 1
            if cur > 0:
                k = 'bull' if cur >= prev else 'cool'
            else:
                k = 'impr' if cur > prev else 'bear'
            a = agg[k]
            a[0] += 1; a[2] += r5; a[3] += 1; a[5] += r10
            if r5 > 0:
                a[1] += 1
            if r10 > 0:
                a[4] += 1

    def pack(n, wa, sa, nb, wb, sb):
        return {'n': n,
                'win5': wa / n * 100 if n else 0, 'avg5': sa / n if n else 0,
                'win10': wb / nb * 100 if nb else 0, 'avg10': sb / nb if nb else 0}

    out = {k: pack(*agg[k]) for k in names}
    out['pos'] = pack(agg['bull'][0] + agg['cool'][0],
                      agg['bull'][1] + agg['cool'][1], agg['bull'][2] + agg['cool'][2],
                      agg['bull'][3] + agg['cool'][3], agg['bull'][4] + agg['cool'][4],
                      agg['bull'][5] + agg['cool'][5])
    out['neg'] = pack(agg['impr'][0] + agg['bear'][0],
                      agg['impr'][1] + agg['bear'][1], agg['impr'][2] + agg['bear'][2],
                      agg['impr'][3] + agg['bear'][3], agg['impr'][4] + agg['bear'][4],
                      agg['impr'][5] + agg['bear'][5])
    out['base'] = pack(n5, w5, s5, n10, w10, s10)
    _bt_cache[key] = out
    return out


def bt_rows(bt, base):
    if not bt:
        return '<tr><td colspan="6">數據不足</td></tr>'
    names = [('bull', '柱狀 &gt; 0 且擴張', 'pos'),
             ('cool', '柱狀 &gt; 0 但轉弱', ''),
             ('impr', '柱狀 &lt; 0 但改善', 'muted'),
             ('bear', '柱狀 &lt; 0 且惡化', 'neg')]
    rows = []
    for k, lbl, cls in names:
        d = bt[k]
        rows.append(
            '<tr><td class="%s">%s</td><td class="num">%s</td><td class="num">%.1f%%</td>'
            '<td class="num">%+.2f%%</td><td class="num">%.1f%%</td><td class="num">%+.2f%%</td></tr>'
            % (cls, lbl, '{:,}'.format(d['n']), d['win5'], d['avg5'], d['win10'], d['avg10']))
    for key, lbl in (('base', '全部（基準）'), ('pos', '合併：柱狀 &gt; 0'), ('neg', '合併：柱狀 &lt; 0')):
        d = bt[key]
        rows.append(
            '<tr style="background:#f8fafc"><td><b>%s</b></td><td class="num">%s</td>'
            '<td class="num">%.1f%%</td><td class="num">%+.2f%%</td>'
            '<td class="num">%.1f%%</td><td class="num">%+.2f%%</td></tr>'
            % (lbl, '{:,}'.format(d['n']), d['win5'], d['avg5'], d['win10'], d['avg10']))
    return '\n'.join(rows)


LANDING = """<!doctype html><html lang="zh-HK"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>MACD 正訊號篩選器 · DEMO</title>
<style>
:root{{--bg:#f4f6fb;--card:#fff;--line:#e2e8f0;--text:#0f172a;--muted:#475569;--faint:#64748b;--blue:#3b6fd4}}
*{{box-sizing:border-box}}
body{{margin:0;padding:26px 18px 60px;background:var(--bg);color:var(--text);
font:14px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang HK","Noto Sans HK","Microsoft JhengHei",sans-serif}}
.wrap{{max-width:820px;margin:0 auto}}
h1{{font-size:21px;margin:0 0 4px}}
.sub{{color:var(--muted);font-size:12.5px;margin-bottom:20px}}
.tag{{display:inline-block;font-size:10px;font-weight:800;letter-spacing:.5px;padding:1px 6px;
border-radius:5px;background:rgba(91,141,239,.16);color:var(--blue);vertical-align:3px;margin-left:6px}}
.btns{{display:flex;gap:10px;flex-wrap:wrap;margin:0 0 22px}}
a.big{{flex:1 1 220px;text-decoration:none;background:var(--card);border:1px solid var(--line);
border-radius:12px;padding:14px 16px;color:var(--text);box-shadow:0 1px 3px rgba(15,23,42,.06);transition:.15s}}
a.big:hover{{border-color:#5b8def;box-shadow:0 6px 18px rgba(91,141,239,.18);transform:translateY(-1px)}}
a.big b{{display:block;font-size:16px}}
a.big span{{color:var(--muted);font-size:11.5px}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin-bottom:14px}}
.card h2{{font-size:13.5px;margin:0 0 8px}}
table{{width:100%;border-collapse:collapse;font-size:12.5px}}
th,td{{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line)}}
th{{color:var(--faint);font-weight:700;font-size:11px;text-transform:uppercase;letter-spacing:.4px}}
td.num{{font-weight:800;font-variant-numeric:tabular-nums}}
.pos{{color:#16a34a}} .neg{{color:#dc2626}}
.note{{color:var(--faint);font-size:11.5px}}
ol{{margin:6px 0 0 18px;padding:0}} li{{margin:4px 0}}
code{{background:#eef2f8;padding:1px 5px;border-radius:5px;font-size:11.5px}}
.warn{{border-left:3px solid #f59e0b;background:#fffbeb;border-radius:8px;padding:10px 12px;font-size:12px}}
</style></head><body><div class="wrap">
<h1>MACD 正訊號篩選器<span class="tag">DEMO</span></h1>
<div class="sub">唔係 production。呢個 server 只係喺記憶體改咗 build 好嘅 HTML，repo 檔案完全冇動。</div>

<div class="btns">
  <a class="big" href="/stockscope/"><b>美股 StockScope →</b><span>{us_n} 隻 · 嚴格剩 {us_strict} 隻</span></a>
  <a class="big" href="/stockscope-jp/"><b>日股 StockScope JP →</b><span>{jp_n} 隻 · 嚴格剩 {jp_strict} 隻</span></a>
</div>

<div class="card"><h2>今日實際數字（{date} 收市）</h2>
<table><thead><tr><th>MACD 柱狀狀態</th><th>意思</th><th>美股</th><th>日股</th></tr></thead><tbody>
<tr><td>強 <span class="pos">bullish</span></td><td>柱狀 &gt; 0 而且擴張</td><td class="num">{us_bull}</td><td class="num">{jp_bull}</td></tr>
<tr><td>轉弱 <span class="muted">cooling</span></td><td>柱狀 &gt; 0 但開始收窄</td><td class="num">{us_cool}</td><td class="num">{jp_cool}</td></tr>
<tr><td>改善 <span class="muted">improving</span></td><td>柱狀 &lt; 0 但回升</td><td class="num">{us_impr}</td><td class="num">{jp_impr}</td></tr>
<tr><td>惡化 <span class="neg">bearish</span></td><td>柱狀 &lt; 0 而且繼續跌</td><td class="num">{us_bear}</td><td class="num">{jp_bear}</td></tr>
<tr><td colspan="2"><b>嚴格</b>（只留柱狀 &gt; 0）後剩</td><td class="num">{us_strict}</td><td class="num">{jp_strict}</td></tr>
<tr><td colspan="2"><b>寬鬆</b>（只剔 &lt; 0 且惡化）後剩</td><td class="num">{us_loose}</td><td class="num">{jp_loose}</td></tr>
</tbody></table></div>

<div class="card"><h2>老實講：自己回測（重疊窗口，方向參考）</h2>
<p class="note" style="margin:0 0 4px"><b>美股</b></p>
<table><thead><tr><th>MACD 柱狀狀態</th><th>樣本</th><th>5 日勝率</th><th>5 日平均</th><th>10 日勝率</th><th>10 日平均</th></tr></thead><tbody>
{bt_us}
</tbody></table>
<p class="note" style="margin:12px 0 4px"><b>日股</b></p>
<table><thead><tr><th>MACD 柱狀狀態</th><th>樣本</th><th>5 日勝率</th><th>5 日平均</th><th>10 日勝率</th><th>10 日平均</th></tr></thead><tbody>
{bt_jp}
</tbody></table>
<p class="note" style="margin:10px 0 0">數據：latest.json 內置 ~160 日 OHLC（美股 441 隻、日股 193 隻），每日每個狀態計未來 5／10 日回報。窗口重疊、未扣交易成本，只可以當方向參考。</p></div>

<div class="card"><h2>點用</h2>
<ol>
<li>入去之後，工具列多咗一個 chip：<code>MACD 篩選</code>（喺「精選 15」隔籬）。</li>
<li>左下角有個面板，可以揀 <b>關閉 / 嚴格 / 寬鬆</b>，即時見剩幾多隻。</li>
<li>chip 可以同其他 chip <b>疊加</b>：試下「值得入手」＋「MACD 正訊號」。</li>
<li>選擇會記住（localStorage），轉 view／排序／搜尋都仍然生效。</li>
</ol></div>

<div class="warn"><b>老實提示：</b>網站自己嘅 event study（05-11 → 12-10，基準 5 日勝率 44.9%）顯示
<code>macd_dn</code> 反而好過 <code>macd_up</code>（5 日 47.8% vs 42.8%，10 日 49.4% vs 40.8%）。
即係「濾走 MACD 負」未必提升回報 —— demo 睇完觀感，建議再做一次針對呢個 filter 嘅回測才決定上唔上 production。</div>

<p class="note" style="margin-top:18px">對照 production：<a href="/_prod/us">stockscope</a> · <a href="/_prod/jp">stockscope-jp</a>（同一份 HTML，冇注入 demo）</p>
</div></body></html>"""


def landing():
    us = site_stats('stockscope/data/latest.json') or {'n': 0, 'c': {}, 'strict': 0, 'loose': 0}
    jp = site_stats('stockscope-jp/data/latest.json') or {'n': 0, 'c': {}, 'strict': 0, 'loose': 0}
    try:
        with open(os.path.join(ROOT, 'stockscope/data/latest.json'), encoding='utf-8') as f:
            date = json.load(f).get('generated', '')
    except Exception:
        date = ''
    v = {
        'us_n': us['n'], 'us_strict': us['strict'], 'us_loose': us['loose'],
        'jp_n': jp['n'], 'jp_strict': jp['strict'], 'jp_loose': jp['loose'], 'date': date,
    }
    v['bt_us'] = bt_rows(backtest('stockscope/data/latest.json'), None)
    v['bt_jp'] = bt_rows(backtest('stockscope-jp/data/latest.json'), None)
    for k, s in (('us', us), ('jp', jp)):
        for st in ('bull', 'cool', 'impr', 'bear'):
            v['%s_%s' % (k, st)] = (s.get('c') or {}).get(st, 0)
    return LANDING.format(**v).encode('utf-8')


class Handler(BaseHTTPRequestHandler):
    server_version = 'macd-demo'
    protocol_version = 'HTTP/1.1'

    def log_message(self, fmt, *args):
        if '/_demo/' in self.path or self.path in ('/', ) or self.path.startswith('/stockscope'):
            sys.stderr.write('  %s\n' % (fmt % args))

    def _send(self, body, ctype, code=200):
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store, max-age=0')
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(body)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        p = unquote(urlparse(self.path).path)
        try:
            if p in ALIAS:
                body = b''
                self.send_response(302)
                self.send_header('Location', ALIAS[p])
                self.send_header('Content-Length', '0')
                self.end_headers()
                return
            if p in PAGES:
                rel, _ = PAGES[p]
                return self._send(transform(rel), 'text/html; charset=utf-8')
            if p == '/':
                return self._send(landing(), 'text/html; charset=utf-8')
            if p == '/_demo/macd.js':
                with open(os.path.join(HERE, 'macd.js'), 'rb') as f:
                    return self._send(f.read(), 'application/javascript; charset=utf-8')
            if p in ('/_prod/us', '/_prod/jp'):
                rel = 'stockscope/index.html' if p.endswith('us') else 'stockscope-jp/index.html'
                with open(os.path.join(ROOT, rel), 'rb') as f:
                    return self._send(f.read(), 'text/html; charset=utf-8')
            return self._static(p)
        except Exception as e:                       # noqa: BLE001
            self._send(('demo server error: %s' % e).encode('utf-8'),
                       'text/plain; charset=utf-8', 500)

    def _static(self, p):
        ap = os.path.normpath(os.path.join(ROOT, p.lstrip('/')))
        if not ap.startswith(ROOT + os.sep) or not os.path.isfile(ap):
            return self._send(b'404', 'text/plain; charset=utf-8', 404)
        ctype = mimetypes.guess_type(ap)[0] or 'application/octet-stream'
        if ctype.startswith('text/') or ctype in ('application/javascript', 'application/json'):
            ctype += '; charset=utf-8'
        with open(ap, 'rb') as f:
            return self._send(f.read(), ctype)


if __name__ == '__main__':
    srv = ThreadingHTTPServer(('0.0.0.0', PORT), Handler)
    print('MACD demo → http://0.0.0.0:%d  (repo=%s)' % (PORT, ROOT), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
