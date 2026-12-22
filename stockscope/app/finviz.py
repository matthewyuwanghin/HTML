#!/usr/bin/env python3
"""從 Finviz 下載官方 K 線圖（含趨勢線 / SMA20-50-200 / 成交量），轉成 WebP。

點解要 server-side 抓？
    瀏覽器直接 hotlink finviz.com 會被 403（Referer 檢查 + 反爬），
    所以一定要喺 Python 抓落嚟、內嵌 base64 入 HTML。

點解用 WebP lossless？
    實測（466×219，8 隻樣本）：
        PNG  optimize       146 KB  → 448 隻 ≈ 8.0 MB
        JPEG q85            280 KB  → 448 隻 ≈ 15.3 MB（反而更大！線圖唔適合 JPEG）
        WebP lossless        77 KB  → 448 隻 ≈ 4.2 MB  ← 揀呢個
    而且 WebP lossless 解碼後同原圖 **像素完全一致**，冇任何質素損失。

Finviz 圖嘅內部幾何（用像素分析反推，8 隻股票完全一致）：
    plot 範圍      x = 33 + 5.0 * i   （i = 最後 80 根日 K 嘅第 i 根）
    月界格線位置   x = 73 / 178 / 288 / 388
    → MACD 面板要用同一條公式才會對齊
"""
from __future__ import annotations

import base64
import io
import time

FINVIZ_CHART = "https://finviz.com/chart.ashx"
_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

# 重試設定
_RETRY = 3
_TIMEOUT = 15


def _headers(ticker: str) -> dict:
    return {
        "User-Agent": _UA,
        "Accept": "image/avif,image/webp,image/png,image/*,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": f"https://finviz.com/quote.ashx?t={ticker}",
    }


def is_placeholder(png: bytes) -> bool:
    """Finviz 對唔支援嘅代號照回 HTTP 200，圖入面得「Chart not available」灰字。

    真圖有紅綠蠟燭（幾千粒高飽和像素）；佔位圖只有右上角 logo（約 126 粒）。
    """
    try:
        from PIL import Image, ImageChops

        r, g, b = Image.open(io.BytesIO(png)).convert("RGB").split()
        spread = ImageChops.subtract(
            ImageChops.lighter(ImageChops.lighter(r, g), b),
            ImageChops.darker(ImageChops.darker(r, g), b),
        )
        return sum(spread.histogram()[61:]) < 1000
    except Exception:
        return False


def fetch_png(ticker: str, session=None) -> bytes | None:
    """下載 Finviz 日線圖（原始 PNG bytes）。失敗回 None。

    chart.ashx 會 301 去 /chart?...，requests 會自動跟。
    """
    import requests

    params = {
        "t": ticker,
        "ty": "c",      # candle
        "ta": "1",      # 顯示技術指標（趨勢線喺入面）
        "p": "d",       # daily
        "s": "l",       # size large（實測 s= 係 no-op，全部 466×219）
    }
    own = session is None
    if own:
        session = requests.Session()

    try:
        for attempt in range(_RETRY):
            try:
                r = session.get(
                    FINVIZ_CHART, params=params,
                    headers=_headers(ticker), timeout=_TIMEOUT,
                )
                if r.status_code == 200 and r.content[:8] == b"\x89PNG\r\n\x1a\n":
                    # 佔位圖當冇圖（重試都一樣）→ 網頁會用自繪圖
                    return None if is_placeholder(r.content) else r.content
                if attempt < _RETRY - 1:
                    time.sleep(0.8 * (attempt + 1))
            except Exception:
                if attempt < _RETRY - 1:
                    time.sleep(0.8 * (attempt + 1))
        return None
    finally:
        if own:
            session.close()


def to_webp_b64(png: bytes, lossless: bool = True) -> str | None:
    """PNG → WebP base64（不含 data: 前綴）。"""
    try:
        from PIL import Image

        im = Image.open(io.BytesIO(png))
        if im.mode not in ("RGB", "RGBA"):
            im = im.convert("RGB")
        buf = io.BytesIO()
        im.save(buf, format="WEBP", lossless=lossless, quality=100, method=6)
        return base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        return None


def fetch_chart_b64(ticker: str, session=None) -> str | None:
    """一步到位：下載 + 轉 WebP base64。"""
    png = fetch_png(ticker, session=session)
    if not png:
        return None
    return to_webp_b64(png)


def fetch_many(tickers, *, workers: int = 8, progress=None) -> dict:
    """並行下載。回 {ticker: base64webo} 或 {ticker: None}。

    workers=8 時實測約 55 隻/秒（Finviz 那邊唔會擋）。
    448 隻 ≈ 10–40 秒。
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed

    out: dict = {}
    done = 0
    total = len(tickers)

    def work(t):
        import requests
        s = requests.Session()
        try:
            return t, fetch_chart_b64(t, session=s)
        finally:
            s.close()

    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(work, t): t for t in tickers}
        for f in as_completed(futs):
            t = futs[f]
            try:
                tk, val = f.result()
                out[tk] = val
            except Exception:
                out[t] = None
            done += 1
            if progress and (done % 20 == 0 or done == total):
                ok = sum(1 for v in out.values() if v)
                progress(done, total, ok)
    return out
