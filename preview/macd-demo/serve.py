#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MACD 負訊號 filter — DEMO server

用法：
    python3 preview/macd-demo/serve.py
    PORT=8111 python3 preview/macd-demo/serve.py

做啲乜（只喺記憶體改，唔會寫任何檔案）：
  1. 工具列加一個 chip：  MACD 負訊號 <今日隻數>    （data-f="macdneg"）
  2. filtered() 加一條分支：FILTER==='macdneg' → 只出 MACD 柱狀 < 0 嘅股票
  因為係原生 data-f chip，所以同其他 chip 一樣：單選、記住選擇、可以撳「全部」返去。

production 檔案零改動。
"""
import json
import mimetypes
import os
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PORT = int(os.environ.get('PORT', '8099'))

PAGES = {
    '/stockscope/':              ('stockscope/index.html',    'stockscope/data/latest.json',    '美股'),
    '/stockscope/index.html':    ('stockscope/index.html',    'stockscope/data/latest.json',    '美股'),
    '/stockscope-jp/':           ('stockscope-jp/index.html', 'stockscope-jp/data/latest.json', '日股'),
    '/stockscope-jp/index.html': ('stockscope-jp/index.html', 'stockscope-jp/data/latest.json', '日股'),
}
ALIAS = {'/stockscope': '/stockscope/', '/stockscope-jp': '/stockscope-jp/'}

A_CHIP = '<button class="chip" data-f="top15" title="「值得入手 · 優質」之中評分最高 15 隻">精選 15</button>'
A_BRANCH = "else if(FILTER==='top15')o=o.filter(r=>usWorth(r)&&usPremium(r)).sort((a,b)=>(+b.score)-(+a.score)).slice(0,15);\n"
NEW_BRANCH = ("else if(FILTER==='macdneg')o=o.filter(function(r){"
              "var mh=r.ohlc&&r.ohlc.mh;"
              "return !!mh&&mh.length&&mh[mh.length-1]!=null&&mh[mh.length-1]<0;});\n")

_cache = {}


def macd_counts(rel_json):
    """回傳 (負訊號數, 改善, 惡化, 總數)。柱狀 < 0 = 負訊號。"""
    try:
        with open(os.path.join(ROOT, rel_json), encoding='utf-8') as f:
            rows = [r for r in json.load(f)['rows'] if r.get('type') != 'index']
    except Exception:
        return None
    impr = bear = neg = 0
    for r in rows:
        mh = (r.get('ohlc') or {}).get('mh') or []
        if not mh or mh[-1] is None:
            continue
        cur = mh[-1]
        if cur >= 0:
            continue
        neg += 1
        prev = mh[-2] if len(mh) > 1 else None
        if prev is not None and cur > prev:
            impr += 1
        else:
            bear += 1
    return {'neg': neg, 'impr': impr, 'bear': bear, 'n': len(rows)}


def transform(rel, rel_json):
    path = os.path.join(ROOT, rel)
    st = os.stat(path)
    key = (rel, st.st_mtime_ns, st.st_size)
    if key in _cache:
        return _cache[key]

    with open(path, encoding='utf-8') as f:
        html = f.read()

    if html.count(A_CHIP) != 1 or html.count(A_BRANCH) != 1:
        raise RuntimeError('注入位置對唔上（%s）：chip=%d branch=%d'
                           % (rel, html.count(A_CHIP), html.count(A_BRANCH)))

    cnt = macd_counts(rel_json) or {'neg': 0}
    chip = ('<button class="chip" data-f="macdneg" '
            'title="只顯示 MACD 負訊號：MACD 線低於訊號線（柱狀 &lt; 0），'
            '包括「改善」同「惡化」。數字＝今日幾多隻">'
            'MACD 負訊號<b style="font-weight:800;opacity:.65;margin-left:5px">'
            '%d</b></button>' % cnt['neg'])

    html = html.replace(A_CHIP, A_CHIP + '\n        ' + chip, 1)
    html = html.replace(A_BRANCH, A_BRANCH + '  ' + NEW_BRANCH, 1)

    data = html.encode('utf-8')
    _cache[key] = data
    return data


LANDING = """<!doctype html><html lang="zh-HK"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>MACD 負訊號 filter · DEMO</title>
<style>
:root{{--bg:#f4f6fb;--card:#fff;--line:#e2e8f0;--text:#0f172a;--muted:#475569;--faint:#64748b;--blue:#3b6fd4}}
*{{box-sizing:border-box}}
body{{margin:0;padding:26px 18px 60px;background:var(--bg);color:var(--text);
font:14px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang HK","Noto Sans HK","Microsoft JhengHei",sans-serif}}
.wrap{{max-width:780px;margin:0 auto}}
h1{{font-size:21px;margin:0 0 4px}}
.sub{{color:var(--muted);font-size:12.5px;margin-bottom:20px}}
.tag{{display:inline-block;font-size:10px;font-weight:800;letter-spacing:.5px;padding:1px 6px;
border-radius:5px;background:rgba(91,141,239,.16);color:var(--blue);vertical-align:3px;margin-left:6px}}
.btns{{display:flex;gap:10px;flex-wrap:wrap;margin:0 0 18px}}
a.big{{flex:1 1 220px;text-decoration:none;background:var(--card);border:1px solid var(--line);
border-radius:12px;padding:14px 16px;color:var(--text);box-shadow:0 1px 3px rgba(15,23,42,.06);transition:.15s}}
a.big:hover{{border-color:#5b8def;box-shadow:0 6px 18px rgba(91,141,239,.18);transform:translateY(-1px)}}
a.big b{{display:block;font-size:16px}}
a.big span{{color:var(--muted);font-size:11.5px}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin-bottom:14px}}
.card h2{{font-size:13.5px;margin:0 0 8px}}
table{{width:100%;border-collapse:collapse;font-size:12.5px}}
th,td{{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line)}}
th{{color:var(--faint);font-weight:700;font-size:11px;letter-spacing:.4px}}
td.num{{font-weight:800;font-variant-numeric:tabular-nums}}
.neg{{color:#dc2626}} .muted{{color:var(--faint)}}
.note{{color:var(--faint);font-size:11.5px}}
ol{{margin:6px 0 0 18px;padding:0}} li{{margin:5px 0}}
code{{background:#eef2f8;padding:1px 5px;border-radius:5px;font-size:11.5px;font-weight:700}}
</style></head><body><div class="wrap">
<h1>MACD 負訊號 filter<span class="tag">DEMO</span></h1>
<div class="sub">只加一個 chip。撳落去就<b>只顯示</b> MACD 負訊號嘅股票，再撳「全部」返去。production 未改。</div>

<div class="btns">
  <a class="big" href="/stockscope/"><b>美股 StockScope →</b><span>今日 {us_neg} 隻負訊號 / 全站 {us_n}</span></a>
  <a class="big" href="/stockscope-jp/"><b>日股 StockScope JP →</b><span>今日 {jp_neg} 隻負訊號 / 全站 {jp_n}</span></a>
</div>

<div class="card"><h2>今日負訊號分佈（{date}）</h2>
<table><thead><tr><th></th><th>負訊號合計</th><th>其中：改善</th><th>其中：惡化</th><th>全站</th></tr></thead><tbody>
<tr><td><b>美股</b></td><td class="num neg">{us_neg}</td><td class="num">{us_impr}</td><td class="num">{us_bear}</td><td class="num muted">{us_n}</td></tr>
<tr><td><b>日股</b></td><td class="num neg">{jp_neg}</td><td class="num">{jp_impr}</td><td class="num">{jp_bear}</td><td class="num muted">{jp_n}</td></tr>
</tbody></table>
<p class="note" style="margin:8px 0 0">定義：MACD 線低於訊號線（柱狀 &lt; 0）。「改善」＝柱狀仍然負但回升；「惡化」＝負而且繼續跌。</p></div>

<div class="card"><h2>點用</h2>
<ol>
<li>入到去，工具列「精選 15」右邊多咗個 chip：<code>MACD 負訊號 83</code>（數字係今日隻數）。</li>
<li>撳一下 → 只出負訊號股票；再撳其他 chip（例如「全部」「值得入手」）就轉走。</li>
<li>同其他 view 一樣：可以轉表格／卡片、撳表頭排序（例如「距高位」排最負）。</li>
<li>選擇會記住，refresh 之後仍然停喺同一個 chip。</li>
</ol></div>

<p class="note">對照 production（冇加 chip）：<a href="/_prod/us">美股</a> · <a href="/_prod/jp">日股</a>　｜　
如果你其實想用「MACD 線 &lt; 0」而唔係「柱狀 &lt; 0」，話我知，一行就可以改。</p>
</div></body></html>"""


def landing():
    us = macd_counts('stockscope/data/latest.json') or {'neg': 0, 'impr': 0, 'bear': 0, 'n': 0}
    jp = macd_counts('stockscope-jp/data/latest.json') or {'neg': 0, 'impr': 0, 'bear': 0, 'n': 0}
    try:
        with open(os.path.join(ROOT, 'stockscope/data/latest.json'), encoding='utf-8') as f:
            date = json.load(f).get('generated', '')
    except Exception:
        date = ''
    v = {'date': date}
    for k, s in (('us', us), ('jp', jp)):
        for f in ('neg', 'impr', 'bear', 'n'):
            v['%s_%s' % (k, f)] = s.get(f, 0)
    return LANDING.format(**v).encode('utf-8')


class Handler(BaseHTTPRequestHandler):
    server_version = 'macd-demo'
    protocol_version = 'HTTP/1.1'

    def log_message(self, fmt, *args):
        if self.path == '/' or self.path.startswith('/stockscope'):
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
                self.send_response(302)
                self.send_header('Location', ALIAS[p])
                self.send_header('Content-Length', '0')
                self.end_headers()
                return
            if p in PAGES:
                rel, rel_json, _ = PAGES[p]
                return self._send(transform(rel, rel_json), 'text/html; charset=utf-8')
            if p == '/':
                return self._send(landing(), 'text/html; charset=utf-8')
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
    print('MACD 負訊號 demo → http://0.0.0.0:%d  (repo=%s)' % (PORT, ROOT), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
