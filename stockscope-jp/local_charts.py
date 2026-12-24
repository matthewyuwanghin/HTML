"""Finviz 式日線圖（本地畫）—— 美股 / 日股共用。

為何要自己畫（唔用 Finviz 官方圖）
----------------------------------
Finviz 個 chart endpoint 係「即時」嘅：盤前／開市跑就會多一支未完成嘅今日蠟燭，
但評分、形態、價位全部係「上一個收市日」嘅數據 → 圖同數字唔同歲。
本地畫就永遠同 `latest.json` 同一支 K 線、同一個 `asof`，唔會再有時差。

另外本地畫可以順手畫埋**形態線**（三角形／楔形／通道／雙底／頭肩／水平支持阻力），
Finviz 圖做唔到。

輸出：932x438（2x 4K-友善）lossless WebP，前端喺 `data/charts/{TICKER}.webp` 直接攞。
"""
from __future__ import annotations

from io import BytesIO

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

# 邊啲形態值得喺圖上畫線（關鍵字比對，唔分大小寫）
LINEAR_PAT = ("triangle", "wedge", "channel", "flag", "pennant", "rectangle",
              "ascending", "descending", "symmetrical")
LEVEL_PAT = ("support", "resistance", "s/r", "consolidation", "range", "breakout")
DOUBLE_PAT = ("double bottom", "double top")
HS_PAT = ("head and shoulders", "inverse head")

C_UP, C_DN = "#159c3a", "#d62728"
C_TL = "#2563eb"      # 趨勢線（藍）
C_CH = "#7c3aed"      # 通道／平行線（紫）
C_SUP = "#0e9f6e"     # 支持（綠）
C_RES = "#e11d48"     # 阻力（紅）
C_NECK = "#f59e0b"    # 頸線（橙）


def _arr(values, n_show: int) -> np.ndarray:
    a = np.asarray(values if values is not None else [], dtype=float)
    return a[-n_show:] if a.size >= n_show else a


def _month_label(mmdd: str) -> str:
    try:
        mm = int(str(mmdd).split("-")[0])
        return MONTHS[mm - 1] if 1 <= mm <= 12 else str(mmdd)
    except Exception:  # noqa: BLE001
        return str(mmdd)


def _fmt_price(v: float) -> str:
    try:
        return f"{v:,.0f}" if abs(v) >= 100 else f"{v:.2f}"
    except Exception:  # noqa: BLE001
        return str(v)


def _fmt_vol(v: float) -> str:
    if v >= 1e9:
        return f"{v / 1e9:.1f}B"
    if v >= 1e6:
        return f"{v / 1e6:.0f}M"
    if v >= 1e3:
        return f"{v / 1e3:.0f}K"
    return f"{v:.0f}"


# ── 形態幾何 ──────────────────────────────────────────────────────────
def _pivots(h: np.ndarray, l: np.ndarray, k: int = 3):
    """簡單 fractal 高低點（唔用 scipy）。回傳 (high idx list, low idx list)。"""
    n = len(h)
    ph, pl = [], []
    for i in range(k, n - k):
        if h[i] == np.max(h[i - k:i + k + 1]):
            ph.append(i)
        if l[i] == np.min(l[i - k:i + k + 1]):
            pl.append(i)
    return ph, pl


def _fit(xs, ys):
    if len(xs) < 2:
        return None
    try:
        s, b = np.polyfit(np.asarray(xs, float), np.asarray(ys, float), 1)
        return float(s), float(b)
    except Exception:  # noqa: BLE001
        return None


def _patterns_drawn(patterns) -> tuple[list[str], bool, bool, bool, bool]:
    """分類形態：要畫趨勢線？水平線？雙底頂？頭肩？"""
    names = [str(p) for p in (patterns or [])]
    low = [p.lower() for p in names]
    lin = [p for p, q in zip(names, low) if any(k in q for k in LINEAR_PAT)]
    lev = [p for p, q in zip(names, low) if any(k in q for k in LEVEL_PAT)]
    dbl = [p for p, q in zip(names, low) if any(k in q for k in DOUBLE_PAT)]
    hs = [p for p, q in zip(names, low) if any(k in q for k in HS_PAT)]
    return lin, bool(lev), bool(dbl), bool(hs), False


def render_chart_webp(ticker: str, ohlc: dict, row: dict | None = None,
                      asof: str | None = None) -> bytes | None:
    """畫一張 932x438 lossless WebP；數據唔夠就回傳 None。"""
    try:
        if not ohlc:
            return None
        c_all = np.asarray(ohlc.get("c") or [], dtype=float)
        if c_all.size < 20:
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
        row = row or {}
        pats = row.get("patterns") or []
        prof = row.get("prof") or {}

        x = np.arange(n_show)
        up = c >= o
        candle_colors = np.where(up, C_UP, C_DN)
        volume_colors = np.where(up, "#a9dfbf", "#f5b7b1")

        fig = plt.figure(figsize=(9.32, 4.38), dpi=100, facecolor="white")
        ax = fig.add_axes([0.055, 0.255, 0.855, 0.60])
        ax_v = fig.add_axes([0.055, 0.075, 0.855, 0.145], sharex=ax)
        ax.set_facecolor("white")
        ax_v.set_facecolor("white")

        price_parts = [l, h, s20, s50, s200]
        finite_parts = [p[np.isfinite(p)] for p in price_parts if np.isfinite(p).any()]
        all_prices = np.concatenate(finite_parts) if finite_parts else c
        y_min, y_max = float(np.nanmin(all_prices)), float(np.nanmax(all_prices))
        pad = max((y_max - y_min) * 0.08, y_max * 0.005, 0.01)
        ax.set_ylim(y_min - pad, y_max + pad)
        ax.set_xlim(-1, n_show + 1)

        ax.set_axisbelow(True)
        ax.grid(True, color="#d9dde3", linewidth=0.45, alpha=0.9)
        ax.yaxis.tick_right()
        ax.tick_params(axis="y", labelsize=10, colors="#666", pad=4)
        ax.tick_params(axis="x", labelbottom=False, length=0)
        ax.yaxis.set_major_formatter(lambda vv, pos: _fmt_price(vv))
        ax.spines["top"].set_visible(False)
        ax.spines["left"].set_visible(False)
        ax.spines["right"].set_color("#d9dde3")
        ax.spines["bottom"].set_color("#d9dde3")

        # ── 形態線（畫喺 K 線下面，唔會蓋住蠟燭）────────────────────
        lin_pats, has_level, has_dbl, has_hs, _ = _patterns_drawn(pats)
        legend_bits: list[str] = []
        ph, pl = _pivots(h, l)

        def _line(sb, x0, x1, color, lw, ls="-", alpha=0.9, zorder=1):
            if not sb:
                return
            s, b = sb
            ax.plot([x0, x1], [s * x0 + b, s * x1 + b], color=color,
                    linewidth=lw, linestyle=ls, alpha=alpha, zorder=zorder)

        hi_pts = ph[-min(4, len(ph)):] if ph else []
        lo_pts = pl[-min(4, len(pl)):] if pl else []
        trend_hi = _fit(hi_pts, h[hi_pts]) if len(hi_pts) >= 2 else None
        trend_lo = _fit(lo_pts, l[lo_pts]) if len(lo_pts) >= 2 else None

        if lin_pats:
            # 三角形／楔形／通道：上下樞紐線，延伸到右邊
            _line(trend_hi, (hi_pts[0] if hi_pts else 0), n_show, C_TL, 1.15)
            _line(trend_lo, (lo_pts[0] if lo_pts else 0), n_show, C_TL, 1.15)
            legend_bits.append("▲ " + lin_pats[0])

        # 水平支持／阻力：最近嘅樞紐 + 成交量 POC
        price = float(c[-1])
        sup_c = [float(l[i]) for i in pl if l[i] < price * 0.995]
        res_c = [float(h[i]) for i in ph if h[i] > price * 1.005]
        if has_level:
            sup = max(sup_c) if sup_c else prof.get("val")
            res = min(res_c) if res_c else prof.get("vah")
            for lvl, col, tag in ((sup, C_SUP, "S"), (res, C_RES, "R")):
                if lvl is None or not np.isfinite(lvl):
                    continue
                ax.axhline(lvl, color=col, linewidth=0.9, linestyle="--", alpha=0.75, zorder=1)
                ax.text(n_show * 0.985, lvl, f"{tag} {_fmt_price(lvl)} ", color=col, fontsize=9.5,
                        va="bottom", ha="right", zorder=6,
                        bbox=dict(facecolor="white", alpha=0.72, edgecolor="none", pad=1))
            if sup or res:
                legend_bits.append("─ S/R")
        else:
            # 冇 S/R 形態都畫 POC（成交量最密集價位）做參考
            poc = prof.get("poc")
            if poc:
                ax.axhline(poc, color="#94a3b8", linewidth=0.7, linestyle=":", alpha=0.8, zorder=1)
                ax.text(n_show * 0.985, poc, f"POC {_fmt_price(poc)} ", color="#64748b", fontsize=9,
                        va="bottom", ha="right", zorder=6,
                        bbox=dict(facecolor="white", alpha=0.7, edgecolor="none", pad=1))

        # 雙底／雙頂：兩個樞紐 + 頸線
        if has_dbl:
            bottom = any("bottom" in str(p).lower() for p in pats)
            piv = pl if bottom else ph
            vals = l if bottom else h
            if len(piv) >= 2:
                a, b = piv[-2], piv[-1]
                if b - a >= 4:
                    ax.plot([a, b], [vals[a], vals[b]], color=C_NECK, linewidth=1.2, zorder=5)
                    for q in (a, b):
                        ax.plot([q], [vals[q]], marker="o", markersize=5, color=C_NECK, zorder=6)
                    neckline = float(np.min(l[a:b + 1])) if not bottom else float(np.max(h[a:b + 1]))
                    ax.plot([a, n_show], [neckline, neckline], color=C_NECK, linewidth=0.9,
                            linestyle=":", alpha=0.85, zorder=2)
                    ax.text(n_show * 0.985, neckline, "neckline ", color=C_NECK, fontsize=9,
                            va="bottom", ha="right", zorder=6,
                            bbox=dict(facecolor="white", alpha=0.7, edgecolor="none", pad=1))
                    legend_bits.append("▲ Double " + ("Bottom" if bottom else "Top"))

        # 頭肩頂／頭肩底：三個樞紐 + 頸線
        if has_hs:
            inv = any("inverse" in str(p).lower() for p in pats)
            piv = pl if inv else ph
            vals = l if inv else h
            if len(piv) >= 3:
                p1, p2, p3 = piv[-3], piv[-2], piv[-1]
                for q in (p1, p2, p3):
                    ax.plot([q], [vals[q]], marker="o", markersize=4.5, color="#8b5cf6", zorder=6)
                nl = float(np.nanmean([(np.max(h[p1:p2 + 1]) if inv else np.min(l[p1:p2 + 1])),
                                       (np.max(h[p2:p3 + 1]) if inv else np.min(l[p2:p3 + 1]))]))
                ax.plot([p1, n_show], [nl, nl], color="#8b5cf6", linewidth=0.9,
                        linestyle=":", alpha=0.85, zorder=2)
                legend_bits.append("▲ " + ("Inv H&S" if inv else "H&S"))

        # ── K 線 + 均線 ────────────────────────────────────────────
        ax.vlines(x, l, h, color=candle_colors, linewidth=1.1, zorder=3)
        body = np.maximum(np.abs(c - o), (y_max - y_min) * 0.0025)
        ax.bar(x, body, bottom=np.minimum(o, c), width=0.62,
               color=candle_colors, edgecolor=candle_colors, linewidth=0.5, zorder=4)

        ax.plot(x, s20, color="#8e44ad", linewidth=1.4, zorder=5)
        ax.plot(x, s50, color="#e67e22", linewidth=1.4, zorder=5)
        ax.plot(x, s200, color="#2980b9", linewidth=1.4, zorder=5)

        if n_show >= 10 and np.isfinite(c).all() and not lin_pats:
            trend = np.polyval(np.polyfit(x, c, 1), x)
            spread = float(np.percentile(np.abs(c - trend), 88))
            ax.plot(x, trend, color=C_TL, linewidth=0.7, alpha=0.85, zorder=2)
            ax.plot(x, trend + spread, color=C_CH, linewidth=0.55, alpha=0.6, zorder=2)
            ax.plot(x, trend - spread, color=C_CH, linewidth=0.55, alpha=0.6, zorder=2)

        # ── 標題 ──────────────────────────────────────────────────
        last = float(c[-1])
        prev = float(c[-2]) if len(c) > 1 else last
        change = last - prev
        pct = (change / prev * 100) if prev else 0.0
        change_color = C_UP if change >= 0 else C_DN
        date_text = (_month_label(dates[-1]) + " " + str(dates[-1]).split("-")[-1]) if dates else ""
        if asof:
            date_text += " close"

        ax.text(0.01, 1.155, ticker.upper(), transform=ax.transAxes,
                fontsize=14, fontweight="bold", color="#333", va="bottom")
        ax.text(0.20, 1.155, date_text, transform=ax.transAxes,
                fontsize=11.5, color="#666", va="bottom")
        ax.text(0.99, 1.155, f"{change:+,.2f} ({pct:+.2f}%)",
                transform=ax.transAxes, fontsize=11.5, color=change_color,
                ha="right", va="bottom")
        if legend_bits:
            ax.text(0.01, 1.035, "  ·  ".join(legend_bits[:3]), transform=ax.transAxes,
                    fontsize=9.5, color="#475569", va="bottom")

        label_y = 0.965
        for label, series, color in (("SMA 20", s20, "#8e44ad"),
                                     ("SMA 50", s50, "#e67e22"),
                                     ("SMA 200", s200, "#2980b9")):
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

        # ── 成交量 ────────────────────────────────────────────────
        v_finite = v[np.isfinite(v)]
        v_max = float(np.nanmax(v_finite)) if v_finite.size else 0.0
        ax_v.set_ylim(0, v_max * 1.15 if v_max > 0 else 1)
        ax_v.set_xlim(-1, n_show + 1)
        ax_v.set_axisbelow(True)
        ax_v.grid(True, axis="y", color="#e5e7eb", linewidth=0.4)
        ax_v.bar(x, v, width=0.62, color=volume_colors, edgecolor="none", zorder=3)
        ax_v.tick_params(axis="y", labelleft=False, length=0)
        ax_v.tick_params(axis="x", labelsize=11, colors="#666", length=0, pad=4)
        for side in ("top", "right", "left"):
            ax_v.spines[side].set_visible(False)
        ax_v.spines["bottom"].set_color("#d9dde3")
        ax_v.text(0.01, 0.85, "VOL", transform=ax_v.transAxes, fontsize=10, color="#777", va="top")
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
        except Exception:  # noqa: BLE001
            pass
        return None
