"""Locally rendered, Finviz-style daily charts for Japanese tickers.

Finviz's chart endpoint does not reliably support `.T` symbols.  The StockScope
front-end expects a 466x219 display-size WebP at `data/charts/{TICKER}.webp`;
we render at 2x (932x438) so retina/phone screens stay sharp, and the browser
scales it down to the card size.  Drawn from the OHLC arrays already computed
by export_daily_jp.py.
"""
from __future__ import annotations

from io import BytesIO

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _arr(values, n_show: int) -> np.ndarray:
    a = np.asarray(values, dtype=float)
    a = a[-n_show:] if len(a) >= n_show else a
    return a


def _month_label(mmdd: str) -> str:
    try:
        mm = int(str(mmdd).split("-")[0])
        return MONTHS[mm - 1] if 1 <= mm <= 12 else str(mmdd)
    except Exception:
        return str(mmdd)


def _fmt_price(v: float) -> str:
    try:
        return f"{v:,.0f}" if abs(v) >= 100 else f"{v:.2f}"
    except Exception:
        return str(v)


def _fmt_vol(v: float) -> str:
    if v >= 1e9:
        return f"{v/1e9:.1f}B"
    if v >= 1e6:
        return f"{v/1e6:.0f}M"
    if v >= 1e3:
        return f"{v/1e3:.0f}K"
    return f"{v:.0f}"


def render_chart_webp(ticker: str, ohlc: dict) -> bytes | None:
    """Return a 932x438 (2x) lossless WebP chart, or None when data is unusable."""
    try:
        if not ohlc:
            return None
        c_all = np.asarray(ohlc.get("c") or [], dtype=float)
        if c_all.size < 30:
            return None
        n_show = min(90, c_all.size)

        o = _arr(ohlc.get("o"), n_show)
        h = _arr(ohlc.get("h"), n_show)
        l = _arr(ohlc.get("l"), n_show)
        c = _arr(ohlc.get("c"), n_show)
        v = _arr(ohlc.get("v"), n_show)
        s20 = _arr(ohlc.get("s20"), n_show)
        s50 = _arr(ohlc.get("s50"), n_show)
        s200 = _arr(ohlc.get("s200"), n_show)
        dates = list(ohlc.get("t") or [])[-n_show:]

        x = np.arange(n_show)
        up = c >= o
        candle_colors = np.where(up, "#159c3a", "#d62728")
        volume_colors = np.where(up, "#a9dfbf", "#f5b7b1")

        fig = plt.figure(figsize=(9.32, 4.38), dpi=100, facecolor="white")
        ax = fig.add_axes([0.055, 0.245, 0.855, 0.685])
        ax_v = fig.add_axes([0.055, 0.075, 0.855, 0.15], sharex=ax)
        ax.set_facecolor("white")
        ax_v.set_facecolor("white")

        price_parts = [l, h, s20, s50, s200]
        finite_parts = [p[np.isfinite(p)] for p in price_parts if np.isfinite(p).any()]
        all_prices = np.concatenate(finite_parts) if finite_parts else c
        y_min, y_max = float(np.nanmin(all_prices)), float(np.nanmax(all_prices))
        pad = max((y_max - y_min) * 0.08, y_max * 0.005, 0.01)
        ax.set_ylim(y_min - pad, y_max + pad)
        ax.set_xlim(-1, n_show)

        ax.set_axisbelow(True)
        ax.grid(True, color="#d9dde3", linewidth=0.45, alpha=0.9)
        ax.yaxis.tick_right()
        ax.tick_params(axis="y", labelsize=10, colors="#666", pad=4)
        ax.tick_params(axis="x", labelbottom=False, length=0)
        ax.yaxis.set_major_formatter(lambda v, pos: _fmt_price(v))
        ax.spines["top"].set_visible(False)
        ax.spines["left"].set_visible(False)
        ax.spines["right"].set_color("#d9dde3")
        ax.spines["bottom"].set_color("#d9dde3")

        ax.vlines(x, l, h, color=candle_colors, linewidth=1.1, zorder=2)
        body = np.maximum(np.abs(c - o), (y_max - y_min) * 0.0025)
        ax.bar(x, body, bottom=np.minimum(o, c), width=0.62,
               color=candle_colors, edgecolor=candle_colors,
               linewidth=0.5, zorder=3)

        ax.plot(x, s20, color="#8e44ad", linewidth=1.5, zorder=4)
        ax.plot(x, s50, color="#e67e22", linewidth=1.5, zorder=4)
        ax.plot(x, s200, color="#2980b9", linewidth=1.5, zorder=4)

        if n_show >= 10 and np.isfinite(c).all():
            trend = np.polyval(np.polyfit(x, c, 1), x)
            spread = float(np.percentile(np.abs(c - trend), 88))
            ax.plot(x, trend, color="#3b82f6", linewidth=0.7, alpha=0.85, zorder=4)
            ax.plot(x, trend + spread, color="#9b59b6", linewidth=0.55, alpha=0.7, zorder=4)
            ax.plot(x, trend - spread, color="#9b59b6", linewidth=0.55, alpha=0.7, zorder=4)

        last = float(c[-1])
        prev = float(c[-2]) if len(c) > 1 else last
        change = last - prev
        pct = (change / prev * 100) if prev else 0.0
        change_color = "#159c3a" if change >= 0 else "#d62728"
        date_text = _month_label(dates[-1]) + " " + str(dates[-1]).split("-")[-1] if dates else ""

        ax.text(0.01, 1.03, ticker.upper(), transform=ax.transAxes,
                fontsize=14, fontweight="bold", color="#333", va="bottom")
        ax.text(0.20, 1.03, date_text, transform=ax.transAxes,
                fontsize=12, color="#666", va="bottom")
        ax.text(0.99, 1.03, f"{change:+,.0f} ({pct:+.2f}%)",
                transform=ax.transAxes, fontsize=11.5, color=change_color,
                ha="right", va="bottom")

        label_y = 0.965
        for label, series, color in [
            ("SMA 20", s20, "#8e44ad"),
            ("SMA 50", s50, "#e67e22"),
            ("SMA 200", s200, "#2980b9"),
        ]:
            value = series[-1] if series.size and np.isfinite(series[-1]) else float("nan")
            text = _fmt_price(value) if np.isfinite(value) else "n/a"
            ax.text(0.01, label_y, f"{label} : {text}", transform=ax.transAxes,
                    fontsize=10.5, color=color, va="top",
                    bbox=dict(facecolor="white", alpha=0.65, edgecolor="none", pad=1.5))
            label_y -= 0.085

        ax.text(1.008, last, _fmt_price(last), transform=ax.get_yaxis_transform(),
                fontsize=12, color="#111", ha="left", va="center", clip_on=False,
                bbox=dict(facecolor="#f4d03f", edgecolor="#d4ac0d",
                          boxstyle="square,pad=0.12", linewidth=0.4))

        v_finite = v[np.isfinite(v)]
        v_max = float(np.nanmax(v_finite)) if v_finite.size else 0.0
        ax_v.set_ylim(0, v_max * 1.15 if v_max > 0 else 1)
        ax_v.set_xlim(-1, n_show)
        ax_v.set_axisbelow(True)
        ax_v.grid(True, axis="y", color="#e5e7eb", linewidth=0.4)
        ax_v.bar(x, v, width=0.62, color=volume_colors, edgecolor="none", zorder=3)
        ax_v.tick_params(axis="y", labelleft=False, length=0)
        ax_v.tick_params(axis="x", labelsize=11, colors="#666", length=0, pad=4)
        for side in ("top", "right", "left"):
            ax_v.spines[side].set_visible(False)
        ax_v.spines["bottom"].set_color("#d9dde3")
        ax_v.text(0.01, 0.85, "VOL", transform=ax_v.transAxes,
                  fontsize=10, color="#777", va="top")
        _vtop = v_max * 1.15 if v_max > 0 else 1.0
        for frac in (0.33, 0.66, 0.95):
            ax_v.text(-0.01, frac, _fmt_vol(_vtop * frac), transform=ax_v.transAxes,
                      fontsize=9.5, color="#888", ha="right", va="center")

        ticks, labels, seen_months = [], [], set()
        for i, d in enumerate(dates):
            mon = _month_label(d)
            if mon not in seen_months:
                ticks.append(i)
                labels.append(mon)
                seen_months.add(mon)
        # 最後一支 bar 嘅月份（如果之前未出現過）由上面邏輯涵蓋；確保唔好太密
        ax_v.set_xticks(ticks)
        ax_v.set_xticklabels(labels)

        buf = BytesIO()
        fig.savefig(buf, format="png", facecolor="white", dpi=100)
        plt.close(fig)
        buf.seek(0)
        im = Image.open(buf).convert("RGB")
        out = BytesIO()
        im.save(out, format="WEBP", lossless=True, quality=100, method=6)
        return out.getvalue()
    except Exception as exc:  # noqa: BLE001
        print(f"  ⚠️ local chart failed for {ticker}: {exc}")
        try:
            plt.close("all")
        except Exception:
            pass
        return None
