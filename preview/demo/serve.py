#!/usr/bin/env python3
"""DEMO server — 把六個改動方案注入現有 index.html 之後 serve，唔改動任何原始檔。

用法：
    python3 preview/demo/serve.py            # 預設 http://0.0.0.0:8811
    PORT=9000 python3 preview/demo/serve.py

原理：
    - 開機時讀 stockscope/index.html（10MB），喺 </body> 前注入
      window.__DEMOCALIB__ + <script src="/demo.js">
    - 所有請求都由 stockscope/ 目錄提供（所以 data/live.json 等相對路徑照樣 work）
    - 只存在記憶體，唔會寫任何檔案入 repo
"""
import os
import sys
import json
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
SITE = os.path.join(ROOT, 'stockscope')
DEMO = os.path.abspath(os.path.dirname(__file__))
PORT = int(os.environ.get('PORT', '8811'))

CALIB = {
    "window": "2026-08-05 → 12-05",
    "samples": 35109,
    "bands": {
        "premium": {"n": 136, "win5": 54.0, "win20": 45.0, "ex20": 4.84, "dip5": 69},
        "worth":   {"n": 244, "win5": 50.0, "win20": 37.3, "ex20": 1.91, "dip5": 69},
        "batch":   {"n": 5005, "win5": 44.4, "win20": 36.1, "ex20": 0.51, "dip5": 71},
        "hot":     {"n": 315, "win5": 37.8, "win20": 30.2, "ex20": -8.23, "dip5": 82},
    },
}

_patched = None


def patched_html() -> bytes:
    global _patched
    if _patched is not None:
        return _patched
    with open(os.path.join(SITE, 'index.html'), 'rb') as f:
        raw = f.read()
    inject = (
        b'<script>window.__DEMOCALIB__=' + json.dumps(CALIB, ensure_ascii=False).encode() + b';</script>'
        b'<script src="/demo.js"></script>'
        b'<script>/* demo marker */window.__DEMO_ON__=true;</script>'
    )
    idx = raw.rfind(b'</body>')
    if idx < 0:
        raise SystemExit('index.html 冇 </body>')
    _patched = raw[:idx] + inject + raw[idx:]
    return _patched


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=SITE, **kw)

    def log_message(self, fmt, *args):
        if '/demo.js' in (self.path or '') or self.path in ('/', '/index.html'):
            sys.stderr.write("demo: %s\n" % (self.path,))

    def do_GET(self):
        p = (self.path or '/').split('?')[0]
        if p in ('/', '/index.html'):
            body = patched_html()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(body)
            return
        if p == '/demo.js':
            with open(os.path.join(DEMO, 'demo.js'), 'rb') as f:
                body = f.read()
            self.send_response(200)
            self.send_header('Content-Type', 'application/javascript; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(body)
            return
        if p == '/calibration.json':
            body = json.dumps(CALIB, ensure_ascii=False, indent=1).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        return super().do_GET()


if __name__ == '__main__':
    if not os.path.exists(os.path.join(SITE, 'index.html')):
        raise SystemExit('搵唔到 stockscope/index.html')
    srv = ThreadingHTTPServer(('0.0.0.0', PORT), Handler)
    print(f'DEMO ready on http://0.0.0.0:{PORT}  (site root: {SITE})', flush=True)
    srv.serve_forever()
