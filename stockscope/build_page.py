#!/usr/bin/env python3
"""生成 StockScope 靜態網頁（讀 data/latest.json）。"""

from __future__ import annotations

# --- 舊網域 → 新網域跳轉（見 repo root site_redirect.py）---
import os as _os_r, sys as _sys_r
_here_r = _os_r.path.dirname(_os_r.path.abspath(__file__))
for _p_r in (_here_r, _os_r.path.dirname(_here_r)):
    if _os_r.path.isfile(_os_r.path.join(_p_r, "site_redirect.py")):
        _sys_r.path.insert(0, _p_r)
        break
from site_redirect import apply_redirect as _apply_redirect
# --- end ---

import html
import json
import os
from pathlib import Path

HERE = Path(__file__).parent

# 資料位置：同 export_daily.py 用同一個 EXPORT_DIR 環境變數
#   · 本機 / StockScope 自己 repo：docs/data
#   · GitHub HTML repo：stockscope/data（由 workflow 設定）
_DATA_ROOT = os.environ.get("EXPORT_DIR")
DATA_DIR = Path(_DATA_ROOT) if _DATA_ROOT else (HERE / "docs" / "data")

DATA = DATA_DIR / "latest.json"
CHARTS_DIR = DATA_DIR / "charts"
# index.html 永遠寫喺 repo 嘅 stockscope/ 根（Pages 由 main root 提供）
OUT = HERE / "index.html"
if not os.environ.get("EXPORT_DIR"):
    OUT = HERE / "docs" / "index.html"
CHART_JS_FILE = HERE / "chart_render.js"
CHARTS_FILE = CHARTS_DIR / "index.json"
MACD_JS_FILE = HERE / "macd_panel.js"
TDX_JS_FILE  = HERE / "tdx_panel.js"
# ── MPF 分頁 ──
MPF_JSON = DATA_DIR / "mpf.json"
MPF_JS_FILE = HERE / "mpf" / "mpf.js"
MPF_CSS_FILE = HERE / "mpf" / "mpf.css"
# ── LIST20778「北美地區」板塊指數（moomoo 數據，美股頁區塊）──
L278_JSON = DATA_DIR / "list20778.json"


def _mpf_js() -> str:
    if MPF_JS_FILE.exists():
        return MPF_JS_FILE.read_text(encoding="utf-8")
    return ""


def _mpf_css() -> str:
    if MPF_CSS_FILE.exists():
        return MPF_CSS_FILE.read_text(encoding="utf-8")
    return ""


def _macd_neg_count(d) -> int:
    """數幾多隻股票嘅 MACD 柱狀（histogram）< 0，即 MACD 線低於訊號線
    ——「MACD 柱狀 < 0」chip 上嘅數字。"""
    n = 0
    for r in d.get("rows") or []:
        if r.get("type") == "index":
            continue
        mh = (r.get("ohlc") or {}).get("mh") or []
        if mh and mh[-1] is not None and mh[-1] < 0:
            n += 1
    return n

def _load_signals_stats() -> str:
    """讀 signals_stats.json（補充訊號回測：RSI/MA50交叉/OBV背離等），畀面板顯示歷史勝率；冇檔就 null。"""
    try:
        p = DATA_DIR / "signals_stats.json"
        if p.exists():
            txt = p.read_text(encoding="utf-8")
            json.loads(txt)  # validate
            return txt
    except Exception as e:
        print(f"⚠️ signals_stats.json 讀取失敗：{e}")
    return "null"


def _load_mpf() -> tuple[str, int, int]:
    """讀 mpf.json，回傳 (json 字串, 基金數, 計劃數)。

    數據由 mpf/fetch_mpf_all.py --scope mpf3 產生：宏利 / 永明 / BCT 3 間，
    全部帶每日 history + tech（BCT 用官網每日 NAV）。
    """
    if not MPF_JSON.exists():
        print("⚠️ 搵唔到 mpf.json — MPF 分頁會顯示空提示")
        return "null", 0, 0
    try:
        d = json.loads(MPF_JSON.read_text(encoding="utf-8"))
        # 瘦身：卡片用嘅係 tech（最後 80 日序列 + 指標），整條 260 日 history
        # 同 source 唔使內嵌（mpf.json 本身仍然有）。
        for f in d.get("funds", []):
            f.pop("history", None)
            f.pop("source", None)
            # 類別 filter 統一用 asset_class（MPFA 隻有 asset）
            if not f.get("asset_class"):
                f["asset_class"] = f.get("asset") or ""
        s = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
        n = len(d.get("funds") or [])
        nsch = len(d.get("schemes") or [])
        print(f"✅ MPF：{n} 隻基金 · {nsch} 個計劃（{len(s)/1024:.0f} KB）")
        return s, n, nsch
    except Exception as e:  # noqa: BLE001
        print(f"⚠️ mpf.json 讀取失敗：{e}")
        return "null", 0, 0


def _load_l278() -> dict | None:
    """讀 LIST20778（北美地區）嗰行，畀美股清單當一般股票顯示。

    數據由 moomoo/make_list20778_row.py 產生（同其他股票行同一套
    形態／評分／共振／OHLC／籌碼流程）。冇檔 → None（美股頁如常）。
    """
    if not L278_JSON.exists():
        print("⚠️ 搵唔到 list20778.json — 美股頁會略過北美地區")
        return None
    try:
        row = json.loads(L278_JSON.read_text(encoding="utf-8"))
        print(f"✅ LIST20778 北美地區（{row.get('pattern_count', 0)} 個形態 · "
              f"{row.get('grade', '?')} · {len(json.dumps(row, ensure_ascii=False))/1024:.0f} KB）")
        return row
    except Exception as e:  # noqa: BLE001
        print(f"⚠️ list20778.json 讀取失敗：{e}")
        return None


def _macd_js() -> str:
    """讀取 MACD 面板渲染器（同 Finviz 圖共用座標系）。"""
    if MACD_JS_FILE.exists():
        return MACD_JS_FILE.read_text(encoding="utf-8")
    return ""


def _tdx_js() -> str:
    """讀取「頂底」指標面板渲染器。"""
    if TDX_JS_FILE.exists():
        return TDX_JS_FILE.read_text(encoding="utf-8")
    return ""


def _load_chart_meta() -> dict:
    """manifest 嘅時間／盤中旗（頁尾講清楚張圖幾時抓）。"""
    try:
        d = json.loads(CHARTS_FILE.read_text(encoding="utf-8"))
        return {"generated": d.get("generated") or "", "live": bool(d.get("live")),
                "asof": d.get("asof") or "", "source": d.get("source") or "finviz",
                "count": d.get("count") or 0}
    except Exception:  # noqa: BLE001
        return {"generated": "", "live": False, "asof": "", "source": "finviz", "count": 0}


def _load_charts() -> set:
    """走勢圖已改為**本地 SVG**（瀏覽器即場由 latest.json 嘅 ohlc 畫）。

    以前用 Finviz 官方 webp：一來圖係即時圖（盤前／開市會多一支未完成蠟燭，
    同評分唔同歲），二來 429 張圖每日重存要 5 MB 以上、一年幾 GB。
    而家一張圖檔都唔使，K 線、均線、形態線全部由同一支 bar 計，永遠同 `asof` 同日。
    """
    print("✅ 走勢圖＝本地 SVG（K 線＋SMA＋形態線，同數據同一日；唔再用圖檔）")
    return set()


def _chart_js() -> str:
    """讀取圖表渲染器（獨立檔案，避免同 f-string 衝突）。"""
    if CHART_JS_FILE.exists():
        return CHART_JS_FILE.read_text(encoding="utf-8")
    return ""

CSS = """
:root{--bg:#0a0e17;--card:#121826;--card2:#161d2e;--line:#202a3d;
--text:#e8edf7;--muted:#94a3b8;--faint:#64748b;--green:#22c55e;
--red:#ef4444;--blue:#5b8def;--amber:#f59e0b;--purple:#a78bfa;--cyan:#38bdf8}
html[data-theme=light]{--bg:#f4f6fb;--card:#fff;--card2:#f8fafc;--line:#e2e8f0;
--text:#0f172a;--muted:#475569;--faint:#64748b;--green:#16a34a;--red:#dc2626;
--blue:#2563eb;--amber:#d97706;--purple:#7c3aed;--cyan:#0891b2}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);
font:13px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang HK",
"Heiti TC","Microsoft JhengHei",system-ui,sans-serif;-webkit-font-smoothing:antialiased}
a{color:var(--blue);text-decoration:none}
.wrap{max-width:1240px;margin:0 auto;padding:0 16px}
header{border-bottom:1px solid var(--line);background:rgba(10,14,23,.85);
backdrop-filter:blur(10px);position:sticky;top:0;z-index:20;padding:10px 0}
html[data-theme=light] header{background:rgba(255,255,255,.88)}
.hd{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.brand{display:flex;align-items:center;gap:9px;font-weight:800;font-size:15px}
.brand-mark{width:28px;height:28px;border-radius:8px;
background:linear-gradient(135deg,#3b82f6,#8b5cf6);display:grid;place-items:center}
.spacer{flex:1}
.pill{font-size:10.5px;font-weight:700;padding:3px 9px;border-radius:20px;
background:rgba(34,197,94,.13);color:#4ade80;border:1px solid rgba(34,197,94,.25)}
.pill.mkt{display:none}
.pill.mkt.on{display:inline-block}
.pill.mkt.live{color:#f59e0b;border-color:rgba(245,158,11,.45);background:rgba(245,158,11,.12)}
.pill.mkt.ok{color:#22c55e;border-color:rgba(34,197,94,.45);background:rgba(34,197,94,.12)}
.pill.mkt.grey{color:var(--faint);border-color:var(--line);background:transparent}
.icon-btn{width:32px;height:32px;border-radius:8px;border:1px solid var(--line);
background:var(--card);color:var(--muted);cursor:pointer;display:grid;place-items:center}
h1{margin:0 0 4px;font-size:23px;font-weight:800;letter-spacing:-.5px}
.sub{color:var(--muted);font-size:12.5px}
.hero{padding:22px 0 14px}
.stats{display:grid;grid-template-columns:repeat(5,1fr);gap:10px;margin:14px 0 18px}
.stat{background:var(--card);border:1px solid var(--line);border-radius:11px;padding:11px 13px}
.stat-k{font-size:10px;text-transform:uppercase;letter-spacing:.07em;
color:var(--faint);font-weight:700;margin-bottom:3px}
.stat-v{font-size:20px;font-weight:800;font-variant-numeric:tabular-nums}
.stat-v small{font-size:11px;color:var(--faint)}
.stat-s{font-size:10px;color:var(--faint)}
.card{background:var(--card);border:1px solid var(--line);border-radius:13px;overflow:hidden}
.filters{display:flex;gap:7px;padding:11px 13px;flex-wrap:wrap;align-items:center;
border-bottom:1px solid var(--line);background:var(--card2)}
.chip{font-size:11px;font-weight:650;padding:5px 11px;border-radius:7px;
border:1px solid var(--line);background:none;color:var(--muted);cursor:pointer;
font-family:inherit;white-space:nowrap}
.chip:hover{border-color:#31538f;color:var(--text)}
.chip.on{background:rgba(91,141,239,.16);border-color:#5b8def;color:#9dbcfb}
input[type=search]{flex:1;min-width:130px;padding:6px 11px;border-radius:7px;
border:1px solid var(--line);background:var(--bg);color:var(--text);
font-family:inherit;font-size:11.5px}
/* ===== 搜尋列：圖示／清除／快捷鍵提示／結果數 ===== */
.searchwrap{position:relative;display:flex;align-items:center;flex:1 1 190px;min-width:150px}
.searchwrap input[type=search]{width:100%;padding-left:27px;padding-right:60px}
.s-ico{position:absolute;left:9px;top:50%;transform:translateY(-50%);
width:12px;height:12px;color:var(--faint);pointer-events:none}
.s-kbd{position:absolute;right:31px;top:50%;transform:translateY(-50%);
font-size:9.5px;font-weight:800;color:var(--faint);border:1px solid var(--line);
border-radius:4px;padding:0 4px;line-height:1.5;pointer-events:none}
.s-clr{position:absolute;right:5px;top:50%;transform:translateY(-50%);width:21px;height:21px;
padding:0;border:0;background:none;color:var(--faint);font-size:13px;line-height:1;
cursor:pointer;display:none;font-family:inherit}
.s-clr.on{display:block}
.s-clr:hover{color:var(--text)}
.s-cnt{font-size:11px;font-weight:700;color:var(--faint);white-space:nowrap}
.s-cnt b{color:var(--text)}
.s-bar{display:none;gap:9px;align-items:center;padding:7px 13px;font-size:11px;color:var(--muted);
background:rgba(91,141,239,.08);border-bottom:1px solid var(--line)}
.s-bar.on{display:flex}
.s-bar b{color:var(--text)}
.s-bar button{margin-left:auto;font-family:inherit;font-size:10.5px;font-weight:800;cursor:pointer;
border:1px solid var(--line);background:var(--card);color:var(--muted);border-radius:6px;padding:3px 9px}
.s-bar button:hover{border-color:#5b8def;color:var(--text)}
input[type=search]:focus{border-color:#5b8def;box-shadow:0 0 0 3px rgba(91,141,239,.16);outline:none}
#body .q-sel{outline:2px solid #5b8def;outline-offset:2px}
@media(hover:none){.s-kbd{display:none}}
@media(max-width:640px){
  .searchwrap{order:-2;flex:1 1 100%;min-width:0}
  .filters .s-cnt{order:-1}
  .filters input[type=search]{font-size:16px}
  .s-kbd{display:none}
  .viewtog{margin-left:0}
}
table{width:100%;border-collapse:collapse}
thead th{font-size:10px;text-transform:uppercase;letter-spacing:.06em;
color:var(--faint);font-weight:700;text-align:right;padding:10px 12px;
border-bottom:1px solid var(--line);white-space:nowrap;cursor:pointer;
background:var(--card);user-select:none}
thead th:first-child{text-align:left}
thead th:hover{color:var(--text)}
tbody tr{border-bottom:1px solid rgba(32,42,61,.5)}
tbody tr{position:relative}
tbody tr:hover{background:rgba(91,141,239,.07)}
tbody td{padding:9px 12px;text-align:right;font-variant-numeric:tabular-nums;font-size:12px}
tbody td:first-child{text-align:left}
.mpf-tog{display:inline-flex;background:var(--card);border:1px solid var(--line);
border-radius:9px;overflow:hidden;flex:none}
.mpf-tog button{padding:7px 13px;font-size:12px;font-weight:700;background:none;
border:0;color:var(--faint);cursor:pointer;font-family:inherit}
.mpf-tog button.on{background:var(--accent,#5b8def);color:#fff}
.ann-wrap{overflow-x:auto;padding:0}
.ann-wrap table{min-width:640px}
.ann-wrap thead th{background:var(--card)}
.ann-prov td{padding:9px 12px;font-size:10.5px;font-weight:800;letter-spacing:.05em;
color:var(--accent,#5b8def);background:rgba(91,141,239,.08);white-space:nowrap;
text-align:left;border-bottom:1px solid var(--line)}
.ann-none td{text-align:left;color:var(--faint);font-size:12px;padding:9px 12px}
.tk{font-weight:800;font-size:12.5px}
.nm{font-size:11.5px;color:var(--muted);font-weight:600;max-width:230px;overflow:hidden;
text-overflow:ellipsis;white-space:nowrap}
.up{color:var(--green)}.dn{color:var(--red)}
.g{display:inline-grid;place-items:center;width:21px;height:21px;border-radius:6px;
font-size:10.5px;font-weight:800}
.g-A{background:rgba(34,197,94,.16);color:#4ade80}
.g-B{background:rgba(56,189,248,.16);color:#7dd3fc}
.g-C{background:rgba(245,158,11,.16);color:#fbbf24}
.g-D{background:rgba(239,68,68,.14);color:#f87171}
.g-F{background:rgba(100,116,139,.14);color:#94a3b8}
.g-q{background:rgba(100,116,139,.14);color:#94a3b8}
.pc{display:inline-flex;align-items:center;gap:3px;font-size:10.5px;font-weight:800;
padding:2px 6px;border-radius:5px}
.pc-0{background:rgba(100,116,139,.13);color:#64748b}
.pc-1{background:rgba(56,189,248,.13);color:#7dd3fc}
.pc-2{background:rgba(34,197,94,.15);color:#4ade80}
.pc-3{background:linear-gradient(135deg,rgba(168,85,247,.28),rgba(236,72,153,.24));
color:#e879f9;box-shadow:0 0 0 1px rgba(168,85,247,.34) inset}
.rs{display:inline-flex;flex-direction:column;align-items:center;gap:1px;line-height:1.1}
.rs-n{font-size:10px;font-weight:800;padding:1px 5px;border-radius:4px}
.rs-strong{background:rgba(168,85,247,.2);color:#c4b5fd}
.rs-medium{background:rgba(34,197,94,.16);color:#4ade80}
.rs-weak{background:rgba(245,158,11,.16);color:#fbbf24}
.rs-none{background:rgba(100,116,139,.13);color:#64748b}
.rs-w{font-size:8px;font-weight:800;color:#c4b5fd}
.spark{width:92px;height:34px;display:block;margin:0 auto}
.sp-empty{color:var(--faint)}
/* 走勢欄：大圖 + 懸浮放大 */
.ch-col{width:250px;padding:6px 10px !important}
.chwrap{position:relative;width:240px;height:66px;cursor:pointer;border-radius:6px;
transition:transform .16s ease,box-shadow .16s ease,background .16s;
transform-origin:center right}
.spark-lg{width:240px;height:66px;display:block}
.chwrap:hover{transform:scale(1.78);z-index:50;background:#0d1420;
box-shadow:0 14px 40px rgba(0,0,0,.8),0 0 0 1px rgba(91,141,239,.5)}
.ch-zoom{position:absolute;top:2px;right:3px;font-size:10px;color:#5b8def;
opacity:0;transition:.14s;background:rgba(13,20,32,.9);border-radius:3px;padding:0 2px}
.chwrap:hover .ch-zoom{opacity:1}
.chbtn{background:none;border:none;padding:0;cursor:pointer;position:relative;
display:block;border-radius:4px;transition:.13s}
.chbtn:hover{background:rgba(91,141,239,.12)}
.chbtn svg{display:block}
.chbtn-ic{position:absolute;top:-3px;right:-4px;font-size:10px;color:var(--blue);
opacity:.6;transition:.13s;background:var(--card);border-radius:3px;padding:0 1px;line-height:1}
.chbtn:hover .chbtn-ic{opacity:1}
.chbtn:hover{outline:1px solid rgba(91,141,239,.5);outline-offset:2px}
/* ===== 圖表彈窗（modal）===== */
.chart-modal{position:fixed;inset:0;z-index:200;display:none;
align-items:center;justify-content:center;padding:20px;
background:rgba(4,7,13,.82);backdrop-filter:blur(7px);-webkit-backdrop-filter:blur(7px)}
.chart-modal.on{display:flex;animation:cmFade .16s ease}
@keyframes cmFade{from{opacity:0}to{opacity:1}}
#chart-panel{width:min(1160px,100%);max-height:calc(100vh - 40px);overflow:auto;
border-radius:13px;box-shadow:0 26px 80px rgba(0,0,0,.85),0 0 0 1px rgba(91,141,239,.2);
animation:cmPop .18s cubic-bezier(.2,.9,.3,1.2)}
@keyframes cmPop{from{transform:scale(.965);opacity:.6}to{transform:scale(1);opacity:1}}
.chart-hd{display:flex;align-items:center;gap:12px;padding:13px 16px;
border-bottom:1px solid var(--line);background:var(--card2);flex-wrap:wrap}
.chart-tk{font-size:17px;font-weight:800;letter-spacing:-.4px}
.chart-nm{font-size:12.5px;color:var(--muted);font-weight:600;margin-top:2px}
.chart-meta{margin-left:auto;display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.chart-note{padding:8px 16px 13px;font-size:10px;color:var(--faint)}
.chart-hint{display:flex;align-items:center;gap:7px;margin:0 13px 10px;padding:8px 11px;
border-radius:8px;background:rgba(91,141,239,.09);border:1px solid rgba(91,141,239,.22);
font-size:12.5px;color:#9fc2ff;line-height:1.45}
.chbtn-close{width:26px;height:26px;border-radius:6px;border:1px solid var(--line);
background:none;color:var(--muted);cursor:pointer;font-size:13px;flex-shrink:0}
.chbtn-close:hover{color:var(--text);border-color:#31538f}
.full-chart{display:block;margin:0 auto}
.chart-empty{padding:40px;text-align:center;color:var(--faint);font-size:12px}
tbody tr.row-on{background:rgba(91,141,239,.13);box-shadow:inset 3px 0 0 var(--blue)}
@media(max-width:900px){.chart-hd{padding:11px 12px}.chart-meta{width:100%;margin-left:0}}
.bar{width:52px;height:5px;border-radius:3px;background:rgba(255,255,255,.07);
overflow:hidden;display:inline-block;vertical-align:middle}
.bar>i{display:block;height:100%;border-radius:3px}
footer{padding:24px 0 40px;color:var(--faint);font-size:11px;text-align:center;line-height:1.8}
.note{background:rgba(91,141,239,.07);border:1px solid rgba(91,141,239,.2);
border-radius:9px;padding:10px 13px;font-size:11px;color:var(--muted);margin:14px 0}
@media(max-width:900px){.stats{grid-template-columns:repeat(2,1fr)}.hide-sm,.ch-col{display:none}}
@media(max-width:560px){thead th,tbody td{padding:8px 7px;font-size:11px}.bar{display:none}h1{font-size:19px}}
/* ===== Finviz 圖卡模式 ===== */
.viewtog{display:inline-flex;gap:0;background:var(--card);border:1px solid var(--line);
border-radius:8px;overflow:hidden;margin-left:auto}
.viewtog button{padding:7px 13px;font-size:12px;font-weight:700;background:none;
border:none;color:var(--faint);cursor:pointer;font-family:inherit;transition:.13s}
.viewtog button.on{background:var(--accent,#5b8def);color:#fff}
.viewtog button:hover:not(.on){color:var(--text)}
#body.cards .fvgrid{display:grid;grid-template-columns:repeat(2,1fr);gap:14px;padding:14px}
@media(max-width:980px){#body.cards .fvgrid{grid-template-columns:1fr}}
.fvcard{background:var(--card2,#161d2e);border:1px solid var(--line);border-radius:12px;
scroll-margin-top:56px;content-visibility:auto;contain-intrinsic-size:auto 1300px;
padding:11px 12px 9px;overflow:hidden;transition:border-color .13s,transform .13s,box-shadow .13s}
.fvcard:hover{border-color:#5b8def;transform:translateY(-2px);
box-shadow:0 10px 30px rgba(0,0,0,.55),0 0 0 1px rgba(91,141,239,.3)}
.fvhd{display:flex;align-items:center;gap:8px;margin:0 0 7px;flex-wrap:wrap}
.fvtk{font-size:17px;font-weight:800;letter-spacing:-.4px}
.fvnew{font-size:9.5px;font-weight:800;padding:1px 5px;border-radius:99px;background:rgba(56,189,248,.16);color:#38bdf8;border:1px solid rgba(56,189,248,.4);white-space:nowrap;letter-spacing:0}
.fvnew.tbl{font-size:9px;margin-left:4px;vertical-align:1px}
.fvnm{font-size:12.5px;color:var(--muted);font-weight:600;letter-spacing:.01em;
flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.fvpcx{font-size:10px;font-weight:800;padding:2px 7px;border-radius:4px;
background:linear-gradient(135deg,rgba(168,85,247,.3),rgba(236,72,153,.26));
color:#e879f9;box-shadow:0 0 0 1px rgba(168,85,247,.35) inset}
.fvpx{font-size:15px;font-weight:800}
.fvch{font-size:12.5px;font-weight:700}
.fvliv{font-size:9.5px;font-weight:800;color:#16a34a;background:rgba(34,197,94,.12);border:1px solid rgba(34,197,94,.35);border-radius:99px;padding:0 5px;white-space:nowrap;letter-spacing:0}
.fvliv.stale{color:#64748b;background:rgba(100,116,139,.12);border-color:rgba(100,116,139,.38)}
.fvsc{font-size:14px;font-weight:800}
.fvimg{width:100%;height:auto;display:block;border-radius:6px 6px 0 0;background:#fff}
.fvwrap{position:relative;cursor:zoom-in;overflow:hidden;border-radius:6px 6px 0 0;
-webkit-tap-highlight-color:transparent}
.fvwrap:active .fvimg{opacity:.85}
.patlvl{display:inline-flex;gap:0;border:1px solid var(--line);border-radius:99px;overflow:hidden}
.patlvl button{background:none;border:0;color:var(--faint);font:inherit;font-size:11px;font-weight:700;
  padding:3px 9px;cursor:pointer}
.patlvl button.on{background:rgba(91,141,239,.18);color:#3b82f6}
.patlvl button+button{border-left:1px solid var(--line)}
.mrange{display:flex;align-items:center;gap:6px;margin:0 0 6px;font-size:11px;color:var(--faint)}
.mrange .lb{font-weight:800;letter-spacing:.04em}
.mrange button{background:none;border:1px solid var(--line);border-radius:99px;color:var(--faint);
  font:inherit;font-size:11px;font-weight:700;padding:2px 9px;cursor:pointer}
.mrange button.on{background:rgba(91,141,239,.18);border-color:rgba(91,141,239,.45);color:#3b82f6}
.mrange .hint{opacity:.6;margin-left:auto}
.fvsvg{background:#fff;border-radius:6px 6px 0 0;padding:2px 4px 0;overflow:hidden;
  aspect-ratio:466/219;display:flex;align-items:center;justify-content:center}
.fvsvg-hint{font-size:10px;color:#94a3b8;letter-spacing:.05em}
.fvsvg svg{width:100%;height:auto;display:block}
.fvpat{display:flex;flex-wrap:wrap;gap:7px;align-items:baseline;padding:3px 2px 0;
  font-size:9.5px;color:#94a3b8;line-height:1.3}
.fvpat>span:first-child{color:#cbd5e1;font-weight:700}
.fvpat-k{opacity:.62;font-size:9px}
.fvzoom{position:absolute;top:6px;right:6px;width:24px;height:24px;border-radius:50%;
display:grid;place-items:center;background:rgba(15,23,42,.62);color:#fff;
opacity:0;transition:opacity .16s;pointer-events:none;
box-shadow:0 2px 8px rgba(0,0,0,.35)}
.fvwrap:hover .fvzoom{opacity:1}
@media(hover:none){.fvzoom{opacity:.82}}   /* 觸控裝置常駐顯示 */

.fvmw{padding:5px 0 0;background:#fff;border-radius:0 0 6px 6px;border-top:1px solid #e6e9ef}
.fvml{display:flex;align-items:center;gap:10px;font-size:9.5px;color:#64748b;
font-weight:700;padding:0 7px 2px;letter-spacing:.03em}
.fvml i{display:inline-block;width:11px;height:2px;border-radius:1px;margin-right:3px;
vertical-align:middle}
.fvml .m{background:#3b82f6}
.fvml .s{background:#f59e0b}
.fvml .h{background:#14b8a6}
.fvperf{padding:9px 13px;font-size:11px;color:var(--faint);border-top:1px solid var(--line)}
/* ===== 交易決策五指標 ===== */
.regime{display:flex;align-items:center;gap:16px;flex-wrap:wrap;margin:0 0 14px;
padding:13px 16px;border-radius:11px;border:1px solid}
.regime.bad{background:linear-gradient(100deg,rgba(239,68,68,.14),rgba(239,68,68,.04));
border-color:rgba(239,68,68,.35)}
.regime.mid{background:linear-gradient(100deg,rgba(245,158,11,.14),rgba(245,158,11,.04));
border-color:rgba(245,158,11,.35)}
.regime.good{background:linear-gradient(100deg,rgba(34,197,94,.14),rgba(34,197,94,.04));
border-color:rgba(34,197,94,.35)}
.rg-dot{width:11px;height:11px;border-radius:50%;flex:none}
.regime.bad .rg-dot{background:#ef4444;box-shadow:0 0 12px #ef4444}
.regime.mid .rg-dot{background:#f59e0b;box-shadow:0 0 12px #f59e0b}
.regime.good .rg-dot{background:#4ade80;box-shadow:0 0 12px #4ade80}
.rg-main{flex:1;min-width:210px}
.rg-t{font-size:15px;font-weight:800;margin:0 0 3px}
.rg-s{font-size:11.5px;color:var(--faint);line-height:1.6}
.rg-bars{display:flex;gap:16px;flex-wrap:wrap}
.rg-b{text-align:center;min-width:62px}
.rg-bv{font-size:16px;font-weight:800;font-variant-numeric:tabular-nums;line-height:1.2}
.rg-bk{font-size:9.5px;color:var(--faint);font-weight:700;letter-spacing:.04em;margin-top:2px}
.rg-adv{font-size:11px;padding:6px 11px;border-radius:7px;background:rgba(255,255,255,.06);
border:1px solid rgba(255,255,255,.1);font-weight:700;line-height:1.5;max-width:320px}

.metrics{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin:9px 0 0}
@media(max-width:760px){.metrics{grid-template-columns:repeat(2,1fr)}}
.met{background:#0d1420;border:1px solid rgba(32,42,61,.9);border-radius:7px;
padding:6px 7px;min-width:0}
.met-k{font-size:8.5px;color:var(--faint);font-weight:800;letter-spacing:.04em;
margin:0 0 3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.met-v{font-size:12.5px;font-weight:800;font-variant-numeric:tabular-nums;line-height:1.25;
white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.met-s{font-size:8.5px;color:var(--faint);margin-top:2px;white-space:nowrap;
overflow:hidden;text-overflow:ellipsis}
.tgt{margin:8px 0 0;padding:7px 9px;background:#0d1420;border-radius:8px;
border:1px solid rgba(32,42,61,.9)}
.tgt-tr{display:flex;align-items:center;justify-content:space-between;
font-size:10.5px;font-weight:700;margin:0 0 5px;gap:8px;flex-wrap:wrap}
.tgt-bar{position:relative;height:7px;border-radius:4px;overflow:hidden;margin:0 0 4px;
background:linear-gradient(90deg,#ef4444 0%,#ef4444 22%,#334155 22%,#334155 38%,
#14b8a6 38%,#14b8a6 78%,#4ade80 78%,#4ade80 100%)}
.tgt-mk{position:absolute;top:-2px;width:2px;height:11px;background:#fff;
border-radius:1px;box-shadow:0 0 4px rgba(0,0,0,.8)}
.tgt-lbl{display:flex;justify-content:space-between;font-size:9px;color:var(--faint);
font-variant-numeric:tabular-nums}
.rr{font-size:10px;font-weight:800;padding:2px 7px;border-radius:5px}
.rr-good{background:rgba(34,197,94,.18);color:#4ade80}
.rr-mid{background:rgba(245,158,11,.18);color:#fbbf24}
.rr-bad{background:rgba(239,68,68,.16);color:#f87171}
.flags{display:flex;gap:5px;flex-wrap:wrap;margin:8px 0 0}
.fl{font-size:9.5px;font-weight:800;padding:2.5px 7px;border-radius:5px;line-height:1.4}
.fl-ex{background:rgba(239,68,68,.18);color:#fca5a5;box-shadow:0 0 0 1px rgba(239,68,68,.3) inset}
.fl-wr{background:rgba(245,158,11,.16);color:#fcd34d;box-shadow:0 0 0 1px rgba(245,158,11,.28) inset}
.fl-ok{background:rgba(34,197,94,.14);color:#86efac;box-shadow:0 0 0 1px rgba(34,197,94,.26) inset}
.fvcard.warn{border-left:3px solid #f59e0b}
/* ===== 手機版優化 ===== */
/* ===== 手機版 modal：全螢幕 ===== */
@media(max-width:560px){
  .chart-modal{padding:0;align-items:stretch}
  #chart-panel{width:100%;max-height:100vh;border-radius:0;
    border-radius:0;display:flex;flex-direction:column;overflow:hidden}
  .chart-hd{padding:10px 12px;flex:none;position:sticky;top:0;z-index:2;
    background:var(--card2);border-radius:0}
  .chart-tk{font-size:16px}
  .chart-nm{font-size:12px}
  .chart-meta{gap:6px}
  #cbody{flex:1;overflow-y:auto;-webkit-overflow-scrolling:touch;padding:8px}
  #cbody img{width:100%;height:auto;border-radius:6px 6px 0 0}
  #cbody .fvmw{border-radius:0 0 6px 6px}
  .chart-note{padding:6px 12px 10px;font-size:9.5px;flex:none}
  .chbtn-close{width:30px;height:30px;font-size:15px}
}
@media(max-width:560px){
  /* 卡片 */
  .fvcard{padding:9px 9px 7px}
  .fvgrid{gap:10px}
  /* 標題列：ticker + 形態 badge 一行，價格推到第二行 */
  .fvhd{gap:6px;margin:0 0 6px}
  .fvtk{font-size:16px}
  .fvnm{display:block;order:9;flex:1 1 100%;font-size:11.5px;margin-top:1px}
  .fvpx{font-size:15px;margin-left:auto}
  .fvch{font-size:11.5px}
  .fvsc{font-size:13px}
  .fvpcx{font-size:9px;padding:1.5px 5px}
  /* 圖表標籤：縮細、唔換行 */
  .fvml{font-size:8px;gap:6px;padding:0 4px 2px;flex-wrap:nowrap;overflow:hidden}
  .fvml i{width:8px;margin-right:2px}
  .fvml span:nth-child(5){display:none}    /* 隱藏「最後 80 日」 */
  .fvmw{padding:4px 0 0}
  /* 指標格：4 欄 → 2 欄（已有），收細 padding */
  .met{padding:5px 6px}
  .met-k{font-size:8px}
  .met-v{font-size:12px}
  .met-s{font-size:8px}
  /* 止蝕→目標 bar */
  .tgt{padding:6px 7px}
  .tgt-tr{font-size:9.5px;gap:5px}
  .tgt-lbl{font-size:8px}
  .rr{font-size:9px;padding:1.5px 5px}
  /* 籌碼分布：20 箱 → 只顯示 12 箱（JS 控制）+ 收細 */
  .vp{padding:7px 8px}
  .vp-hd{margin:0 0 5px}
  .vp-t{font-size:8.5px}
  .vp-badge{font-size:8.5px;padding:1.5px 5px}
  .vp-r{height:8px;gap:4px}
  .vp-p{width:40px;font-size:7.5px}
  .vp-bw{height:6px}
  .vp-ft{font-size:7.5px;gap:4px;flex-wrap:wrap}
  .vp-sum{font-size:8.5px}
  /* 形態清單 / 警告旗 */
  .ptag{font-size:8.5px;padding:2px 5px}
  .fl{font-size:8.5px;padding:2px 5px}
  .patl-hd{font-size:9px}
}
@media(max-width:400px){
  .fvcard{padding:8px 7px 6px}
  .met-v{font-size:11.5px}
  .vp-p{width:34px;font-size:7px}
  .vp-r{height:7px}
  .vp-bw{height:5px}
}

.fvcard.danger{border-left:3px solid #ef4444}
/* ===== 形態清單（可摺疊）===== */
.patl{margin:8px 0 0;padding:0}
.patl-hd{display:flex;align-items:center;gap:6px;cursor:pointer;user-select:none;
font-size:10px;font-weight:800;color:var(--faint);letter-spacing:.03em;
padding:4px 2px;transition:color .13s}
.patl-hd:hover{color:var(--text)}
.patl-arw{display:inline-block;transition:transform .15s;font-size:8px}
.patl.open .patl-arw{transform:rotate(90deg)}
.patl-body{display:none;flex-wrap:wrap;gap:4px;margin:5px 0 0}
.patl.open .patl-body{display:flex}
.ptag{font-size:9.5px;font-weight:700;padding:2.5px 7px;border-radius:5px;
background:rgba(91,141,239,.13);color:#9fc2ff;border:1px solid rgba(91,141,239,.25);
white-space:nowrap}
.ptag.g-chart{background:rgba(168,85,247,.14);color:#d8b4fe;border-color:rgba(168,85,247,.3)}
.ptag.g-breakout{background:rgba(34,197,94,.13);color:#86efac;border-color:rgba(34,197,94,.28)}
.ptag.g-volume{background:rgba(20,184,166,.13);color:#5eead4;border-color:rgba(20,184,166,.28)}
.ptag.g-momentum{background:rgba(245,158,11,.13);color:#fcd34d;border-color:rgba(245,158,11,.28)}
.ptag.g-trend{background:rgba(56,189,248,.13);color:#7dd3fc;border-color:rgba(56,189,248,.28)}
.ptag.g-ma{background:rgba(148,163,184,.13);color:#cbd5e1;border-color:rgba(148,163,184,.28)}
.ptag.g-volatility{background:rgba(239,68,68,.12);color:#fca5a5;border-color:rgba(239,68,68,.26)}
.ptag.g-candle{background:rgba(236,72,153,.12);color:#f9a8d4;border-color:rgba(236,72,153,.26)}
/* ===== 籌碼分布（Volume Profile）===== */
.vp{margin:9px 0 0;padding:9px 11px;background:rgba(91,141,239,.045);
border:1px solid rgba(91,141,239,.16);border-radius:9px}
.vp-hd{display:flex;align-items:center;justify-content:space-between;gap:8px;
margin:0 0 7px}
.vp-t{font-size:9.5px;font-weight:800;color:#9fc2ff;letter-spacing:.05em;
text-transform:uppercase}
.vp-badge{font-size:9.5px;font-weight:800;padding:2px 7px;border-radius:5px}
.vp-badge.good{background:rgba(34,197,94,.15);color:#86efac}
.vp-badge.mid{background:rgba(245,158,11,.15);color:#fcd34d}
.vp-badge.bad{background:rgba(239,68,68,.15);color:#fca5a5}
.vp-rows{display:flex;flex-direction:column;gap:1.5px}
.vp-r{display:flex;align-items:center;gap:6px;height:9px}
.vp-p{font-size:8.5px;color:var(--faint);width:46px;text-align:right;
font-variant-numeric:tabular-nums;flex:none;font-weight:600}
.vp-bw{flex:1;height:7px;background:rgba(255,255,255,.03);border-radius:2px;
overflow:hidden;position:relative}
.vp-b{display:block;height:100%;border-radius:2px;min-width:1px}
.vp-b.poc{background:linear-gradient(90deg,#f59e0b,#fbbf24)}
.vp-b.trap{background:rgba(239,68,68,.55)}
.vp-b.prof{background:rgba(34,197,94,.5)}
.vp-b.thin{background:rgba(100,116,139,.35)}
.vp-r.cur .vp-p{color:#fff;font-weight:800}
.vp-r.cur .vp-bw{box-shadow:0 0 0 1px rgba(255,255,255,.5) inset}
.vp-now{position:absolute;top:-2px;bottom:-2px;width:2px;background:#fff;
border-radius:1px;box-shadow:0 0 3px rgba(255,255,255,.7)}
.vp-ft{display:flex;justify-content:space-between;gap:8px;margin:7px 0 0;
font-size:9px;color:var(--faint);font-variant-numeric:tabular-nums}
.vp-ft b{color:#cbd5e1;font-weight:700}
.vp-sum{margin:6px 0 0;font-size:10px;color:#94a3b8;line-height:1.5}
/* ===== AI 分析（圖表下便）===== */
.ai{margin:9px 0 0;padding:8px 11px;background:rgba(91,141,239,.05);
border:1px solid rgba(91,141,239,.18);border-left:3px solid #94a3b8;border-radius:9px;
font-size:11px;line-height:1.55;color:var(--muted,#8a94a6)}
.ai-hd{display:flex;align-items:baseline;justify-content:space-between;gap:8px;margin-bottom:3px}
.ai-t{font-size:11px;font-weight:800;color:var(--text);letter-spacing:.03em;white-space:nowrap}
.ai-v{font-size:12.5px;font-weight:800;white-space:nowrap}
.ai-sc{font-size:10px;font-weight:700;color:var(--faint);white-space:nowrap}
.ai-b{padding:1px 0}
.ai-d{margin-top:4px;font-size:9px;color:var(--faint)}
/* ===== AI 分析 v2 ===== */
.ai-sub{display:flex;gap:10px;margin:5px 0 3px}
.ai-sub-i{flex:1;min-width:0}
.ai-sub-k{display:flex;justify-content:space-between;align-items:baseline;font-size:9.5px;color:var(--faint);margin-bottom:2px}
.ai-sub-k b{font-size:10.5px}
.ai-sub-bar{height:5px;border-radius:3px;background:rgba(148,163,184,.28);overflow:hidden}
.ai-sub-f{display:block;height:100%;border-radius:3px}
.ai-cols{display:flex;gap:12px;margin-top:5px}
.ai-col{flex:1;min-width:0}
.ai-col-h{font-size:10px;font-weight:800;margin-bottom:1px}
.ai-col-p{color:#16a34a}
.ai-col-n{color:#dc2626}
.ai-col div{font-size:10.5px;line-height:1.5}
.ai-mt{margin-top:5px;padding-top:5px;border-top:1px dashed rgba(91,141,239,.25);font-size:10.5px;color:var(--muted,#8a94a6);line-height:1.55}
.ai-mt b{color:var(--text)}
.ai-w{display:inline-flex;align-items:center;gap:4px;font-size:9.5px;font-weight:800;padding:1px 7px;border-radius:99px;vertical-align:1px;margin-left:6px;white-space:nowrap}
.ai-w-r{background:rgba(239,68,68,.16);color:#dc2626}
.ai-w-o{background:rgba(245,158,11,.18);color:#b45309}
.ai-dot{width:7px;height:7px;border-radius:50%;display:inline-block;flex:none}
/* ===== AI 分析 v3：形態/訊號 chips ===== */
.ai-pat{margin-top:4px;font-size:10px;color:var(--muted,#8a94a6);line-height:1.75}
.ai-pat b{color:var(--text)}
.pchip{display:inline-block;padding:0 7px;margin:1px 3px 1px 0;border-radius:99px;font-size:9.5px;font-weight:700;background:rgba(34,197,94,.13);color:#16a34a;white-space:nowrap}
.pchip.dn{background:rgba(239,68,68,.12);color:#dc2626}
.pchip.nt{background:rgba(148,163,184,.16);color:var(--muted,#8a94a6)}
[data-theme="dark"] .pchip{color:#4ade80}
[data-theme="dark"] .pchip.dn{color:#f87171}
[data-theme="dark"] .pchip.nt{color:#94a3b8}

[data-theme="dark"] .ai-col-p{color:#4ade80}
[data-theme="dark"] .ai-col-n{color:#f87171}
[data-theme="dark"] .ai-w-r{color:#fca5a5}
[data-theme="dark"] .ai-w-o{color:#fcd34d}
/* ===== 文字顏色跟主題（inline style 用 var()）===== */
:root{--c-good:#4ade80;--c-lime:#a3e635;--c-warn:#fbbf24;--c-orange:#f59e0b;
--c-bad:#f87171;--c-hot:#ef4444;--c-info:#7dd3fc;--c-bad2:#fca5a5;--c-warn2:#fcd34d}
html[data-theme=light]{--c-good:#15803d;--c-lime:#4d7c0f;--c-warn:#b45309;--c-orange:#c2410c;
--c-bad:#dc2626;--c-hot:#b91c1c;--c-info:#0369a1;--c-bad2:#b91c1c;--c-warn2:#92400e}
/* 淺色主題入面仍然係深色底嘅格仔：文字沿用深色主題色盤 */
html[data-theme=light] :is(.met,.tgt,.mpfd){--text:#e8edf7;--muted:#94a3b8;--faint:#94a3b8;
--line:#2b3650;--green:#22c55e;--red:#ef4444}
html[data-theme=light] :is(.chip.on,.tab.on,.chart-hint){color:#1d4ed8}
html[data-theme=light] #mpfprov .chip.on{color:var(--text)}
html[data-theme=light] .mf-prov{color:var(--text)!important}
html[data-theme=light] :is(.pill,.g-A,.pc-2,.rs-medium){color:#15803d}
html[data-theme=light] :is(.g-B,.pc-1){color:#0369a1}
html[data-theme=light] :is(.g-C,.rs-weak,.mfr-3,.mfr-4){color:#b45309}
html[data-theme=light] :is(.g-D,.mfr-7){color:#b91c1c}
html[data-theme=light] :is(.g-F,.g-q,.mfr-na){color:#475569}
html[data-theme=light] :is(.mfr-1,.mfr-2){color:#15803d}
html[data-theme=light] :is(.mfr-5,.mfr-6){color:#c2410c}
html[data-theme=light] :is(.pc-3,.fvpcx){color:#a21caf}
html[data-theme=light] :is(.rs-strong,.rs-w){color:#6d28d9}
html[data-theme=light] .fl-ex{color:#b91c1c}
html[data-theme=light] .fl-wr{color:#92400e}
html[data-theme=light] .fl-ok{color:#166534}
html[data-theme=light] .ptag{color:#1d4ed8}
html[data-theme=light] .ptag.g-chart{color:#7e22ce}
html[data-theme=light] .ptag.g-breakout{color:#166534}
html[data-theme=light] .ptag.g-volume{color:#0f766e}
html[data-theme=light] .ptag.g-momentum{color:#92400e}
html[data-theme=light] .ptag.g-trend{color:#0369a1}
html[data-theme=light] .ptag.g-ma{color:#475569}
html[data-theme=light] .ptag.g-volatility{color:#b91c1c}
html[data-theme=light] .ptag.g-candle{color:#be185d}
html[data-theme=light] .vp-t{color:#1d4ed8}
html[data-theme=light] .vp-badge.good{color:#166534}
html[data-theme=light] .vp-badge.mid{color:#92400e}
html[data-theme=light] .vp-badge.bad{color:#b91c1c}
html[data-theme=light] .vp-bw{background:rgba(15,23,42,.06)}
html[data-theme=light] .vp-r.cur .vp-p{color:var(--text)}
html[data-theme=light] .vp-r.cur .vp-bw{box-shadow:0 0 0 1px rgba(15,23,42,.45) inset}
html[data-theme=light] .vp-now{background:#0f172a;box-shadow:none}
html[data-theme=light] .vp-ft b{color:var(--text)}
html[data-theme=light] :is(.vp-sum,.ai-sub-k,.ai-sc,.ai-d){color:var(--muted)}
html[data-theme=light] .rg-adv{background:rgba(15,23,42,.04);border-color:var(--line)}


"""

JS = r"""
const $=s=>document.querySelector(s);
let DATA=null,FILTER=localStorage.getItem('ss_filter')||'10p',SORT=(function(){try{var s=JSON.parse(localStorage.getItem('ss_sort'));if(s&&s.key&&isFinite(s.dir))return s;}catch(e){}return {key:'pattern_count',dir:-1};})(),Q='';
let VIEW=localStorage.getItem('ss_view')||'cards';
let CHARTS=new Set(window.__CHARTS__||[]);   // 有官方圖嘅 ticker
const TKEY='ss_theme_v2';  // v2: default 改白色（舊 ss_theme 嘅 dark 唔再讀，避免現存用戶被舊 default 鎖死）
const setTheme=t=>{document.documentElement.dataset.theme=t;localStorage.setItem(TKEY,t)};
setTheme(localStorage.getItem(TKEY)||'light');
if($('#theme'))$('#theme').onclick=()=>setTheme(
  document.documentElement.dataset.theme==='dark'?'light':'dark');
const money=v=>v==null?'—':'$'+(v>=1000?v.toLocaleString('en-US',{maximumFractionDigits:0}):v.toFixed(v<1?4:2));
const pct=v=>v==null?'\u2014':(v>=0?'+':'')+v.toFixed(2)+'%';
const cls=v=>v==null?'':v>=0?'up':'dn';
/* ===== AI 分析 v2：結論＋評分拆解＋利好利淡＋入場距離＋同類排名＋警示燈＋量能 ===== */
function usSubScores(r){
  function cl(v){return Math.max(5,Math.min(98,Math.round(v)));}
  var tr=50;
  if(r.d_ma50!=null)tr+=Math.max(-25,Math.min(25,r.d_ma50*1.1));
  if(r.ds!=null){if(r.ds===0)tr+=10;else if(r.ds<=2)tr+=8;else if(r.ds<=5)tr+=6;else if(r.ds<=10)tr+=4;else if(r.ds>=40)tr-=8;}
  var r3=r.returns&&r.returns['3M'];if(r3!=null)tr+=Math.max(-10,Math.min(10,r3*0.15));
  if(r.from_high!=null&&isFinite(r.from_high))tr+=Math.max(-8,Math.min(8,r.from_high*0.2));
  var mo=50;
  if(r.rsi!=null){var x=+r.rsi;if(x>=55&&x<=70)mo+=12;else if(x>=45&&x<55)mo+=5;else if(x>70&&x<=75)mo+=6;else if(x>75)mo-=10;else if(x>=30)mo-=8;else mo-=4;}
  var mh=r.ohlc&&r.ohlc.mh;
  if(mh&&mh.length){var last=mh[mh.length-1];if(last>0)mo+=8;else if(last<0)mo-=8;}
  var r1=r.returns&&r.returns['1M'];if(r1!=null)mo+=Math.max(-12,Math.min(12,r1*0.25));
  if(r.resonance!=null&&isFinite(r.resonance))mo+=(+r.resonance-50)*0.12;
  var rk=76;
  if(r.atr_pct!=null){var a=+r.atr_pct;if(a<=2)rk+=15;else if(a<=3.5)rk+=8;else if(a<=5)rk+=0;else if(a<=6.5)rk-=12;else rk-=22;}
  if(r.volatility!=null&&isFinite(r.volatility)){var v=+r.volatility;if(v>=80)rk-=12;else if(v>=55)rk-=6;else if(v<=30)rk+=5;}
  if(r.liq==='great')rk+=8;else if(r.liq==='ok')rk+=4;else if(r.liq==='thin')rk-=6;else if(r.liq==='poor')rk-=14;else if(r.liq==='dead')rk-=22;
  return {tr:cl(tr),mo:cl(mo),rk:cl(rk)};
}
function usVolTrend(r){
  var o=r.ohlc;if(!o||!o.v||!o.c||o.v.length<25)return null;
  var v=o.v,c=o.c,n=v.length;
  function avg(arr,a,b){var s=0,k=0;for(var i=a;i<b;i++){var val=arr[i];if(val!=null&&isFinite(val)){s+=val;k++;}}return k?s/k:null;}
  var recent=avg(v,n-5,n),prior=avg(v,n-25,n-5);
  if(!recent||!prior||!prior)return null;
  var dir=(c[n-1]!=null&&c[n-6]!=null&&c[n-6]>0)?((c[n-1]/c[n-6]-1)*100):null;
  return {ratio:recent/prior,dir:dir};
}
var _usRank=null;
function usTypeRank(r){
  if(!_usRank){
    _usRank={};
    var groups={},labels={stock:'股票',etf:'ETF',crypto:'加密貨幣'};
    ((DATA&&DATA.rows)||[]).forEach(function(x){if(x.score==null||x.type==='index')return;var g=x.type||'stock';(groups[g]=groups[g]||[]).push(x);});
    Object.keys(groups).forEach(function(g){
      var arr=groups[g].slice().sort(function(a,b){return (b.score||0)-(a.score||0);});
      arr.forEach(function(x,i){_usRank[x.ticker]={rank:i+1,total:arr.length,glabel:labels[g]||g};});
    });
  }
  return _usRank[r.ticker]||null;
}

function usMacdCross(r){
  var o=r.ohlc;if(!o||!o.m||!o.sg||!o.m.length)return null;
  var n=o.m.length,prev=null;
  for(var i=1;i<n;i++){
    if(o.m[i]==null||o.sg[i]==null||o.m[i-1]==null||o.sg[i-1]==null)continue;
    var cur=o.m[i]>=o.sg[i]?'up':'dn',prv=o.m[i-1]>=o.sg[i-1]?'up':'dn';
    if(cur!==prv)prev={dir:cur,ago:n-1-i};
  }
  return prev;
}
var _usMkt=null;
function usMarket(){
  if(!_usMkt){
    var rs=(DATA&&DATA.rows)||[],tot=0,up=0,ms=[];
    rs.forEach(function(x){
      if(x.type==='index'||x.type==='crypto'||x.cash_like)return;
      if(x.d_ma50!=null){tot++;if(x.d_ma50>0)up++;}
      var v=x.returns&&x.returns['1M'];if(v!=null&&isFinite(v))ms.push(v);
    });
    ms.sort(function(a,b){return a-b;});
    _usMkt={breadth:tot?Math.round(up/tot*100):null,med1m:ms.length?ms[Math.floor(ms.length/2)]:null};
  }
  return _usMkt;
}
var PAT_KEY=['Cup and Handle','Double Bottom','Inverse Head and Shoulders','Bull Flag','Bull Pennant','Triangle Ascending','Rounding Bottom','Triple Bottom','Golden Cross','52-Week High Breakout','Consolidation Breakout','Horizontal S/R Breakout','Three White Soldiers','Wedge Up','Channel Up','Pullback to Support','Morning Star','Bullish Engulfing','Hammer','Piercing Line','Volume Breakout'];

var _sigStats=null;
function sigStats(){if(_sigStats===null){try{_sigStats=window.__SIGSTATS__||null;}catch(e){_sigStats=null;}}return _sigStats;}
// 有歷史統計嘅訊號：按實際 10 日勝率同平均比較，決定放「利好」定「利淡」。
// 相差少過 2 個百分點當冇優勢（留喺原本嗰邊，但講明）；樣本 n<80 唔引用勝率。
function _stItem(side,text,flipText,st,base,w){
  var b=base&&base.win10;
  if(!st||st.win10==null||!st.n10||st.n10<80||b==null)return [side,text,w];
  var lift=st.win10-b,win=Math.round(st.win10),avg=Math.round(b);
  if(Math.abs(lift)<2)return [side,text+' · 歷史同平均差唔多（'+win+'% vs '+avg+'%）',w];
  var s=lift>0?'P':'N';
  return [s,(s===side?text:flipText)+' · 歷史10日升 '+win+'%（平均 '+avg+'%）',Math.min(9,w+(Math.abs(lift)>=5?2:1))];
}
// 收市價有冇真係破咗之前 60 日收市高位（同回測 breakout60 一樣定義）
function _closeBreak(r,ago){
  var c=r.ohlc&&r.ohlc.c;if(!c)return false;
  var i=c.length-1-ago;
  return i>=60&&c[i]>Math.max.apply(null,c.slice(i-60,i));
}
function _patStat(name){
  var bt=(DATA&&DATA.backtest)||{},arr=bt.pattern_stats||bt.top_patterns||[];
  for(var i=0;i<arr.length;i++){if(arr[i].pattern===name)return arr[i];}
  return null;
}
function _patWinTxt(name){
  var s=_patStat(name);
  return s&&s.d10&&s.d10.win!=null?(' · 歷史10日勝率 '+Math.round(s.d10.win)+'%（n='+s.d10.n+'）'):'';
}
function usMa50Cross(r){
  var o=r.ohlc;if(!o||!o.c||!o.s50)return null;
  var c=o.c,s=o.s50,n=c.length,prev=null;
  for(var i=1;i<n;i++){
    if(c[i]==null||s[i]==null||c[i-1]==null||s[i-1]==null)continue;
    var cur=c[i]>=s[i]?'up':'dn',prv=c[i-1]>=s[i-1]?'up':'dn';
    if(cur!==prv)prev={dir:cur,ago:n-1-i};
  }
  return prev;
}
function usObvDivergence(r){
  var o=r.ohlc;if(!o||!o.c||!o.v||o.c.length<70)return null;
  var c=o.c,v=o.v,h=o.h||o.c,l=o.l||o.c,n=c.length,obv=new Array(n),s=0,i;
  for(i=0;i<n;i++){
    if(i>0&&c[i]!=null&&c[i-1]!=null){var d=c[i]-c[i-1];s+=(d>0?1:d<0?-1:0)*(v[i]||0);}
    obv[i]=s;
  }
  var start=n-60,hiIdx=start,loIdx=start;
  for(i=start;i<n;i++){
    if(h[i]!=null&&h[hiIdx]!=null&&h[i]>h[hiIdx])hiIdx=i;
    if(l[i]!=null&&l[loIdx]!=null&&l[i]<l[loIdx])loIdx=i;
  }
  function prevExt(idx,isHi){
    var arr=isHi?h:l,a=Math.max(0,idx-45),b=idx-6,bi=-1;
    if(b<a)return -1;
    for(var j=a;j<=b;j++){if(arr[j]==null)continue;if(bi<0||(isHi?arr[j]>arr[bi]:arr[j]<arr[bi]))bi=j;}
    return bi;
  }
  if(hiIdx>=n-6){
    var ph=prevExt(hiIdx,true);
    if(ph>=0&&h[hiIdx]!=null&&h[ph]!=null&&h[hiIdx]>=h[ph]*0.995&&obv[hiIdx]<obv[ph])return {type:'bear'};
  }
  if(loIdx>=n-6){
    var pl=prevExt(loIdx,false);
    if(pl>=0&&l[loIdx]!=null&&l[pl]!=null&&l[loIdx]<=l[pl]*1.005&&obv[loIdx]>obv[pl])return {type:'bull'};
  }
  return null;
}
/* 優質／偏高：唔追高既係「值得入手 · 優質」（日波幅 ≤4%、距 MA50 ≤8%）
   回測（441 隻 × 110 日）：加呢兩個過濾 → 20 日超額 +1.9% → +4.8%，平均最大回撤 −12% → −8.1% */
function usHot(r){return (r.rsi!=null&&r.rsi>=75)||(r.d_ma50!=null&&r.d_ma50>=25)||(r.atr_pct!=null&&r.atr_pct>=6);}
function usPremium(r){return r.atr_pct!=null&&r.atr_pct<=4&&r.d_ma50!=null&&r.d_ma50<=8;}
function usWorth(r){var s=r.score==null?null:+r.score;return s!=null&&s>=70&&r.type!=='index'&&!usHot(r);}
function usAnalyze(r){
  var s=(r.score==null?null:+r.score);
  var hot=usHot(r);
  var lbl='數據不足',col='var(--muted)';
  if(s!=null){
    if(s>=70){
      if(hot){lbl='強勢但偏追高';col='var(--c-warn)';}
      else if(usPremium(r)){lbl='值得入手 · 優質';col='var(--c-good)';}
      else{lbl='值得入手 · 偏高';col='var(--c-warn)';}
    }
    else if(s>=55){lbl='可分批入手';col='var(--c-warn)';}
    else if(s>=40){lbl='觀望為主';col='var(--c-orange)';}
    else{lbl='暫避';col='var(--c-bad)';}
  }
  if(r.type==='index'){lbl='板塊指數 · 非個股';col='var(--muted)';}
  var pos=[],neg=[];
  var _ss1=sigStats()&&sigStats().us,_sg1=_ss1&&_ss1.signals,_bs1=_ss1&&_ss1.baseline;
  function P(t,w){if(t)pos.push([t,w]);}
  function N(t,w){if(t)neg.push([t,w]);}
  function X(it){(it[0]==='P'?P:N)(it[1],it[2]);}
  if(r.ds!=null){
    if(r.ds<=2){
      var _t0=r.ds===0?'今日創 60 日新高':r.ds+' 日前創 60 日新高';
      X(_stItem('P',_t0,_t0,_closeBreak(r,r.ds)?(_sg1&&_sg1.breakout60):null,_bs1,r.ds===0?9:8));
    }
    else if(r.ds<=10)P(r.ds+' 日前創 60 日新高，趨勢仲新鮮',6);
    else if(r.ds>=40)N('距上次 60 日新高已 '+r.ds+' 日，趨勢轉弱',5);
  }
  if(r.d_ma50!=null){
    if(r.d_ma50>=30)N('距 MA50 '+pct(r.d_ma50)+'，拉得太遠',8);
    else if(r.d_ma50>=18)P('企喺 MA50 之上 '+pct(r.d_ma50)+'，趨勢強',7);
    else if(r.d_ma50>0)P('企喺 MA50 之上 '+pct(r.d_ma50),5);
    else if(r.d_ma50>-12)N('跌穿 MA50 '+pct(r.d_ma50)+'，趨勢偏弱',7);
    else N('跌穿 MA50 '+pct(r.d_ma50)+'，明顯弱勢',9);
  }
  if(r.rsi!=null){
    var _rv='RSI '+(+r.rsi).toFixed(0);
    if(r.rsi>=75)X(_stItem('N',_rv+' 過熱，小心回調',_rv+' 超買區',_sg1&&_sg1.rsi_hi,_bs1,8));
    else if(r.rsi>=55)P('RSI '+(+r.rsi).toFixed(0)+' 偏強',5);
    else if(r.rsi>=30&&r.rsi<45)N('RSI '+(+r.rsi).toFixed(0)+' 偏弱',6);
    else if(r.rsi<30)X(_stItem('P',_rv+' 超賣，或者會有反彈',_rv+' 超賣區',_sg1&&_sg1.rsi_lo,_bs1,4));
  }
  if(r.atr_pct!=null){
    if(r.atr_pct>=6)N('日波幅 '+(+r.atr_pct).toFixed(1)+'% 好大，倉位要細',7);
    else if(r.atr_pct>=3.5)N('日波幅 '+(+r.atr_pct).toFixed(1)+'%，波動偏大',4);
    else if(r.atr_pct<=2)P('日波幅細，幾穩陣',3);
  }
  var y1=r.returns&&r.returns['1Y'];
  if(y1!=null){
    if(y1>=25)P('近 1 年升 '+pct(y1)+'，長線趨勢勁',6);
    else if(y1<=-25)N('近 1 年跌 '+pct(y1)+'，長線仲係弱勢',7);
  }

  var _lbl=r.label_zh;
  if(_lbl==='強勢上升')P('趨勢標籤：強勢上升',6);
  else if(_lbl==='上升趨勢')P('趨勢標籤：上升趨勢',4);
  else if(_lbl==='弱勢下跌')N('趨勢標籤：弱勢下跌',7);
  else if(_lbl==='下跌趨勢')N('趨勢標籤：下跌趨勢',5);
  var _mc=usMacdCross(r);
  if(_mc&&_mc.ago<=10){
    var _mu=_mc.dir==='up',_tm='MACD 剛'+(_mu?'金叉':'死叉')+'（'+_mc.ago+' 日前）';
    X(_stItem(_mu?'P':'N',_tm,_tm,_sg1&&(_mu?_sg1.macd_up:_sg1.macd_dn),_bs1,6));
  }
  if(r.w52_high!=null&&r.w52_low!=null&&r.price!=null&&r.w52_high>r.w52_low){
    var _wp=Math.round((r.price-r.w52_low)/(r.w52_high-r.w52_low)*100);
    if(_wp>=92)P('貼近 52 週高位（分位 '+_wp+'%）',5);
    else if(_wp<=15)N('處於 52 週低位區（分位 '+_wp+'%）',5);
  }
  if(r.resonance!=null&&isFinite(r.resonance)){
    if(r.resonance>=80)P('多指標共振強（'+Math.round(r.resonance)+'）',4);
    else if(r.resonance<=25)N('指標共振好弱（'+Math.round(r.resonance)+'）',4);
  }
  var _pc=(r.patterns||[]).length;
  if(_pc>=15)P('形態勁多（'+_pc+' 個），多重買入確認',6);
  else if(_pc>=8)P('形態偏多（'+_pc+' 個）',4);
  else if(_pc<=2&&s!=null&&s<55)N('形態得 '+_pc+' 個，冇乜買入訊號',5);
  var _r1m=r.returns&&r.returns['1M'],_mkt=usMarket();
  if(_r1m!=null&&_mkt.med1m!=null){
    var _rs=_r1m-_mkt.med1m;
    if(_rs>=8)P('近 1 個月勁過大市中位數 '+pct(_rs),4);
    else if(_rs<=-8)N('近 1 個月弱過大市中位數 '+pct(_rs),4);
  }

  var _m50=usMa50Cross(r);
  if(_m50&&_m50.ago<=10){
    var _au=_m50.dir==='up',_ta=(_au?'啱啱站上':'啱啱跌穿')+' MA50（'+_m50.ago+' 日前）';
    X(_stItem(_au?'P':'N',_ta,_ta,_sg1&&(_au?_sg1.ma50_up:_sg1.ma50_dn),_bs1,_au?5:6));
  }
  var _obv=usObvDivergence(r);
  if(_obv){
    var _ob=_obv.type==='bear',_to=_ob?'量價背離：股價貼近高位但 OBV 冇跟上':'量價底背離：股價新低但 OBV 企穩';
    X(_stItem(_ob?'N':'P',_to,_to,_sg1&&(_ob?_sg1.obv_bear:_sg1.obv_bull),_bs1,_ob?6:5));
  }
  var vt=usVolTrend(r);
  if(vt&&vt.dir!=null){
    var rt=vt.ratio.toFixed(1)+'x';
    if(vt.ratio>=1.5&&vt.dir>0)P('近 5 日量能 '+rt+'，買盤湧入',6);
    else if(vt.ratio>=1.5&&vt.dir<0)N('近 5 日放量 '+rt+' 仲跌，小心出貨',6);
    else if(vt.ratio<=0.6&&vt.dir>0)N('成交量縮到得返 '+rt+'，升勢冇量支持',4);
    else if(vt.ratio<=0.6&&vt.dir<=0)P('縮量企穩，沽壓減輕',3);
  }
  function top2(a){a.sort(function(x,y){return y[1]-x[1];});return a.slice(0,2).map(function(c){return c[0];});}
  var subs=usSubScores(r),warn=null,flg=r.flags||[],i;
  for(i=0;i<flg.length;i++){if(flg[i][0]==='extreme'){warn={t:'極端警示',lvl:'r'};break;}}
  if(!warn&&r.atr_pct!=null&&r.atr_pct>=6.5)warn={t:'高波動',lvl:'r'};
  if(!warn&&hot)warn={t:'過熱',lvl:'o'};
  if(!warn&&subs.rk<35)warn={t:'高波動',lvl:'o'};
  if(!warn&&(r.liq==='poor'||r.liq==='dead'||(r.liq==='thin'&&subs.rk<55)))warn={t:'流動性低',lvl:'o'};
  return {lbl:lbl,col:col,pos:top2(pos),neg:top2(neg),subs:subs,warn:warn,vt:vt};
}
function usPanelHtml(r){
  if(r.cash_like){
    return '<div class="ai"><div class="ai-hd"><span class="ai-t">🤖 AI 分析</span><span class="ai-v" style="color:var(--muted)">現金類</span><span class="ai-sc">年化波幅 '+(+r.volatility).toFixed(1)+'%</span></div>'+
      '<div class="ai-mt">股價幾乎只跟短期利率慢慢升，RSI、趨勢評分同止蝕目標都唔適用，所以唔評分。</div>'+
      '<div class="ai-d">按公開資料整理，僅供參考 · 不是投資建議</div></div>';
  }
  var v=usAnalyze(r);
  if(!v.pos.length&&!v.neg.length&&r.score==null)return '';
  function subCol(x){return x>=65?'var(--c-good)':x>=45?'var(--c-orange)':'var(--c-hot)';}
  function subItem(k,x){return '<div class="ai-sub-i"><div class="ai-sub-k"><span>'+k+'</span><b style="color:'+subCol(x)+'">'+x+'</b></div><div class="ai-sub-bar"><i class="ai-sub-f" style="width:'+x+'%;background:'+subCol(x)+'"></i></div></div>';}
  var warnHtml=v.warn?'<span class="ai-w ai-w-'+v.warn.lvl+'"><i class="ai-dot" style="background:'+(v.warn.lvl==='r'?'#ef4444':'#f59e0b')+'"></i>'+v.warn.t+'</span>':'';
  var h='<div class="ai" style="border-left-color:'+v.col+'">';
  h+='<div class="ai-hd"><span class="ai-t">🤖 AI 分析'+warnHtml+'</span><span class="ai-v" style="color:'+v.col+'">'+v.lbl+'</span><span class="ai-sc">'+(r.score==null?'':('評分 '+(+r.score).toFixed(0)+(r.grade?' / '+r.grade:'')))+'</span></div>';
  h+='<div class="ai-sub">'+subItem('趨勢',v.subs.tr)+subItem('動能',v.subs.mo)+subItem('抗風險',v.subs.rk)+'</div>';
  var _ps=r.patterns||[],_key=PAT_KEY.filter(function(n){return _ps.indexOf(n)>=0;}).slice(0,4),_since=r.pattern_since||{};
  if(_key.length){
    h+='<div class="ai-pat"><b>形態</b>（'+_ps.length+' 個利好）';
    _key.forEach(function(n){
      var _age=_since[n],_ttl=(n+_patWinTxt(n)+(_age!=null?('｜首見 '+_age+' 日前'):'' )).replace(/"/g,'&quot;');
      h+='<span class="pchip" title="'+_ttl+'">▲ '+pzh(n)+(_age>=1?(' · '+_age+'日前'):'')+'</span>';
    });
    h+='</div>';
  }

  h+='<div class="ai-cols"><div class="ai-col"><div class="ai-col-h ai-col-p">▲ 利好</div>';
  h+=(v.pos.length?v.pos.map(function(t){return '<div>· '+t+'</div>';}).join(''):'<div>—</div>');
  h+='</div><div class="ai-col"><div class="ai-col-h ai-col-n">▼ 利淡</div>';
  h+=(v.neg.length?v.neg.map(function(t){return '<div>· '+t+'</div>';}).join(''):'<div>—</div>');
  h+='</div></div>';
  var metas=[];
  if(r.stop&&r.t1&&r.price&&r.stop<r.price){
    var _sd=(1-r.stop/r.price)*100;
    metas.push('入場距離：止蝕 <b>'+pct((r.stop/r.price-1)*100)+'</b> · 目標1 <b>'+pct((r.t1/r.price-1)*100)+'</b>'+(_sd>0?(' · 每 1% 風險倉位 ≤'+Math.min(100,Math.round(100/_sd))+'%'):''));
  }
  var rk2=usTypeRank(r);
  if(rk2&&rk2.total>=5)metas.push('同類排名 <b>第 '+rk2.rank+' / '+rk2.total+'</b>（'+rk2.glabel+' · 按評分）');
  else if(r.rank!=null&&r.type!=='index')metas.push('全體排名 <b>第 '+r.rank+' / '+DATA.scored+'</b>');
  var _br=usMarket().breadth;
  if(_br!=null)metas.push('大市廣度：<b>'+_br+'%</b> 股票企喺 MA50 之上');
  if(v.vt&&v.vt.ratio>=1.5)metas.push('近 5 日量能 <b>'+v.vt.ratio.toFixed(1)+'x</b>（對比之前 4 週均量）');
  if(metas.length)h+='<div class="ai-mt">'+metas.join('<br>')+'</div>';
  var _us=sigStats()&&sigStats().us,_wd=_us&&_us.window;
  h+='<div class="ai-d">AI 按技術指標整理，僅供參考 · 不是投資建議'+(_wd?('<br>歷史勝率只用 '+_wd[0]+' 至 '+_wd[1]+' 嘅訊號計（唔夠 1 年）'):'')+'</div></div>';
  return h;
}
window.usPanelHtml=usPanelHtml;



const SCACHE=new Map();
function fvQ(tk){ return (window.__LIVEQ__&&window.__LIVEQ__[tk])||null; }
/* 「好睇」嘅軸刻度（Finviz 用整數級距，例如 40 點一格），唔會出現 648.82 呢種怪數 */
function fvStep(span,want){
  const raw=Math.abs(span)/(want||8)||1;
  const p=Math.pow(10,Math.floor(Math.log(raw)/Math.LN10));
  const n=raw/p, m=n<=1?1:n<=2?2:n<=2.5?2.5:n<=4?4:n<=5?5:n<=8?8:10;
  return m*p;
}
function fvNum(v,big){
  if(v==null||!isFinite(v))return '—';
  if(big||Math.abs(v)>=1000)return Math.round(v).toLocaleString('en-US');
  return v.toFixed(2);
}
function fvVol(v){
  if(!v)return '—';
  function f(x,u){ const r=x>=100?0:x>=10?1:2; return String(parseFloat(x.toFixed(r)))+u; }
  return v>=1e9?f(v/1e9,'B'):v>=1e6?f(v/1e6,'M'):v>=1e3?f(v/1e3,'K'):String(Math.round(v));
}
/* ==============================================================
   Finviz 版面日線圖（本地 SVG）
   --------------------------------------------------------------
   card  ：932×438  = 2.128:1（同 Finviz 縮圖比例一樣）
   wide  ：1400×467 = 3.00:1（同 Finviz 大圖比例一樣）
   排版跟 Finviz：
     · 頂左  Dec 23  O… H… L… C…  Vol…        ← 已完成交易日（評分基準日）
     · 頂右  即時漲跌（同卡片 header 同一個數）
     · 左上  SMA 20 / SMA 50 / SMA 200 圖例（Finviz 格式＋配色）
     · 主圖  K 線＋均線＋形態線；右邊價位軸（整數級距、細灰字）
     · 黃籤  即時價（Finviz 一樣），另加一條黃色虛線
     · 左邊  成交量刻度；底 月份刻度
   ============================================================== */
function finvizSvg(ohlc,row,wide,bars){
  if(!ohlc||!ohlc.c||ohlc.c.length<3) return '<span class="sp-empty">—</span>';
  const WF=!!wide;
  const SMAON=!!window.__SMA__;   // 均線：預設關（用戶嫌亂）
  const W=WF?1400:932, H=WF?467:438;
  const PX0=WF?78:64, PX1=WF?1330:862;
  const PY0=SMAON?(WF?96:96):(WF?56:58), PY1=WF?372:352;   // 冇圖例就收上去，K 線高啲
  const VY0=WF?386:364, VY1=WF?436:410;
  const MONY=WF?458:430;
  const FS=WF?15:13;              // 標頭／圖例字
  const FA=WF?14:12;              // 軸字
  const C=ohlc.c, HH=ohlc.h||C, LL=ohlc.l||C, O=ohlc.o||C, V=ohlc.v||[];
  const S20=ohlc.s20||[], S50=ohlc.s50||[], S200=ohlc.s200||[], T=ohlc.t||[];
  const nAll=C.length;
  const tk=row&&row.ticker?String(row.ticker):'';
  const q=fvQ(tk);
  const liveP=q&&isFinite(q.p)?q.p:null;

  /* 最近 N 根（預設 90 ≈ 5 個月；大圖可揀 1M/3M/6M/全部） */
  /* 卡片：預設 90 根（≈5 個月，Finviz 感）；用戶喺大圖揀過範圍就一齊跟 */
  const _GV=parseInt((function(){try{return localStorage.getItem('ss_mbars')||''}catch(e){return ''}})()||'',10);
  const NB=bars>0?Math.min(bars,260):(isFinite(_GV)&&_GV>0?Math.min(_GV,260):90);
  let from=Math.max(0,nAll-NB);
  for(let j=nAll-1;j>from;j--){
    const a=C[j-1],b=C[j];
    if(a>0&&b>0&&(b/a>3||a/b>3)){ if(nAll-j>=15) from=j; break; }
  }
  const n=nAll-from;
  const PLVL = WF ? 'all' : (window.__PATLVL__||'main');
  const key='fv2|'+W+'|'+tk+'|'+C[0]+':'+C[nAll-1]+':'+n+'|'+(liveP||'')+'|'+PLVL+'|'+(SMAON?1:0)+'|'+
            ((row&&row.patterns?row.patterns.join(','):''));
  if(SCACHE.has(key))return SCACHE.get(key);

  /* 只按 K 線定 y 範圍（Finviz 一樣：均線出界就剪走） */
  let hi=-1e9,lo=1e9;
  for(let i=from;i<nAll;i++){ if(HH[i]>hi)hi=HH[i]; if(LL[i]<lo)lo=LL[i]; }
  if(liveP!=null){ if(liveP>hi)hi=liveP; if(liveP<lo)lo=liveP; }   // 即時價一定喺框內
  const pad=(hi-lo)*0.05||1; hi+=pad; lo-=pad;
  const span=(hi-lo)||1;
  const y=v=>PY0+((hi-v)/span)*(PY1-PY0);
  const step=(PX1-PX0)/n;
  const X=i=>PX0+step*(i+0.5);
  const bw=Math.max(1.4,Math.min(9,step*0.68));
  let g='';

  /* ---- 橫格線＋右邊價位軸（整數級距）---- */
  const st=fvStep(span,WF?9:8);
  let tickVals=[];
  for(let v=Math.ceil(lo/st)*st; v<=hi+1e-9; v+=st) tickVals.push(v);
  tickVals.forEach(function(v){
    const yy=y(v);
    g+='<line x1="'+PX0+'" y1="'+yy.toFixed(1)+'" x2="'+PX1+'" y2="'+yy.toFixed(1)+
       '" stroke="#eef1f5" stroke-width="1"/>';
    const dec=st>=10?0:st>=1?1:2;
    const lbl=Math.abs(v)>=1000?Math.round(v).toLocaleString('en-US'):v.toFixed(dec);
    g+='<text x="'+(PX1+8)+'" y="'+(yy+FA*0.35).toFixed(1)+'" fill="#98a2b3" font-size="'+FA+
       '" font-family="ui-monospace,Menlo,monospace">'+lbl+'</text>';
  });
  g+='<line x1="'+PX1+'" y1="'+PY0+'" x2="'+PX1+'" y2="'+PY1+'" stroke="#e6e9ef" stroke-width="1"/>';

  /* ---- 形態線（畫喺 K 線下面）---- */
  const POPTS = {top:PY0, bot:PY1, fs:FS+1, level:PLVL, tagY:null};
  if(row&&typeof window.patOverlay==='function'){
    const ov=window.patOverlay(ohlc,row,X,y,n,Object.assign({},POPTS,{labels:false}));
    if(ov&&ov.svg)g+=ov.svg;
  }

  /* ---- K 線（Finviz 綠升紅跌）---- */
  for(let i=0;i<n;i++){
    const j=from+i, cx=X(i), col=C[j]>=O[j]?'#159c3a':'#d62728';
    const yo=y(O[j]), yc=y(C[j]);
    const top=Math.min(yo,yc), bh=Math.max(1.2,Math.abs(yc-yo));
    g+='<line x1="'+cx.toFixed(1)+'" y1="'+y(HH[j]).toFixed(1)+'" x2="'+cx.toFixed(1)+
       '" y2="'+y(LL[j]).toFixed(1)+'" stroke="'+col+'" stroke-width="1"/>';
    g+='<rect x="'+(cx-bw/2).toFixed(1)+'" y="'+top.toFixed(1)+'" width="'+bw.toFixed(1)+
       '" height="'+bh.toFixed(1)+'" fill="'+col+'"/>';
  }

  /* ---- 均線（Finviz 配色：SMA20 紅／SMA50 橙／SMA200 黃，出界就剪）---- */
  function maLine(arr,col){
    let seg=[];const out=[];
    for(let i=0;i<n;i++){
      const v=arr[from+i];
      if(v==null||!isFinite(v)||v>hi||v<lo){
        if(seg.length>1)out.push(seg.join(' '));
        seg=[];continue;
      }
      seg.push(X(i).toFixed(1)+','+y(v).toFixed(1));
    }
    if(seg.length>1)out.push(seg.join(' '));
    return out.map(p=>'<polyline points="'+p+'" fill="none" stroke="'+col+
      '" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round"/>').join('');
  }
  const MA20='#d6336c', MA50='#f08c00', MA200='#b8a400';
  if(SMAON){ g+=maLine(S200,MA200); g+=maLine(S50,MA50); g+=maLine(S20,MA20); }

  /* ---- 即時價：黃色虛線＋右邊黃籤（Finviz 一樣做法）---- */
  const lastC=C[nAll-1], lastO=O[nAll-1]!=null?O[nAll-1]:lastC;
  const tagP=liveP!=null?liveP:lastC;
  const ly=Math.max(PY0+FA*0.8,Math.min(PY1-FA*0.6,y(tagP)));
  if(liveP!=null){
    g+='<line x1="'+PX0+'" y1="'+ly.toFixed(1)+'" x2="'+PX1+'" y2="'+ly.toFixed(1)+
       '" stroke="#e0a800" stroke-width="1.1" stroke-dasharray="5 4" opacity=".9"/>';
  }
  const TAGW=WF?76:66, TAGH=WF?26:24;
  g+='<rect x="'+(PX1+2)+'" y="'+(ly-TAGH/2).toFixed(1)+'" width="'+TAGW+'" height="'+TAGH+
     '" rx="2" fill="#f7e04b" stroke="#caa400" stroke-width="1"/>';
  g+='<text x="'+(PX1+6)+'" y="'+(ly+TAGH*0.28).toFixed(1)+'" fill="#141414" font-size="'+(WF?16:15)+
     '" font-weight="700" font-family="ui-monospace,Menlo,monospace">'+fvNum(tagP,Math.abs(tagP)>=1000)+'</text>';

  /* ---- 成交量（刻度喺左邊，同 Finviz 一樣）---- */
  let vmax=0;
  for(let i=from;i<nAll;i++){const v=V[i]||0; if(v>vmax)vmax=v;}
  vmax=vmax||1;
  for(let i=0;i<n;i++){
    const j=from+i, v=V[j]||0;
    if(!v)continue;
    const vy=VY1-(v/vmax)*(VY1-VY0)*0.96;
    g+='<rect x="'+(X(i)-bw/2).toFixed(1)+'" y="'+vy.toFixed(1)+'" width="'+bw.toFixed(1)+
       '" height="'+(VY1-vy).toFixed(1)+'" fill="'+(C[j]>=O[j]?'#8fca9f':'#eb9b9b')+'"/>';
  }
  g+='<line x1="'+PX0+'" y1="'+VY1+'" x2="'+PX1+'" y2="'+VY1+'" stroke="#e6e9ef" stroke-width="1"/>';
  const vst=fvStep(vmax,WF?4:3);
  for(let v=vst;v<=vmax*1.02;v+=vst){
    const yy=VY1-(v/vmax)*(VY1-VY0)*0.96;
    g+='<text x="'+(PX0-8)+'" y="'+(yy+FA*0.35).toFixed(1)+'" fill="#98a2b3" font-size="'+(FA-1)+
       '" text-anchor="end" font-family="ui-monospace,Menlo,monospace">'+fvVol(v)+'</text>';
  }

  /* ---- 月份刻度（同 Finviz：貼住軸、細字）---- */
  const mon=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  let seen={};
  for(let i=0;i<n;i++){
    const j=from+i, d=T[j]!=null?String(T[j]):'';
    if(!d)continue;
    const mm=d.split('-')[0];
    if(seen[mm])continue;
    seen[mm]=1;
    g+='<text x="'+X(i).toFixed(1)+'" y="'+MONY+'" fill="#98a2b3" font-size="'+(FA+1)+
       '" text-anchor="middle" font-family="ui-monospace,Menlo,monospace">'+(mon[parseInt(mm,10)-1]||mm)+'</text>';
  }

  /* ---- 頂：OHLC 標頭行（已完成交易日）＋右邊即時漲跌 ---- */
  const d0=T[nAll-1]!=null?String(T[nAll-1]):'';
  let dTxt='';
  if(d0){const p=d0.split('-'); dTxt=(mon[parseInt(p[0],10)-1]||p[0])+' '+p[1];}
  const dc=lastC>=lastO?'#159c3a':'#d62728';
  const vLast=V[nAll-1];
  g+='<text x="'+PX0+'" y="'+(FS+9)+'" font-size="'+FS+'" font-weight="700" '+
     'font-family="ui-monospace,Menlo,monospace" fill="#5a6675">'+
     '<tspan fill="#334155">'+(dTxt||'—')+'</tspan>'+
     '<tspan fill="#98a2b3">  O </tspan><tspan fill="'+dc+'">'+fvNum(lastO,lastO>=1000)+'</tspan>'+
     '<tspan fill="#98a2b3">  H </tspan><tspan fill="'+dc+'">'+fvNum(HH[nAll-1],HH[nAll-1]>=1000)+'</tspan>'+
     '<tspan fill="#98a2b3">  L </tspan><tspan fill="'+dc+'">'+fvNum(LL[nAll-1],LL[nAll-1]>=1000)+'</tspan>'+
     '<tspan fill="#98a2b3">  C </tspan><tspan fill="'+dc+'">'+fvNum(lastC,lastC>=1000)+'</tspan>'+
     '<tspan fill="#98a2b3">  Vol </tspan><tspan fill="'+dc+'">'+fvVol(vLast)+'</tspan></text>';

  const prev=q&&isFinite(q.pc)?q.pc:(C[nAll-2]!=null?C[nAll-2]:lastC);
  const chg=tagP-prev, pct=prev?(chg/prev*100):0;
  const cc=chg>=0?'#159c3a':'#d62728';
  g+='<text x="'+PX1+'" y="'+(FS+9)+'" fill="'+cc+'" font-size="'+(FS+2)+'" font-weight="700" '+
     'text-anchor="end" font-family="ui-monospace,Menlo,monospace">'+
     (liveP!=null?'':'(收市) ')+(chg>=0?'+':'-')+fvNum(Math.abs(chg),false)+
     ' ('+(pct>=0?'+':'-')+Math.abs(pct).toFixed(2)+'%)</text>';

  /* ---- 左上 SMA 圖例（Finviz 格式："SMA 20 : 664.00"）---- */
  const leg=[['SMA 20',S20,MA20],['SMA 50',S50,MA50],['SMA 200',S200,MA200]];
  if(SMAON) leg.forEach(function(it,k2){
    const v=it[1]&&it[1][nAll-1];
    const txt=it[0]+' : '+(v==null||!isFinite(v)?'n/a':fvNum(v,Math.abs(v)>=1000));
    g+='<text x="'+PX0+'" y="'+(FS*2+22+k2*(FS+7))+'" fill="'+it[2]+'" font-size="'+FS+
       '" stroke="#fff" stroke-width="3" paint-order="stroke" '+
       'font-family="ui-monospace,Menlo,monospace">'+txt+'</text>';
  });

  /* ---- 最後：形態文字（S/R、頸線、POC）畫喺最上層 ---- */
  if(row&&typeof window.patOverlay==='function'){
    const ov2=window.patOverlay(ohlc,row,X,y,n,Object.assign({},POPTS,
      {labels:true, labelsOnly:true, tagY:ly,
        legendBand: SMAON?{x1:PX0+FS*13}:null}));
    if(ov2&&ov2.svg)g+=ov2.svg;
  }

  const svg='<svg class="finviz'+(WF?' wide':'')+'" viewBox="0 0 '+W+' '+H+
            '" style="width:100%;height:auto;display:block" xmlns="http://www.w3.org/2000/svg">'+
            '<rect x="0" y="0" width="'+W+'" height="'+H+'" fill="#fff"/>'+g+'</svg>';
  SCACHE.set(key,svg);return svg;
}
function sparkSvg(ohlc, big, wide, row){
  if(wide)big=true;   // wide = 同官方圖同一個比例
  if(!ohlc||!ohlc.c||ohlc.c.length<3)
    return '<span class="sp-empty">—</span>';
  const WD=wide?466:(big?240:92), HT=wide?219:(big?66:34);
  const MR=wide?50:0, PW=WD-MR;          // MR = 右側價格軸闊度
  const _pk=(row&&row.patterns?row.patterns.join(','):'')+'|'+((row&&row.prof&&row.prof.poc)||'');
  const k=(wide?'w':'')+WD+'|'+ohlc.c[0]+':'+ohlc.c[ohlc.c.length-1]+':'+ohlc.c.length+'|'+_pk;
  if(SCACHE.has(k))return SCACHE.get(k);

  // 大圖用最近 90 根（每根 ~2.6px，睇得清楚）；細圖用全部
  const nAll=ohlc.c.length;
  let from=big?Math.max(0,nAll-90):0;
  // 極端跳價（合股／舊價位，例如 SXTC 由 536,000 跌到 0.71）→ 只畫最後一次 3 倍跳價之後
  for(let j=nAll-1;j>from;j--){
    const _a=ohlc.c[j-1],_b=ohlc.c[j];
    if(_a>0&&_b>0&&(_b/_a>3||_a/_b>3)){ if(nAll-j>=15) from=j; break; }
  }
  const n=nAll-from;
  const C=ohlc.c,HH=ohlc.h,LL=ohlc.l,O=ohlc.o,S20=ohlc.s20,S50=ohlc.s50;

  let hi=-1e9,lo=1e9;
  for(let i=from;i<nAll;i++){
    if(HH[i]>hi)hi=HH[i];
    if(LL[i]<lo)lo=LL[i];
  }
  const span=(hi-lo)||1;
  const padT=big?4:2, padB=big?4:2;
  const y=v=>padT+((hi-v)/span)*(HT-padT-padB);
  const X=x=>4+((PW-8)/n)*(x+0.5);   // 每根中心
  const bw=Math.max(1.4,((PW-8)/n)*0.68);

  let g='';

  // 由高到低嘅淡格線（大圖才有）
  if(big){
    for(let q=1;q<=3;q++){
      const yy=(padT+(HT-padT-padB)*(q/4)).toFixed(1);
      g+='<line x1="0" y1="'+yy+'" x2="'+PW+'" y2="'+yy+'" stroke="#1e293b" stroke-width=".7"/>';
    }
  }

  // 右側價格軸（wide 先有 —— 官方圖本身就係咁）
  if(wide){
    const fmt=v=>v>=1000?v.toLocaleString('en-US',{maximumFractionDigits:0}):v.toFixed(2);
    for(let q=0;q<=4;q++){
      const val=hi-(hi-lo)*(q/4), yy=y(val).toFixed(1);
      g+='<line x1="0" y1="'+yy+'" x2="'+PW+'" y2="'+yy+'" stroke="#1e293b" stroke-width=".7"/>';
      g+='<text x="'+(PW+6)+'" y="'+(+yy+3.5).toFixed(1)+'" fill="#64748b" font-size="10" '+
         'font-family="ui-monospace,Menlo,monospace">'+fmt(val)+'</text>';
    }
    const lastO=O&&O[nAll-1]!=null?O[nAll-1]:C[nAll-1], lc=C[nAll-1], ly=y(lc).toFixed(1);
    g+='<rect x="'+(PW+2)+'" y="'+(+ly-9)+'" width="'+(MR-8)+'" height="18" rx="3" fill="'+
       (lc>=lastO?'#22c55e':'#ef4444')+'"/>';
    g+='<text x="'+(PW+6)+'" y="'+(+ly+4)+'" fill="#fff" font-size="10" font-weight="700" '+
       'font-family="ui-monospace,Menlo,monospace">'+fmt(lc)+'</text>';
  }

  // 形態線（三角／楔形／通道／雙底頂／頭肩／支持阻力）—— 同大圖同一套幾何
  if(row&&typeof window.patOverlay==='function'){
    const ov=window.patOverlay(ohlc,row,X,y,n,{top:padT,bot:HT-padB,labels:!!wide,fs:wide?9:8});
    if(ov&&ov.svg)g+=ov.svg;
  }

  // K 線
  for(let i=0;i<n;i++){
    const j=from+i;
    const cx=X(i);
    const o=O&&O[j]!=null?O[j]:C[j];
    const up=C[j]>=o;
    const col=up?'#22c55e':'#ef4444';
    const yo=y(o), yc=y(C[j]);
    const top=Math.min(yo,yc), bh=Math.max(big?1.2:1, Math.abs(yc-yo));
    g+='<line x1="'+cx.toFixed(1)+'" y1="'+y(HH[j]).toFixed(1)+'" x2="'+cx.toFixed(1)+
       '" y2="'+y(LL[j]).toFixed(1)+'" stroke="'+col+'" stroke-width="'+(big?'.85':'.6')+
       '" opacity=".55"/>';
    g+='<rect x="'+(cx-bw/2).toFixed(1)+'" y="'+top.toFixed(1)+'" width="'+bw.toFixed(1)+
       '" height="'+bh.toFixed(1)+'" fill="'+col+'" opacity=".9"/>';
  }

  // SMA 線（大圖才有；超出範圍唔畫，避免壓縮 K 線）
  function ma(arr,color,wd){
    if(!arr)return '';
    let pts=[];
    for(let i=0;i<n;i++){
      const v=arr[from+i];
      if(v==null||v<lo*0.985||v>hi*1.015)continue;
      pts.push(X(i).toFixed(1)+','+y(v).toFixed(1));
    }
    if(pts.length<3)return '';
    return '<polyline points="'+pts.join(' ')+'" fill="none" stroke="'+color+
           '" stroke-width="'+wd+'" opacity=".92" stroke-linejoin="round"/>';
  }
  if(big){
    g+=ma(S50,'#fbbf24','1.15');
    g+=ma(S20,'#f472b6','1.15');
  }

  // 收盤價線（細圖主要靠呢條睇形狀）
  let pts=[];
  for(let i=0;i<n;i++) pts.push(X(i).toFixed(1)+','+y(C[from+i]).toFixed(1));
  g+='<polyline points="'+pts.join(' ')+'" fill="none" stroke="#5b8def" '+
     'stroke-width="'+(big?'1.5':'1.1')+'" opacity=".95" stroke-linejoin="round"/>';

  // 最後一點
  const lx=X(n-1).toFixed(1), ly2=y(C[nAll-1]).toFixed(1);
  g+='<circle cx="'+lx+'" cy="'+ly2+'" r="'+(big?'2.6':'1.6')+'" fill="#5b8def"/>';

  const svg= wide
    ? '<svg class="spark-lg" viewBox="0 0 '+WD+' '+HT+'" '+
      'style="width:100%;height:auto;display:block" xmlns="http://www.w3.org/2000/svg">'+g+'</svg>'
    : '<svg class="'+(big?'spark-lg':'spark')+'" viewBox="0 0 '+WD+' '+HT+
      '" width="'+WD+'" height="'+HT+'" preserveAspectRatio="none">'+g+'</svg>';
  SCACHE.set(k,svg);return svg;
}
function sc(v){return v>=78?'var(--green)':v>=68?'var(--cyan)':v>=55?'var(--amber)':'var(--red)'}
function gcls(g){return (g==='A'||g==='B'||g==='C'||g==='D'||g==='F')?g:'q'}
function filtered(){
  let o=DATA.rows||[];
  // 有打搜尋字 → 喺全部 437 隻入面搵，唔受「10+ 形態」等 chip 限制
  // （唔然新上市股票例如 ANT 只有兩三個形態，會搵唔到）
  if(!Q){
  if(FILTER==='10p')o=o.filter(r=>(r.pattern_count||0)>=10);
  // 值得入手：評分 ≥70、唔係指數、未過熱（RSI<75、距 MA50 <25%、ATR% <6）
  else if(FILTER==='worth')o=o.filter(usWorth);
  // 精選 15：優質之中，評分最高 15 隻
  else if(FILTER==='top15')o=o.filter(r=>usWorth(r)&&usPremium(r)).sort((a,b)=>(+b.score)-(+a.score)).slice(0,15);
  // MACD 柱狀 < 0：MACD 線低於訊號線（柱狀 histogram 為負），短線偏淡
  else if(FILTER==='macdneg')o=o.filter(function(r){var mh=r&&r.ohlc&&r.ohlc.mh;return !!mh&&mh.length&&mh[mh.length-1]!=null&&mh[mh.length-1]<0;});
  }
  if(Q){
    const qn=(Q.normalize?Q.normalize('NFKC'):Q).toLowerCase().trim();
    const qc=qn.replace(/\s+/g,'');
    o=o.filter(function(r){
      var al=(typeof ALIAS!=='undefined'&&ALIAS[(r.ticker||'').split('.')[0].toUpperCase()])||[];
      var hay=((r.ticker||'')+' '+(r.name||'')+' '+al.join(' '));
      hay=(hay.normalize?hay.normalize('NFKC'):hay).toLowerCase();
      return hay.indexOf(qn)>=0||hay.replace(/\s+/g,'').indexOf(qc)>=0;
    });
  }
  const k=SORT.key,d=SORT.dir;
  const arr=[...o].sort((a,b)=>{
    let x=a[k],y=b[k];
    if(x==null&&y==null)return 0;
    if(x==null)return 1;if(y==null)return -1;
    if(typeof x==='string')return x.localeCompare(y)*d;
    return (x-y)*d;
  });
  // 置頂：ACWI、LIST20778 排頭兩位（搜尋時唔置頂；唔符合篩選條件就唔出）
  const PIN=['ACWI','LIST20778'];
  if(Q){          // 代號完全匹配排第一
    const qx=(Q.normalize?Q.normalize('NFKC'):Q).toLowerCase().trim();
    const i=arr.findIndex(r=>(r.ticker||'').toLowerCase()===qx);
    if(i>0)arr.unshift(arr.splice(i,1)[0]);
  }
  if(Q) return arr;                       // 搵緊嘢 → 淨係出搜索結果（ACWI／LIST20778 唔出）
  const byT={}; for(const r of o) byT[r.ticker]=r;
  const pin=PIN.map(t=>byT[t]).filter(Boolean);
  const rest=arr.filter(r=>PIN.indexOf(r.ticker)<0);
  return pin.concat(rest);

}
// 形態名 → 分類（用嚟上色）
var PGRP = {
  'chart':['Triangle','Wedge','Channel','Cup and Handle','Double Bottom','Double Top',
    'Bull Flag','Bull Pennant','Rounding Bottom','Head and Shoulders','Flag','Pennant',
    'Rectangle','Ascending','Descending','Symmetrical'],
  'breakout':['Breakout','52-Week','Consolidation','Horizontal S/R','Keltner','Squeeze'],
  'volume':['OBV','A/D','VPT','Volume','Accumulation'],
  'momentum':['MACD','RSI','Stochastic','Momentum','ADX','Parabolic','Positive'],
  'trend':['Uptrend','Downtrend','Higher Highs','Lower Highs','Price Rising','Price Above'],
  'ma':['MA ','Moving Average','Golden Cross','Death Cross','EMA','Above 20','Above 50','Bullish Alignment'],
  'volatility':['ATR','Bollinger','Volatility'],
  'candle':['Hammer','Engulfing','Harami','Morning Star','Evening Star','Doji',
    'Three White','Three Black','Piercing','Dark Cloud','Marubozu']
};
function pgrp(name){
  for(var k in PGRP){
    var arr=PGRP[k];
    for(var i=0;i<arr.length;i++){
      if(String(name).toLowerCase().indexOf(arr[i].toLowerCase())>=0)return k;
    }
  }
  return 'ma';
}
var PZH = {
  "Triangle Ascending":"\u4e0a\u5347\u4e09\u89d2\u5f62",
  "Horizontal S/R Breakout":"\u6c34\u5e73\u963b\u529b\u7a81\u7834",
  "Wedge Up":"\u4e0a\u5347\u6954\u5f62",
  "Channel Up":"\u4e0a\u5347\u901a\u9053",
  "Cup and Handle":"\u676f\u67c4\u5f62\u614b",
  "Double Bottom":"\u96d9\u5e95",
  "Inverse Head and Shoulders":"\u982d\u80a9\u5e95",
  "Bull Flag":"\u725b\u65d7",
  "Bull Pennant":"\u725b\u4e09\u89d2\u65d7",
  "Rounding Bottom":"\u5713\u5e95",
  "Triple Bottom":"\u4e09\u5e95",
  "Golden Cross":"\u9ec3\u91d1\u4ea4\u53c9",
  "Price Above MAs":"\u50f9\u683c\u5728\u5747\u7dda\u4e4b\u4e0a",
  "MA Bullish Alignment":"\u5747\u7dda\u591a\u982d\u6392\u5217",
  "EMA Crossover":"\u0045\u004d\u0041\u0020\u4ea4\u53c9",
  "MACD Bullish":"\u004d\u0041\u0043\u0044\u0020\u504f\u591a",
  "MACD Crossover":"\u004d\u0041\u0043\u0044\u0020\u91d1\u53c9",
  "MACD Histogram Rising":"\u004d\u0041\u0043\u0044\u0020\u67f1\u72c0\u9ad4\u8d70\u5f37",
  "RSI Bullish":"\u0052\u0053\u0049\u0020\u504f\u591a",
  "RSI Breakout":"\u0052\u0053\u0049\u0020\u7a81\u7834",
  "Stochastic Bullish":"\u004b\u0044\u0020\u504f\u591a",
  "ADX Strong Uptrend":"\u0041\u0044\u0058\u0020\u5f37\u52e2\u4e0a\u5347",
  "Higher Highs Higher Lows":"\u9ad8\u4f4e\u9ede\u540c\u6b65\u4e0a\u79fb",
  "Parabolic SAR Bullish":"\u0053\u0041\u0052\u0020\u504f\u591a",
  "Volume Breakout":"\u6210\u4ea4\u91cf\u7a81\u7834",
  "OBV Rising":"\u004f\u0042\u0056\u0020\u4e0a\u5347",
  "A/D Bullish":"\u0041\u002f\u0044\u0020\u7dda\u504f\u591a",
  "VPT Bullish":"\u0056\u0050\u0054\u0020\u504f\u591a",
  "Bollinger Squeeze Breakout":"\u5e03\u6797\u6536\u7a84\u7a81\u7834",
  "Keltner Breakout":"\u80af\u7279\u7d0d\u901a\u9053\u7a81\u7834",
  "ATR Expansion":"\u0041\u0054\u0052\u0020\u64f4\u5f35",
  "Bullish Engulfing":"\u770b\u6f32\u541e\u6c92",
  "Morning Star":"\u65e9\u6668\u4e4b\u661f",
  "Hammer":"\u9318\u982d",
  "Three White Soldiers":"\u7d05\u4e09\u5175",
  "Bullish Harami":"\u770b\u6f32\u5b55\u7dda",
  "Piercing Line":"\u66d9\u5149\u521d\u73fe",
  "52-Week High Breakout":"\u0035\u0032\u0020\u9031\u65b0\u9ad8\u7a81\u7834",
  "Consolidation Breakout":"\u76e4\u6574\u7a81\u7834",
  "Pullback to Support":"\u56de\u8e29\u652f\u6490",
  "Uptrend":"\u4e0a\u5347\u8da8\u52e2",
  "Price Rising":"\u50f9\u683c\u4e0a\u5347",
  "Above 20 MA":"\u7ad9\u4e0a\u0020\u0032\u0030\u0020\u65e5\u7dda",
  "Above 50 MA":"\u7ad9\u4e0a\u0020\u0035\u0030\u0020\u65e5\u7dda",
  "Positive Momentum":"\u6b63\u5411\u52d5\u80fd",
};
function pzh(n){ return PZH[n] || n; }

function patList(r){
  var ps=r.patterns||[];
  if(!ps.length)return '';
  var h='<div class="patl" data-pc="'+ps.length+'">'+
    '<div class="patl-hd"><span class="patl-arw">\u25b6</span>'+
    '\u5f62\u614b\u6e05\u55ae ('+ps.length+')</div><div class="patl-body">';
  for(var i=0;i<ps.length;i++){
    h+='<span class="ptag g-'+pgrp(ps[i])+'" title="'+ps[i]+'">'+pzh(ps[i])+'</span>';
  }
  h+='</div></div>';
  return h;
}

function tdxWrap(r){
  var o = r.ohlcLive||r.ohlc;
  if(r.cash_like || !o || !o.tb || o.tb.length < 5) return '';
  var cur = o.tb[o.tb.length-1];
  // 面板係白底 → 用深色字
  var c = cur==null ? '#64748b' : cur>=90 ? '#dc2626' : cur>=70 ? '#b45309' :
          cur<=20 ? '#0369a1' : cur<=40 ? '#4d7c0f' : '#15803d';
  var lbl = cur==null ? '\u2014' : cur>=90 ? '\u8d85\u8cb7' :
            cur<=20 ? '\u8d85\u8ce3' : cur<=40 ? '\u4f4e\u4f4d' : '\u4e2d\u6027';
  return '<div class="fvmw tbmw">'+
    '<div class="fvml"><span style="color:#15803d"><i style="background:#22c55e"></i>\u9802\u5e95</span>'+
      '<span style="opacity:.55"><i style="background:#e2e8f0"></i>YJD</span>'+
      '<span style="opacity:.55"><i style="background:#fbbf24"></i>趨勢</span>'+
      '<span style="opacity:.55"><i style="background:#a855f7"></i>\u9802\u90e8</span>'+
      '<span style="margin-left:auto;color:'+c+';font-weight:800">'+
        (cur==null?'\u2014':cur.toFixed(1))+' <span style="opacity:.7">'+lbl+'</span></span></div>'+
    tdxPanel(o, 96)+'</div>';
}

function profPanel(r){
  var pf=r.prof;
  if(r.cash_like||!pf)return '';
  if(pf.distorted)return '<div class="vp"><div class="vp-hd"><span class="vp-t">籌碼分布</span></div>'+
    '<div class="vp-sum">過去 '+((r.ohlc&&r.ohlc.c)||[]).length+' 日最高價係現價 10 倍以上（暴跌或者合股調整），舊價位冇參考價值，所以籌碼分布同動能圖唔顯示。</div></div>';
  if(!pf.vp||!pf.vp.length)return '';
  var vp=pf.vp, price=r.price;
  var MOB = window.innerWidth <= 560;
  if(MOB && vp.length > 12){
    // 手機版：20 箱 → 12 箱（相鄰兩箱合併，成交量相加）
    var m12=[];
    for(var b=0;b<vp.length;b+=2){
      var a=vp[b], z=vp[b+1]||vp[b];
      m12.push([a[0], z[1], a[2]+(z[2]||0)]);
    }
    vp=m12;
  }
  var mx=0; for(var i=0;i<vp.length;i++){if(vp[i][2]>mx)mx=vp[i][2];}
  if(mx<=0)return '';

  // 搵現價落喺邊個箱
  var ci=-1;
  for(var i=0;i<vp.length;i++){if(price>=vp[i][0]&&price<=vp[i][1]){ci=i;break;}}
  if(ci<0) ci = price<vp[0][0] ? 0 : vp.length-1;

  var bcls,blbl;
  if(pf.trapped>=60){bcls='bad';blbl=pf.trapped.toFixed(0)+'% \u5957\u7262';}
  else if(pf.trapped>=35){bcls='mid';blbl=pf.trapped.toFixed(0)+'% \u5957\u7262';}
  else {bcls='good';blbl=pf.trapped.toFixed(0)+'% \u5957\u7262';}

  var h='<div class="vp"><div class="vp-hd">'+
    '<span class="vp-t">籌碼分布 · '+((r.ohlc&&r.ohlc.c)||[]).length+'日</span>'+
    '<span class="vp-badge '+bcls+'">'+blbl+'</span></div>';

  // 由上而下畫（高價喺上）
  h+='<div class="vp-rows">';
  for(var i=vp.length-1;i>=0;i--){
    var lo=vp[i][0], hi=vp[i][1], v=vp[i][2];
    var w=(v/mx*100).toFixed(1);
    var isPoc = Math.abs(lo-pf.poc)<1e-6 || (pf.poc>=lo&&pf.poc<=hi);
    var mid=(lo+hi)/2;
    var cls = isPoc?'poc':(mid>price?'trap':(mid<price?'prof':'thin'));
    h+='<div class="vp-r'+(i===ci?' cur':'')+'" title="'+money(lo)+'\u2013'+money(hi)+' \u00b7 '+v.toFixed(1)+'%">'+
      '<span class="vp-p">'+money(mid)+'</span>'+
      '<span class="vp-bw"><span class="vp-b '+cls+'" style="width:'+w+'%"></span>'+
      (i===ci?'<span class="vp-now" style="left:'+Math.min(98,Math.max(0,(price-lo)/(hi-lo||1)*100)).toFixed(0)+'%"></span>':'')+
      '</span></div>';
  }
  h+='</div>';

  // 底線資料
  h+='<div class="vp-ft">'+
    '<span>\u5e73\u5747\u6210\u672c <b>'+money(pf.ac)+'</b> ('+(pf.ac_dist==null?'\u2014':pct(pf.ac_dist))+')</span>'+
    '<span>POC <b>'+money(pf.poc)+'</b></span>'+
    '<span>\u96c6\u4e2d\u5ea6 <b>'+(pf.conc*100).toFixed(0)+'</b></span></div>';

  h+='<div class="vp-sum">'+pf.label+'</div>';
  h+='</div>';
  return h;
}

function fmtDV(v){
  if(v==null)return '\u2014';
  if(v>=1e9)return '$'+(v/1e9).toFixed(1)+'B';
  if(v>=1e6)return '$'+(v/1e6).toFixed(1)+'M';
  if(v>=1e3)return '$'+(v/1e3).toFixed(0)+'K';
  return '$'+v.toFixed(0);
}
function atrCol(a){
  if(a==null)return 'var(--faint)';
  if(a>=10)return 'var(--c-hot)'; if(a>=6)return 'var(--c-orange)';
  if(a>=3)return 'var(--c-lime)'; return 'var(--c-good)';
}
function drawRegime(){
  var R=DATA.regime; if(!R)return;
  var p=R.pct50, cls=p>=60?'good':p>=40?'mid':'bad';
  var adv = p>=60?'\u9806\u98a8\uff1a\u53ef\u4ee5\u8ffd\u7a81\u7834\uff0c\u6b63\u5e38\u5009\u4f4d'
          : p>=40?'\u4e2d\u6027\uff1a\u53ea\u8cb7\u6709 MA50 \u652f\u6490\u5605\u56de\u8abf\uff0c\u5009\u4f4d\u6e1b\u534a'
          : '逆風：減少倉位、只揀最強 10%，等 MA50 回升至 40% 以上再加大';
  var el=document.getElementById('regime');
  if(!el)return;
  el.innerHTML='<div class="regime '+cls+'"><span class="rg-dot"></span>'+
    '<div class="rg-main"><div class="rg-t">\u5e02\u5834\u74b0\u5883\uff1a'+R.name+'</div>'+
      '<div class="rg-s">'+R.n+' 隻美股及 ETF · 中位 3 個月回報 '+
      pct(R.med3)+'</div></div>'+
    '<div class="rg-bars">'+
      '<div class="rg-b"><div class="rg-bv" style="color:'+(R.up>=55?'var(--c-good)':'var(--c-bad)')+'">'+
        R.up.toFixed(0)+'%</div><div class="rg-bk">\u4eca\u65e5\u4e0a\u5347</div></div>'+
      '<div class="rg-b"><div class="rg-bv" style="color:'+(p>=60?'var(--c-good)':p>=40?'var(--c-warn)':'var(--c-bad)')+'">'+
        p.toFixed(0)+'%</div><div class="rg-bk">\u7ad9\u4e0a MA50</div></div>'+
      '<div class="rg-b"><div class="rg-bv" style="color:'+(R.pct200>=60?'var(--c-good)':R.pct200>=40?'var(--c-warn)':'var(--c-bad)')+'">'+
        R.pct200.toFixed(0)+'%</div><div class="rg-bk">\u7ad9\u4e0a MA200</div></div>'+
    '</div><div class="rg-adv">'+adv+'</div></div>';
}

function dragonPanel(r, HH){
  var o=r.ohlc;
  if(r.cash_like||!o||!o.c||o.c.length<30)return '';
  if(r.prof&&r.prof.distorted)return '';   // 呢個指標跟股價放大，舊價位失真就唔畫
  var C=o.c, Hi=o.h||C, Lo=o.l||C, n=C.length, i, k;
  var rsv=[], d1=[], d2=[], m5=[];
  for(i=0;i<n;i++){
    var ll=Infinity, hh=-Infinity;
    for(k=Math.max(0,i-29);k<=i;k++){ if(Lo[k]<ll)ll=Lo[k]; if(Hi[k]>hh)hh=Hi[k]; }
    var sp=(hh-ll)||1e-9;
    rsv.push((C[i]-ll)/sp*100);
  }
  for(i=0;i<n;i++){
    if(i<2){d1.push(null);continue;}
    d1.push((rsv[i]*C[i]+rsv[i-1]*C[i-1]+rsv[i-2]*C[i-2])/3);
  }
  for(i=0;i<n;i++)d2.push(d1[i]!=null&&d1[i]>10?d1[i]/2:0);
  for(i=0;i<n;i++){
    if(i<4){m5.push(null);continue;}
    m5.push((d2[i]+d2[i-1]+d2[i-2]+d2[i-3]+d2[i-4])/5);
  }
  var mx=0; for(i=0;i<n;i++){if(d2[i]>mx)mx=d2[i]; if(m5[i]!=null&&m5[i]>mx)mx=m5[i];}
  if(!(mx>0))mx=1;
  var W=466, X0=33, H2=HH||64, base=H2-6;
  var dx=(W-X0-34)/Math.max(1,n-1);
  var h='<svg viewBox="0 0 466 '+H2+'" style="width:100%;display:block" xmlns="http://www.w3.org/2000/svg">';
  h+='<line x1="'+X0+'" y1="'+base+'" x2="'+(W-34)+'" y2="'+base+'" stroke="rgba(148,163,184,.35)" stroke-width="1"/>';
  var bw=Math.max(1.2,dx*0.62);
  for(i=0;i<n;i++){
    if(!(d2[i]>0))continue;
    var yy=base-d2[i]/mx*(H2-8);
    h+='<rect x="'+(X0+dx*i-bw/2).toFixed(1)+'" y="'+yy.toFixed(1)+'" width="'+bw.toFixed(1)+'" height="'+(base-yy).toFixed(1)+'" fill="#ef4444" opacity=".75"/>';
  }
  var pts=[];
  for(i=0;i<n;i++)if(m5[i]!=null)pts.push((pts.length?'L':'M')+(X0+dx*i).toFixed(1)+' '+(base-m5[i]/mx*(H2-8)).toFixed(1));
  if(pts.length)h+='<path d="'+pts.join('')+'" fill="none" stroke="#fbbf24" stroke-width="1.8"/>';
  h+='<text x="4" y="'+(base-(H2-8)+7)+'" fill="#94a3b8" font-size="9">'+mx.toFixed(0)+'</text>';
  h+='<text x="4" y="'+(base+10)+'" fill="#64748b" font-size="9">0</text>';
  h+='</svg>';
  var cur2=d2[n-1], curMa=m5[n-1];
  return '<div class="fvmw tbmw">'
    +'<div class="fvml"><span><i style="background:#ef4444"></i>動能強弱</span>'
    +'<span style="opacity:.7">龍頭之神（TDX 動能副圖）</span>'
    +'<span><i style="background:#fbbf24"></i>均線(5)</span>'
    +'<span style="margin-left:auto;font-weight:800">今:'+(cur2||0).toFixed(1)+' · 均線 '+(curMa==null?'—':curMa.toFixed(1))+'</span></div>'
    +h+'</div>';
}
/* 437 張 SVG 一次過畫會食爆記憶體（尤其手機）→ 用 IntersectionObserver 逐張畫。
   冇 IntersectionObserver（舊瀏覽器／jsdom）就全部即刻畫，功能唔會少。 */
var __io=null;
function lazyCharts(){
  var host=$('#body'); if(!host)return;
  var nodes=host.querySelectorAll('.fvsvg[data-lazy]');
  if(!nodes.length)return;
  var byTk={};
  (window.__CARDS__||[]).forEach(function(r){ if(r&&r.ticker)byTk[r.ticker]=r; });
  function fill(el){
    var tk=el.getAttribute('data-lazy'), r=byTk[tk];
    if(!r)return;
    el.removeAttribute('data-lazy');
    el.innerHTML=finvizSvg(r.ohlcLive||r.ohlc,r);
    var _q=(window.__LIVEQ__||{})[tk];
    if(_q) el.setAttribute('data-lp',String(_q.p));
  }
  if(typeof IntersectionObserver!=='function'){
    for(var i=0;i<nodes.length;i++)fill(nodes[i]);
    return;
  }
  if(__io)__io.disconnect();
  __io=new IntersectionObserver(function(es){
    for(var i=0;i<es.length;i++){ if(es[i].isIntersecting){ fill(es[i].target); __io.unobserve(es[i].target); } }
  },{rootMargin:'400px 0px'});
  for(var j=0;j<nodes.length;j++)__io.observe(nodes[j]);
}
function patCap(r){
  if(typeof window.patTags!=='function')return '';
  var t=window.patTags(r);
  if(!t.length)return '';
  return '<div class="fvpat">'+t.map(function(x){return '<span>'+x+'</span>';}).join('')+
    '<span class="fvpat-k">\u85cd\uff1d\u8da8\u52e2\u7dda \u00b7 \u7dd1\uff1d\u652f\u6301 \u00b7 \u7d05\uff1d\u963b\u529b \u00b7 \u6a59\uff1d\u9838\u7dda</span></div>';
}
function drawCards(rows){
  window.__CARDS__=rows;   // lazyCharts() 要用返同一批 row
  const t0=performance.now();
  let h='<div class="fvgrid">';
  for(const r of rows){
    const tk=r.ticker||'', has=CHARTS.has(tk);
    const pc=r.pattern_count||0;
    var lvl='';
    if(r.flags){for(var fi=0;fi<r.flags.length;fi++){if(r.flags[fi][0]==='extreme'){lvl=' danger';break;}}}
    if(!lvl&&r.flags){for(var fj=0;fj<r.flags.length;fj++){if(r.flags[fj][0]==='warn'){lvl=' warn';break;}}}
    h+='<div class="fvcard'+lvl+'" data-chart="'+tk+'"><div class="fvhd">'+
      '<span class="fvtk">'+tk+'</span>'+
      (r.cash_like?'':'<span class="g g-'+gcls(r.grade)+'">'+(r.grade||'?')+'</span>')+
      (r.cash_like?'':'<span class="fvpcx">'+pc+' 形態</span>')+
      (r.new_listing?'<span class="fvnew" title="上市得 '+(r.bars||'?')+' 個交易日，MA200／52 週形態未齊">\u65b0\u4e0a\u5e02</span>':'')+
      '<span class="fvnm" title="'+(r.name||'')+'">'+(r.name||'')+'</span>'+
      '<span class="fvpx">'+money(r.price)+'</span>'+
      '<span class="fvch '+cls(r.change_pct)+'">'+pct(r.change_pct)+'</span>'+
      (r.score==null?'<span class="fvsc" style="color:var(--faint)">'+(r.cash_like?'現金類':'—')+'</span>'
        :'<span class="fvsc" style="color:'+sc(r.score)+'">'+r.score.toFixed(0)+'</span>')+
    '</div>';
    // 走勢圖：本地 SVG（同 latest.json 同一支 K 線）＋形態線，唔再用 Finviz 圖
    h+='<div class="fvwrap" data-chart="'+tk+'" role="button" tabindex="0" '+
       'aria-label="\u653e\u5927 '+tk+' \u5716\u8868">'+
       '<div class="fvsvg" data-lazy="'+tk+'">'+
         '<span class="fvsvg-hint">\u25b6 \u8d70\u52e2\u5716</span></div>'+
       '<span class="fvzoom" aria-hidden="true">'+
         '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" '+
         'stroke-width="2.4" stroke-linecap="round"><circle cx="10.5" cy="10.5" r="6.5"/>'+
         '<path d="M15.5 15.5L21 21M10.5 7.5v6M7.5 10.5h6"/></svg></span>'+
       '</div>'+ patCap(r)+
       '<div class="fvmw">'+
         '<div class="fvml"><span><i class="m"></i>MACD</span>'+
         '<span><i class="s"></i>Signal</span><span><i class="h"></i>Histogram</span>'+
         '<span style="margin-left:auto">(12,26,9) \u00b7 \u6700\u5f8c 80 \u65e5</span></div>'+
         macdPanel((r.ohlcLive||r.ohlc)&&(r.ohlcLive||r.ohlc).m, (r.ohlcLive||r.ohlc)&&(r.ohlcLive||r.ohlc).sg, (r.ohlcLive||r.ohlc)&&(r.ohlcLive||r.ohlc).mh, (r.ohlcLive||r.ohlc)&&(r.ohlcLive||r.ohlc).t, 88)+
       '</div>'+
       tdxWrap(r);
    // AI 分析（圖表下便）
    h+=usPanelHtml(r);
    // 大資金（龍頭之神）
    h+=dragonPanel(r, 64);
    // ===== 交易決策五指標 =====
    h+='<div class="metrics">';
    h+='<div class="met"><div class="met-k">A. \u6d41\u52d5\u6027</div>'+
       '<div class="met-v" style="color:'+(r.liq==='great'?'#4ade80':r.liq==='ok'?'#a3e635':
         r.liq==='thin'?'#fbbf24':r.liq==='poor'?'#f87171':'#ef4444')+'">'+
       (r.liq_lbl||'\u2014')+'</div>'+
       '<div class="met-s">'+(r.dv==null?'—':fmtDV(r.dv)+'/日')+'</div></div>';
    var na = r.cash_like || r.type==='index';
    var tmC='#4ade80',tmL='好';
    if(r.d_ma50!=null){
      if(r.d_ma50>=30){tmC='#ef4444';tmL='\u904e\u71b1';}
      else if(r.d_ma50>=18){tmC='#f59e0b';tmL='\u504f\u9ad8';}
      else if(r.d_ma50<=-12){tmC='#7dd3fc';tmL='\u8d85\u8dcc';}
    }
    if(r.cash_like){
      ['B. 時機','C. 新鮮度','D. 止蝕'].forEach(function(k){
        h+='<div class="met"><div class="met-k">'+k+'</div><div class="met-v" style="color:var(--faint)">—</div>'+
           '<div class="met-s">現金類不適用</div></div>';
      });
    }else{
    h+='<div class="met"><div class="met-k">B. 時機</div>'+
       '<div class="met-v" style="color:'+tmC+'">'+tmL+'</div>'+
       '<div class="met-s">\u8dddMA50 '+(r.d_ma50==null?'\u2014':pct(r.d_ma50))+'</div></div>';
    var fC = r.ds==null?'var(--faint)':r.ds<=2?'#4ade80':r.ds<=5?'#86efac':
             r.ds<=10?'#a3e635':r.ds<=25?'#fbbf24':'#f87171';
    var fSub = r.ds==null?'\u2014':r.ds===0?'今日 60 日新高':
               r.ds<=2?'剛創 60 日新高':r.ds<=10?'\u4ef2\u65b0\u9bae':
               r.ds<=25?'\u958b\u59cb\u820a':'\u5df2\u8001\u5316';
    h+='<div class="met"><div class="met-k">C. \u65b0\u9bae\u5ea6</div>'+
       '<div class="met-v" style="color:'+fC+'">'+(r.ds==null?'\u2014':r.ds+'\u65e5')+'</div>'+
       '<div class="met-s">'+fSub+'</div></div>';
    h+='<div class="met"><div class="met-k">D. \u6b62\u8755</div>'+
       '<div class="met-v" style="color:#f87171">'+money(r.stop)+'</div>'+
       '<div class="met-s">'+(r.stop?'蝕 '+pct((r.stop/r.price-1)*100):(na?'指數不適用':'—'))+'</div></div>';
    }
    h+='</div>';

    // 止蝕 → 目標
    if(r.stop&&r.t1&&r.t2&&r.stop<r.price&&r.t2>r.price){
      var lo=r.stop,hi=r.t2,sp2=hi-lo;
      var pP=((r.price-lo)/sp2*100),p1=((r.t1-lo)/sp2*100);
      h+='<div class="tgt"><div class="tgt-tr">'+
        '<span style="color:#f87171"><svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" style="vertical-align:-1px"><circle cx="12" cy="12" r="9"/><path d="M6 6l12 12"/></svg> \u6b62\u8755 '+money(r.stop)+
          ' <span style="opacity:.8">('+pct((r.stop/r.price-1)*100)+')</span></span>'+
        '<span style="color:#4ade80"><svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" style="vertical-align:-1px"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4"/></svg> '+money(r.t1)+' / '+money(r.t2)+
          ' <span style="opacity:.8">('+pct((r.t1/r.price-1)*100)+' / '+pct((r.t2/r.price-1)*100)+')</span></span>'+
        '</div><div class="tgt-bar">'+
        '<div class="tgt-mk" style="left:'+pP.toFixed(1)+'%"></div>'+
        '<div class="tgt-mk" style="left:'+p1.toFixed(1)+'%;background:#14b8a6"></div>'+
        '</div><div class="tgt-lbl"><span>'+money(r.stop)+'</span>'+
        '<span style="color:var(--text);font-weight:800">\u73fe\u50f9 '+money(r.price)+'</span>'+
        '<span>'+money(r.t2)+'</span></div></div>';
    }

    // 籌碼分布
    h+=profPanel(r);

    // 形態清單（可摺疊）
    h+=patList(r);

    // 警告旗
    h+='<div class="flags">';
    h+='<span class="fl" style="background:rgba(255,255,255,.06);color:'+atrCol(r.atr_pct)+'">'+
       '\u65e5\u6ce2\u5e45 '+(r.atr_pct==null?'\u2014':r.atr_pct.toFixed(1)+'%')+'</span>';
    if(r.rsi!=null&&!r.cash_like)h+='<span class="fl" style="background:rgba(255,255,255,.06);color:'+
       (r.rsi>=80?'var(--c-bad2)':r.rsi>=72?'var(--c-warn2)':r.rsi<=30?'var(--c-info)':'var(--faint)')+'">RSI '+
       r.rsi.toFixed(0)+'</span>';
    var flg=r.flags||[];
    for(var fk=0;fk<flg.length;fk++){
      h+='<span class="fl '+(flg[fk][0]==='extreme'?'fl-ex':'fl-wr')+'">'+
         (flg[fk][0]==='extreme'?"\u2717 ":"! ")+flg[fk][1]+'</span>';
    }
    if(!flg.length)h+='<span class="fl fl-ok">\u2713 \u5187\u8b66\u544a</span>';
    h+='</div>';
    h+='</div>';
  }
  h+='</div><div class="fvperf">\u986f\u793a '+rows.length+' / '+NSTOCK+
     ' \u96bb'+(NIDX?'\uff08\uff0b'+NIDX+' \u677f\u584a\u6307\u6578\uff09':'')+
     ' \u00b7 '+Math.round(performance.now()-t0)+' ms'+
     ' \u00b7 \u672c\u5730 SVG \u8d70\u52e2\u5716'+
     '</div>';
  $('#body').innerHTML=h;
  $('#body').classList.add('cards');
  lazyCharts();
  document.querySelectorAll('#body .fvwrap').forEach(w=>{
    var go=function(ev){ev.stopPropagation();
      if(typeof openFinviz==='function')openFinviz(w.dataset.chart);};
    w.addEventListener('click',go);
    w.addEventListener('keydown',function(ev){
      if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();go(ev);}});
  });

  document.querySelectorAll('#body .fvcard').forEach(c=>{
    c.onclick=()=>openChart(c.dataset.chart);
    // 形態清單：撳標題摺疊，唔開大圖
    c.querySelectorAll('.patl-hd').forEach(hd=>{
      hd.onclick=ev=>{ ev.stopPropagation();
        hd.parentElement.classList.toggle('open'); };
    });
    c.querySelectorAll('.ai').forEach(p=>{p.onclick=ev=>ev.stopPropagation();});
  });
}

var NSTOCK=(window.__DATA__&&(window.__DATA__.rows||[]).filter(r=>r.type!=='index').length)||0;
var NIDX=(window.__DATA__&&(window.__DATA__.rows||[]).length-NSTOCK)||0;
function draw(){
  const rows=filtered();
  window.__NROWS__=rows.length;window.__ROWS__=rows;if(window.__qUI)window.__qUI();
  if(!rows.length){
    $('#body').innerHTML='<div style="padding:40px;text-align:center;color:var(--faint)">'
      +(Q?('搵唔到「<b style="color:var(--text)">'+Q.replace(/[&<>]/g,'')+'</b>」'
        +'<div style="margin-top:8px;font-size:11.5px">試下代號（例如 AAPL）或者公司名一部分</div>'
        +'<button type="button" class="chip" id="qempty" style="margin-top:13px">✕ 清除搜尋</button>')
        :'冇符合條件嘅股票')+'</div>';
    const _qe=$('#qempty');
    if(_qe)_qe.onclick=function(){
      const _i=$('#q'); if(_i)_i.value='';
      Q='';
      try{const _u=new URL(location.href);_u.searchParams.delete('q');
        history.replaceState(null,'',_u.pathname+(_u.search||'')+_u.hash);}catch(e){}
      draw(); if(_i)_i.focus();
    };
    return}
  if(VIEW==='cards'){drawCards(rows);return}
  $('#body').classList.remove('cards');
  const ar=k=>SORT.key===k?(SORT.dir<0?' \u25be':' \u25b4'):'';
  let h='<table><thead><tr>'+
    '<th data-s="ticker">\u516c\u53f8'+ar('ticker')+'</th>'+
    '<th data-s="price">\u80a1\u50f9'+ar('price')+'</th>'+
    '<th data-s="change_pct">\u4e00\u65e5'+ar('change_pct')+'</th>'+
    '<th class="ch-col">走勢 90日</th>'+
    '<th data-s="pattern_count">\u5f62\u614b'+ar('pattern_count')+'</th>'+
    '<th data-s="resonance">\u5171\u632f'+ar('resonance')+'</th>'+
    '<th data-s="score">\u7e3d\u5206'+ar('score')+'</th>'+
    '<th data-s="grade">\u7b49\u7d1a'+ar('grade')+'</th></tr></thead><tbody>';
  for(const r of rows){
    const pc=r.pattern_count||0;
    const pcls=pc>=20?'pc-3':pc>=15?'pc-2':pc>=10?'pc-1':'pc-0';
    const rs=r.resonance_hit?r.resonance_hit.length:0;
    const lvl=r.resonance_level||'none';
    const w=r.weighted_resonance;
    const wd=w!=null&&Math.abs(w-Math.round(rs/8*100))>=3;
    h+='<tr data-t="'+(r.ticker||'')+'"><td><div class="tk">'+(r.ticker||'')+'</div>'+
      '<div class="nm" title="'+(r.name||'')+'">'+(r.name||'')+
        (r.new_listing?'<span class="fvnew tbl" title="上市得 '+(r.bars||'?')+' 個交易日，MA200／52 週形態未齊">\u65b0\u4e0a\u5e02</span>':'')+'</div></td>'+

      '<td>'+money(r.price)+'</td>'+
      '<td class="'+cls(r.change_pct)+'">'+pct(r.change_pct)+'</td>'+
      '<td class="ch-col"><div class="chwrap" data-chart="'+(r.ticker||'')+'" title="撳一下睇完整 K 線圖">'+
      sparkSvg(r.ohlc,true,false,r)+'<span class="ch-zoom">\u2922</span></div></td>'+
      '<td><span class="pc '+pcls+'">'+pc+'</span></td>'+
      '<td><span class="rs"><span class="rs-n rs-'+lvl+'">'+rs+'/8</span>'+
      (wd?'<b class="rs-w">W'+w+'</b>':'')+'</span></td>'+
      (r.score==null?'<td style="color:var(--faint)">'+(r.cash_like?'現金類':'—')+'</td><td>—</td></tr>'
        :'<td style="font-weight:800;color:'+sc(r.score)+'">'+r.score.toFixed(0)+'</td>'+
         '<td><span class="g g-'+gcls(r.grade)+'">'+(r.grade||'?')+'</span></td></tr>');
  }
  h+='</tbody></table><div style="padding:9px 13px;font-size:11px;color:var(--faint);'+
     'border-top:1px solid var(--line)">\u986f\u793a '+rows.length+' / '+NSTOCK+
     ' \u96bb'+(NIDX?'\uff08\uff0b'+NIDX+' \u677f\u584a\u6307\u6578\uff09':'')+'</div>';
  $('#body').innerHTML=h;
  document.querySelectorAll('thead th[data-s]').forEach(th=>{
    th.onclick=()=>{const k=th.dataset.s;
      if(SORT.key===k)SORT.dir*=-1;else SORT={key:k,dir:(k==='ticker'||k==='grade')?1:-1};
      draw();};
  });
}
/* 舊版 chip（已刪）留喺 localStorage 嘅值 → 回落 10p */
if(!document.querySelector('.chip[data-f="'+FILTER+'"]')){FILTER='10p';
  try{localStorage.setItem('ss_filter',FILTER)}catch(e){}}
document.querySelectorAll('.chip[data-f]').forEach(b=>{
  b.classList.toggle('on', b.dataset.f===FILTER);
  b.onclick=()=>{document.querySelectorAll('.chip[data-f]').forEach(x=>x.classList.remove('on'));
    b.classList.add('on');FILTER=b.dataset.f;
    localStorage.setItem('ss_filter',FILTER);draw();};
});
(function(){
  var sel=document.getElementById('sssSort');
  if(!sel)return;
  var OPTS=[['pattern_count','\u5f62\u614b\u6578\u91cf'],['score','\u7e3d\u5206'],
            ['price','\u80a1\u50f9'],['change_pct','\u4e00\u65e5\u5347\u8dcc'],
            ['from_high','距高位'],
            ['atr_pct','\u65e5\u6ce2\u5e45'],['ticker','\u4ee3\u865f']];
  sel.innerHTML=OPTS.map(function(o){return '<option value="'+o[0]+'">'+o[1]+'</option>';}).join('');
  if(!OPTS.some(function(o){return o[0]===SORT.key;}))SORT.key='pattern_count';
  sel.value=SORT.key;
  sel.onchange=function(){
    SORT={key:sel.value,dir:(sel.value==='ticker'?1:-1)};
    localStorage.setItem('ss_sort',JSON.stringify(SORT));draw();
  };
})();
document.querySelectorAll('.viewtog button').forEach(b=>{
  b.classList.toggle('on', b.dataset.v===VIEW);
  b.onclick=()=>{
    document.querySelectorAll('.viewtog button').forEach(x=>x.classList.remove('on'));
    b.classList.add('on'); VIEW=b.dataset.v;
    localStorage.setItem('ss_view',VIEW);
    if(VIEW!=='cards')$('#body').classList.remove('cards');
    draw();
  };
});
/* 形態線密度：主要／全部／冇（記住選擇） */
window.__PATLVL__=localStorage.getItem('ss_patlvl')||'main';
window.__SMA__=localStorage.getItem('ss_sma')==='1';   // 均線預設關（用戶嫌亂）
document.querySelectorAll('.patlvl button').forEach(function(b){
  b.classList.toggle('on', b.dataset.patlvl===window.__PATLVL__);
  b.onclick=function(){
    window.__PATLVL__=b.dataset.patlvl;
    localStorage.setItem('ss_patlvl',window.__PATLVL__);
    document.querySelectorAll('.patlvl button').forEach(function(x){x.classList.toggle('on',x===b);});
    draw(); if(typeof lazyCharts==='function') lazyCharts();
  };
});
var smaTog=document.getElementById('smatog');
if(smaTog){
  smaTog.classList.toggle('on',!!window.__SMA__);
  smaTog.onclick=function(){
    window.__SMA__=!window.__SMA__;
    localStorage.setItem('ss_sma',window.__SMA__?'1':'0');
    smaTog.classList.toggle('on',!!window.__SMA__);
    draw(); if(typeof lazyCharts==='function') lazyCharts();
  };
}
/* ===== 搜尋：⌘/Ctrl+K 或 / 聚焦、Esc 清除、結果數、↑↓ 選取、Enter 開圖、?q= ===== */
(function(){
  const inp=$('#q'); if(!inp) return;
  const clr=$('#qclr'), cnt=$('#qcnt'), bar=$('#qbar'), btx=$('#qbar-txt'), bcl=$('#qbar-clr');
  let sel=-1;
  const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,
    c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const rws=()=>window.__ROWS__||window.__CARDS__||[];
  const pickRow=t=>document.querySelector('#body .fvcard[data-chart="'+t+'"]')
    ||document.querySelector('#body tr[data-t="'+t+'"]');
  function clearSel(){document.querySelectorAll('#body .q-sel').forEach(el=>el.classList.remove('q-sel'));}
  function syncUrl(v){
    try{
      const u=new URL(location.href);
      if(v) u.searchParams.set('q',v); else u.searchParams.delete('q');
      history.replaceState(null,'',u.pathname+(u.search||'')+u.hash);
    }catch(e){}
  }
  function paint(){
    const n=window.__NROWS__||0, on=!!Q;
    if(cnt) cnt.innerHTML=on?('<b>'+n+'</b> 個結果'):'';
    if(clr) clr.classList.toggle('on', !!inp.value);
    if(bar){
      bar.classList.toggle('on',on);
      if(on) btx.innerHTML='搜尋「<b>'+esc(Q)+'</b>」· <b>'+n+'</b> 個結果'
        +' · chip 篩選暫停（撳 chip 會清搜尋）';
    }
    if(!on) clearSel();
  }
  window.__qUI=paint;
  function setQ(v,redraw){Q=v;syncUrl(v);if(redraw)draw();paint();}
  let t0=0;
  inp.addEventListener('input',()=>{
    if(clr) clr.classList.toggle('on',!!inp.value);
    clearTimeout(t0);
    t0=setTimeout(()=>setQ(inp.value.trim(),true),180);
  });
  inp.addEventListener('keydown',e=>{
    if(e.key==='Escape'){
      e.preventDefault();
      if(inp.value){inp.value='';setQ('',true);} else inp.blur();
      return;
    }
    if(e.key==='Enter'){
      e.preventDefault();
      const r=rws(); if(!r.length) return;
      const row=r[(sel>=0&&r[sel])?sel:0];
      const tk=row&&row.ticker; if(!tk) return;
      if(typeof openChart==='function') openChart(tk);
      return;
    }
    if(e.key==='ArrowDown'||e.key==='ArrowUp'){
      const r=rws(); if(!r.length) return;
      e.preventDefault();
      if(sel<0) sel=(e.key==='ArrowDown')?0:r.length-1;
      else sel=Math.max(0,Math.min(r.length-1,sel+(e.key==='ArrowDown'?1:-1)));
      clearSel();
      const el=pickRow((r[sel]||{}).ticker||'');
      if(el){el.classList.add('q-sel');el.scrollIntoView({block:'center'});}
    }
  });
  document.addEventListener('keydown',e=>{
    const t=e.target||{}, tag=(t.tagName||'').toLowerCase();
    const typing=tag==='input'||tag==='textarea'||tag==='select'||!!t.isContentEditable;
    if((e.key==='k'||e.key==='K')&&(e.metaKey||e.ctrlKey)){
      e.preventDefault();inp.focus();inp.select();return;}
    if(e.key==='/'&&!typing&&!e.metaKey&&!e.ctrlKey&&!e.altKey){
      e.preventDefault();inp.focus();inp.select();}
  });
  /* 撳 chip 之前先清搜尋（capture 階段），令 chip 即刻生效、唔會「撳完冇反應」 */
  document.addEventListener('click',e=>{
    const b=e.target&&e.target.closest&&e.target.closest('.chip[data-f]');
    if(!b||!Q) return;
    inp.value='';Q='';syncUrl('');
  },true);
  if(clr) clr.onclick=()=>{inp.value='';setQ('',true);inp.focus();};
  if(bcl) bcl.onclick=()=>{inp.value='';setQ('',true);inp.focus();};
  let initq='';
  try{initq=(new URLSearchParams(location.search).get('q')||'').slice(0,48);}catch(e){}
  if(initq){inp.value=initq;Q=initq;}
  paint();
})();
(function init(){
  DATA=window.__DATA__;
  const rows=(DATA.rows||[]).filter(r=>r.type!=='index');
  const n=rows.length||1;
  const scored=rows.filter(r=>r.score!=null);
  const avg=scored.reduce((s,r)=>s+r.score,0)/(scored.length||1);
  const avgp=rows.reduce((s,r)=>s+(r.pattern_count||0),0)/n;
  const strong=rows.filter(r=>(r.pattern_count||0)>=20).length;
  const top=[...scored].sort((a,b)=>b.score-a.score)[0];
  const ncash=rows.filter(r=>r.cash_like).length;
  const b=DATA.backtest&&DATA.backtest.baseline&&DATA.backtest.baseline['20'];
  $('#stats').innerHTML=
    '<div class="stat"><div class="stat-k">\u5df2\u8a55\u5206</div><div class="stat-v">'+scored.length+
    '<small>/'+n+'</small></div><div class="stat-s">'+DATA.errors+' 隻失敗'+(ncash?' · '+ncash+' 隻現金類（冇分）':'')+'</div></div>'+
    '<div class="stat"><div class="stat-k">\u5e73\u5747\u5206</div><div class="stat-v" style="color:'+sc(avg)+'">'+
    avg.toFixed(0)+'<small>/100</small></div><div class="stat-s">\u6574\u9ad4\u5e73\u5747</div></div>'+
    '<div class="stat"><div class="stat-k">\u5e73\u5747\u5f62\u614b</div><div class="stat-v">'+avgp.toFixed(1)+
    '<small>\u500b</small></div><div class="stat-s">\u6bcf\u96bb\u80a1\u7968</div></div>'+
    '<div class="stat"><div class="stat-k">\u5f62\u614b\u5f37\u529b</div><div class="stat-v" style="color:var(--purple)">'+
    strong+'<small>/'+rows.length+'</small></div><div class="stat-s">20+ \u500b\u5f62\u614b</div></div>'+
    '<div class="stat"><div class="stat-k">\u6700\u9ad8\u5206</div><div class="stat-v" style="color:var(--cyan)">'+
    (top?top.ticker:'\u2014')+'</div><div class="stat-s">'+(top?top.score+' \u00b7 '+(top.label_zh||''):'')+'</div></div>';
  drawRegime();
  draw();
  if(DATA.backtest){
    const w=DATA.weights||{};
    const G={breakout:'\u7a81\u7834',ma:'\u5747\u7dda',volatility:'\u6ce2\u52d5\u7387',
      chart:'\u5716\u8868',momentum:'\u52d5\u80fd',volume:'\u91cf\u80fd',
      trend:'\u8da8\u52e2',candle:'K\u7dda'};
    const ws=Object.entries(w).sort((a,b)=>b[1]-a[1]).slice(0,4)
      .map(([k,v])=>(G[k]||k)+' \u00d7'+v).join(' \u00b7 ');
    $('#note').style.display='block';
    $('#note').innerHTML='<b>\u56de\u6e2c\u52a0\u6b0a\u5171\u632f</b> \u2014 \u6700\u9ad8\u6b0a\u91cd\uff1a'+ws+
      (b?'\u3002\u57fa\u6e96\u4e2d\u4f4d\u6578 '+b.median+'%\uff0c\u52dd\u7387 '+b.win+'%\uff08n='+b.n.toLocaleString()+'\uff09':'')+'\u3002'+
      '<br>回測權重只用喺「共振」分；「評分」只按均線、RSI、MACD、52 週位置同 OBV 計，唔包形態。';
  }
  var _crypto=(DATA.rows||[]).filter(function(x){return x.type==='crypto';}).length;
  // ── 市場狀態 pill：講清楚呢頁係「已收市」數據，唔係即時報價 ──
  (function(){
    var el=document.getElementById('mktpill'); if(!el) return;
    var asof=DATA.asof||DATA.date||'';
    var n=null;
    try{
      var parts=new Intl.DateTimeFormat('en-US',{timeZone:'America/New_York',
        weekday:'short',hour:'2-digit',minute:'2-digit',hour12:false}).formatToParts(new Date());
      var o={}; parts.forEach(function(x){o[x.type]=x.value;});
      n={dow:o.weekday,hh:o.hour==='24'?'00':o.hour,mm:o.minute};
    }catch(e){ return; }
    var mins=(+n.hh)*60+(+n.mm);
    var wd=['Mon','Tue','Wed','Thu','Fri'].indexOf(n.dow)>=0;
    var t='', c='grey';
    if(wd && mins>=570 && mins<960){ t='🟡 美股交易中 · 呢頁係 '+asof+' 收市價'; c='live'; }
    else if(wd && mins>=240 && mins<570){ t='🟡 美股盤前 · 呢頁係 '+asof+' 收市價'; c='live'; }
    else if(wd && mins>=960 && mins<1200){ t='🟢 美股已收市 · 等今晚更新'; c='ok'; }
    else { t='⚪ 美股休市 · 呢頁係 '+asof+' 收市價'; }
    el.textContent=t; el.className='pill mkt on '+c;
    // 用戶要求：顯示時間一律用香港時間（美股時段判斷照用美東，因為開市時間係美東定義）
    var hk='';
    try{
      hk=new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Hong_Kong',hour:'2-digit',minute:'2-digit',
        hour12:false}).format(new Date());
    }catch(e){ hk=n.hh+':'+n.mm; }
    el.title='香港時間 '+hk+'（美股時段按美東時間判斷，現時美東 '+n.hh+':'+n.mm+' '+n.dow+'）· StockScope 只用已收市數據，唔係即時報價';
  })();

  $('#foot').innerHTML='StockScope v'+DATA.version+' · 股價截至 '+(DATA.asof||DATA.date)+' 收市 · 更新時間 '+DATA.generated+
    (_crypto?('<br>加密貨幣（'+_crypto+' 隻）24 小時交易，價格為即時價，唔屬於「上一收市日」'):'')+
    (DATA.intraday?('<br>'+DATA.intraday):'')+
    '<br>⏱ 價位＝即時（每 10 分鐘由 GitHub Actions 抓一次，實際延遲約 5–20 分鐘）；'
    '評分／形態／指標＝<b>即時重算</b>（每 10 分鐘用即時價當臨時最後一根 K 線，跑返同每晚一樣嘅引擎；' +
     '收市後 live_score 會同每晚正式數一模一樣）'+ 
    '<br>走勢圖＝本地 SVG，排版跟足 Finviz：頂部 OHLC 行（Dec 23 O/H/L/C/Vol）＋右邊即時漲跌、左上 SMA 20/50/200 圖例、右邊價位軸（整數級距）、黃色籤＝<b>即時價</b>（配黃色虛線）、左邊成交量刻度、底部月份；卡片比例同 Finviz 縮圖一樣 2.128:1，大圖用 Finviz 大圖比例 3:1。再疊形態線：三角形／楔形／通道／雙底頂／頭肩／水平支持阻力）'+
    '，最後一支 K 線＝評分基準日 '+(window.__CHARTMETA__&&window.__CHARTMETA__.asof||DATA.asof||DATA.date)+
    '（有即時報價時會多畫一根「今日」臨時 K 線，黃籤＝即時價）'+
    '（日線同評分基準同歲；即時價只用黃籤／虛線標示，唔會偷步改日線）'+
    '<br>自動更新：每日香港時間約 06:17 起（美股收市後）'+
    '<br><a href="../pattern_scan_report.html">\u2190 睇\u539f\u6709\u8a73\u7d30\u5f62\u614b\u5831\u544a\uff08\u542b\u8d70\u52e2\u5716\uff09</a>'+
    '<br><a href="../index.html">\u2190 \u8fd4\u4e3b\u9801</a>';
})();

/* ===== 即時報價：每 60 秒 fetch data/live.json，直接改價位（唔重建頁面）===== */
(function liveLoop(){
  if(typeof fetch!=='function') return;   // 舊瀏覽器／jsdom 冇 fetch 就靜靜咁唔做
  var LIVE={d:null, ok:false};
  var TZ = 'Asia/Hong_Kong';   // 用戶要求：時間章一律用香港時間
  function fmtHm(iso){
    try{
      var d=new Date(iso);
      return new Intl.DateTimeFormat('en-GB',{timeZone:TZ,hour:'2-digit',minute:'2-digit'}).format(d);
    }catch(e){ return ''; }
  }
  function ageMin(){
    var j=LIVE.d; if(!j) return 1e9;
    // 用檔案自己嘅生成時間（epoch）；冇 ts 就用 fetch 時間做後備（舊檔）
    var t0 = j.ts ? j.ts*1000 : j.__t;
    return (Date.now()-t0)/60000;
  }
  function paintPill(){
    var el=document.getElementById('mktpill'); if(!el||!LIVE.d) return;
    var j=LIVE.d, mins=ageMin();
    var when = mins<1 ? '啱啱' : (mins<90 ? Math.round(mins)+' 分鐘前' : '>90 分鐘（可能停更）');
    var ses = j.session==='regular'?'交易中': j.session==='pre'?'盤前':
              j.session==='lunch'?'午休': j.session==='post'?'收市後': j.session==='overnight'?'隔夜':'休市';
    var dot = mins > 30 ? '🟡' : '🟢';
    el.textContent=dot+' '+ses+' · 報價 '+when+' · '+(j.count||0)+' 隻';
    el.className='pill mkt on '+(mins>30?'grey':'ok');
    el.title='報價檔：'+j.generated+'（來源 '+j.source+'，每 10 分鐘由 GitHub Actions 更新）';
  }
  var byTkq={};
  (window.__CARDS__||[]).forEach(function(r){ if(r&&r.ticker)byTkq[r.ticker]=r; });
  function apply(){
    var j=LIVE.d; if(!j||!j.quotes) return;
    window.__LIVEQ__=j.quotes; window.__LIVESESS__=j.session;   // finvizSvg 用嚟畫黃色即時價籤
    window.__LIVETS__=j.ts;      // pill 顯示嘅時間用報價檔時間
    var n=0;
    document.querySelectorAll('.fvcard').forEach(function(c){
      var tk=c.getAttribute('data-chart'); var q=j.quotes[tk]; if(!q) return;
      var px=c.querySelector('.fvpx'), ch=c.querySelector('.fvch');
      if(px) px.textContent=money(q.p);
      if(ch){ ch.textContent=pct(q.c); ch.className='fvch '+cls(q.c); }
      // 圖上黃籤／漲跌都要跟即時價（用戶要求：圖上價同上面 header 一致）
      var box=c.querySelector('.fvsvg'); if(box&&!box.getAttribute('data-lazy')){
        var _r=byTkq[tk], _lp=String(q.p);
        if(_r&&box.getAttribute('data-lp')!==_lp){
          box.innerHTML=finvizSvg(_r.ohlcLive||_r.ohlc,_r,false);
          box.setAttribute('data-lp',_lp);
        }
      }
      var hd=c.querySelector('.fvhd'), b=hd&&hd.querySelector('.fvliv');
      if(hd){
        if(!b){ b=document.createElement('span'); b.className='fvliv'; hd.appendChild(b); }
        // 全部卡片用同一個「報價檔」時間（舊版用 q.t＝每隻股最後成交時間，所以隻隻唔同）
        var hm=fmtHm(new Date((j.ts||0)*1000).toISOString());
        var trade=fmtHm(q.t);
        // 「舊」= 比報價檔本身再早 20 分鐘以上（唔用瀏覽器時鐘，避免時差／離線誤判）
        var _gap=NaN;
        try{ _gap=((j.ts*1000)-new Date(q.t).getTime())/60000; }catch(e){}
        var _stale=!!q.stale || (isFinite(_gap) && _gap>20);
        b.textContent='● '+hm+' HKT';
        b.className='fvliv'+(_stale?' stale':'');
        b.title='報價檔 '+hm+' HKT · 即時價 '+money(q.p)+
                (trade&&trade!==hm?'\n此股最後成交：'+trade+' HKT（收市後成交少，成交時間會早啲）':'')+
                (_stale?'\n⚠️ 暫時冇新成交（隔夜／延長時段或停牌），價位係上一次成交':'');
      }
      n++;
    });
    document.querySelectorAll('#body tbody tr[data-t]').forEach(function(tr){
      var tk=tr.getAttribute('data-t'); var q=j.quotes[tk]; if(!q) return;
      var tds=tr.children; if(tds.length<3) return;
      tds[1].textContent=money(q.p);
      tds[2].textContent=pct(q.c); tds[2].className=cls(q.c);
      n++;
    });
    if(n){ LIVE.ok=true; paintPill(); }
  }
  function pull(){
    fetch('data/live.json?t='+Date.now(),{cache:'no-store'})
      .then(function(r){ return r.ok ? r.json() : null; })
      .then(function(j){ if(!j||!j.quotes) return; j.__t=Date.now(); LIVE.d=j; apply(); })
      .catch(function(){});
  }
  var body=document.getElementById('body');
  if(body) new MutationObserver(function(){ if(LIVE.d) apply(); }).observe(body,{childList:true});
  pull(); setInterval(pull, 60000);
})();

/* ===== 即時重算（data/live_score.json）=====
   每晚嘅 export 只計到收市；呢個 loop 每 5 分鐘攞一次「用即時價重算」嘅
   分數／等級／形態清單／RSI／MA／MACD／頂底，然後：
     · 卡片同表格嘅數字即刻換（分數、等級、形態數、形態清單、距 MA50…）
     · 走勢圖多畫一根「臨時 K 線」（今日，未收市），最後一支＝即時價
   收市時 live_score 會同每晚一樣（delta≈0），所以唔會亂跳。 */
/* 圖表 t 一律用 "MM-DD"（latest.json 同 live bar 都要一致，否則月份軸／header 會亂） */
function md(x){ x=String(x==null?'':x); return x.length>=10?x.slice(5,10):x; }
/* 冇 live_score（例如報價抓唔到而 missed）時，用 live.json 嘅當日 OHLCV 自己砌一根 */
function quoteOhlc(r,q){
  var b=r.ohlc; if(!b||!q||!isFinite(q.p)) return null;
  var o0=r.__o0||(r.__o0=b);
  var n=(o0.c||[]).length; if(!n) return null;
  var d=md(q.d||q.t);
  var last=md((o0.t||[])[n-1]);
  if(!d||(last&&d<=last)) return null;       // 同一日或舊過 → 唔加重複 K 線
  function cp(a,x){ var z=(a||[]).slice(); z.push(x==null?null:x); return z; }
  var o=isFinite(q.o)?q.o:q.p, h=isFinite(q.h)?Math.max(q.h,q.p):q.p,
      l=isFinite(q.l)?Math.min(q.l,q.p):q.p, v=isFinite(q.v)?q.v:0;
  var keep=function(a){ return (a&&a.length)?a[n-1]:null; };
  return {
    o:cp(o0.o,o), h:cp(o0.h,h), l:cp(o0.l,l), c:cp(o0.c,q.p), v:cp(o0.v,v), t:cp(o0.t,d),
    s20:cp(o0.s20,keep(o0.s20)), s50:cp(o0.s50,keep(o0.s50)), s200:cp(o0.s200,keep(o0.s200)),
    m:cp(o0.m,keep(o0.m)), sg:cp(o0.sg,keep(o0.sg)), mh:cp(o0.mh,keep(o0.mh)),
    tb:o0.tb?cp(o0.tb,keep(o0.tb)):o0.tb
  };
}
function liveOhlc(r,s){
  var b=r.ohlc; if(!b||!s||!s.last) return null;
  var o0=r.__o0||(r.__o0=b);          // 原始（收市）數據，避免重複 push
  function cp(a,x){ var z=(a||[]).slice(); z.push(x==null?null:x); return z; }
  var L=s.last;
  L=Object.assign({},L,{t:md(L.t)});
  return {
    o:cp(o0.o,L.o), h:cp(o0.h,L.h), l:cp(o0.l,L.l), c:cp(o0.c,L.c),
    v:cp(o0.v,L.v), t:cp(o0.t,L.t),
    s20:cp(o0.s20,L.s20), s50:cp(o0.s50,L.s50), s200:cp(o0.s200,L.s200),
    m:cp(o0.m,L.m), sg:cp(o0.sg,L.sg), mh:cp(o0.mh,L.mh),
    tb:o0.tb?cp(o0.tb,L.tb):o0.tb
  };
}
(function scoreLoop(){
  if(typeof fetch!=='function') return;
  var lastTs=0, busy=false;
  function pill(j){
    var el=document.getElementById('scorepill'); if(!el) return;
    var hm='';
    try{ hm=new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Hong_Kong',hour:'2-digit',
      minute:'2-digit',hour12:false}).format(new Date(((window.__LIVETS__||(j&&j.ts))||0)*1000||Date.now())); }catch(e){}
    var _s=window.__LIVESESS__||'';
    var _tag=_s==='overnight'?'隔夜':(_s==='closed'?'收市':(_s==='post'?'收市後':(_s==='pre'?'盤前':'即時')));
    el.textContent='● '+_tag+' · '+(hm||'')+' HKT';
    el.title='分數／形態／指標用 '+(j&&j.generated||'')+' 嘅報價重算；'
      +(_s==='closed'?'市場休市，數值會保持到下次開市':'每 ~10 分鐘更新一次')
      +'（隔夜時段約 30 分鐘）';
    el.className='pill liv';
  }
  function apply(j){
    if(!j||!j.tickers) return;
    var tk=Object.keys(j.tickers), byTk={};
    (window.__CARDS__||[]).forEach(function(r){ if(r&&r.ticker)byTk[r.ticker]=r; });
    var changed=0;
    for(var i=0;i<tk.length;i++){
      var k=tk[i], s=j.tickers[k], r=byTk[k]; if(!r||!s) continue;
      if(s.score!=null){ r.score=s.score; r.grade=s.grade; }
      if(s.patterns){ r.patterns=s.patterns; r.pattern_count=s.patterns.length; }
      if(s.rsi!=null) r.rsi=s.rsi;
      if(s.d_ma50!=null) r.d_ma50=s.d_ma50;
      var lo=liveOhlc(r,s); if(lo) r.ohlcLive=lo;
      changed++;
    }
    // 有報價但 live_score 漏咗（抓報價失敗過）→ 用當日 OHLCV 自己砌一根
    var Q=window.__LIVEQ__||{};
    Object.keys(Q).forEach(function(k){
      if(j.tickers[k]) return;
      var r=byTk[k]; if(!r) return;
      var lo=quoteOhlc(r,Q[k]); if(lo){ r.ohlcLive=lo; changed++; }
    });
    if(changed){
      draw();
      if(typeof lazyCharts==='function') lazyCharts();
      pill(j);
    }
  }
  function pull(){
    if(busy) return; busy=true;
    fetch('data/live_score.json?t='+Date.now(),{cache:'no-store'})
      .then(function(r){ return r.ok ? r.json() : null; })
      .then(function(j){ busy=false;
        if(!j||!j.ts||j.ts===lastTs) return;
        lastTs=j.ts; apply(j);
      })
      .catch(function(){ busy=false; });
  }
  pull(); setInterval(pull, 300000);
})();

/* ===== 回到頂部：桌面同手機都有（右下角，捲過 600px 才出現）===== */
(function(){
  if(document.getElementById('btt')) return;
  var st=document.createElement('style');
  st.textContent=
    '.btt{position:fixed;right:18px;bottom:18px;z-index:180;width:44px;height:44px;'+
    'border-radius:50%;border:1px solid var(--line);background:var(--card);color:var(--text);'+
    'display:flex;align-items:center;justify-content:center;cursor:pointer;padding:0;'+
    'box-shadow:0 6px 18px rgba(0,0,0,.18);opacity:0;visibility:hidden;transform:translateY(8px);'+
    'transition:opacity .18s ease,transform .18s ease,visibility .18s}'+
    '.btt svg{width:20px;height:20px;display:block}'+
    '.btt.on{opacity:1;visibility:visible;transform:none}'+
    '.btt:hover{border-color:#5b8def;color:#5b8def}'+
    '.btt:active{transform:scale(.94)}'+
    '.btt:focus-visible{outline:2px solid #5b8def;outline-offset:2px}'+
    '@media (max-width:640px){.btt{right:14px;bottom:calc(14px + env(safe-area-inset-bottom,0px));'+
    'width:46px;height:46px}.btt svg{width:22px;height:22px}}'+
    '@media (prefers-reduced-motion:reduce){.btt{transition:none}}';
  document.head.appendChild(st);
  var b=document.createElement('button');
  b.id='btt'; b.className='btt'; b.type='button';
  b.setAttribute('aria-label','回到頂部'); b.title='回到頂部';
  b.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" '+
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+
    '<path d="M12 19V5"/><path d="M5 12l7-7 7 7"/></svg>';
  document.body.appendChild(b);
  var ticking=false;
  function upd(){
    ticking=false;
    var y=window.pageYOffset||document.documentElement.scrollTop||document.body.scrollTop||0;
    b.classList.toggle('on', y>600);
  }
  function onScroll(){ if(ticking) return; ticking=true; if(window.requestAnimationFrame) requestAnimationFrame(upd); else setTimeout(upd,100); }
  window.addEventListener('scroll', onScroll, {passive:true});
  window.addEventListener('resize', onScroll, {passive:true});
  b.addEventListener('click', function(){
    try{ window.scrollTo({top:0,behavior:'smooth'}); }catch(e){ window.scrollTo(0,0); }
    b.blur();
  });
  upd();
})();

"""


def _intraday_flag(a_date, tz, close_hm, label):
    """數據日期 == 當地今日，而當地時間仍未過收市 → 標記為「盤中」。"""
    try:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        now = datetime.now(ZoneInfo(tz))
    except Exception:
        return ""
    if not a_date or str(a_date) != now.date().isoformat():
        return ""
    if (now.hour, now.minute) >= close_hm:
        return ""
    return label


def build():
    if not DATA.exists():
        print(f"⚠️ 搵唔到 {DATA} — 跳過")
        return 1

    d = json.loads(DATA.read_text(encoding="utf-8"))
    # LIST20778（北美地區）—— 併入美股清單，當一般股票顯示
    l278 = _load_l278()
    if l278:
        rows = [r for r in (d.get("rows") or [])
                if (r.get("ticker") or "") != l278.get("ticker")]
        rows.append(l278)
        d["rows"] = rows              # 指數行唔計入「已評分 / 總數」
    charts = _load_charts()          # set() of tickers that have .webp
    charts_json = json.dumps(sorted(charts), ensure_ascii=False,
                             separators=(",", ":"))
    # 盤中保護：份數據如果係喺美股交易時段抓（未收市），頁面要講清楚
    d["intraday"] = bool(_intraday_flag(
        d.get("asof") or d.get("date"), "America/New_York", (16, 0),
        "⚠️ 盤中數據：交易時段內抓取，尚未收市，價格會變"))
    payload = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
    macd_neg_n = _macd_neg_count(d)
    mpf_json, mpf_n, mpf_sch = _load_mpf()
    mpf_prov = 3
    signals_stats = _load_signals_stats()

    page = (
        '<!DOCTYPE html>\n<html lang="zh-HK" data-theme="light">\n<head>\n'
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'
        '<title>StockScope — 形態評分</title>\n'
        f'<style>{CSS}{_mpf_css()}</style>\n'
        '</head>\n<body>\n'
        '<header><div class="wrap hd">\n'
        '  <div class="brand"><div class="brand-mark">'
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#fff" '
        'stroke-width="2.6" stroke-linecap="round"><path d="M3 17l5-6 4 3 5-7"/>'
        '<circle cx="20" cy="7" r="1.6" fill="#fff"/></svg></div>'
        'StockScope</div>\n'
        f'  <span class="pill" id="scorepill" title="形態／評分／52 週高低用呢個交易日嘅收市數據計；價位見右邊即時報價">'
        f'● 評分基準 {html.escape(d.get("asof") or d["date"])} 收市</span>\n'
        '  <span class="pill mkt" id="mktpill"></span>\n'
        '  <div class="tabs">'
        '<button class="tab on" data-tab="stocks" onclick="ssTab(\'stocks\')">\u7f8e\u80a1</button>'
        '<button class="tab" data-tab="mpf" onclick="ssTab(\'mpf\')">MPF</button>'
        '</div>\n'
        '  <div class="spacer"></div>\n'
        '  <button class="icon-btn" id="theme" title="切換主題">'
        '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2"><circle cx="12" cy="12" r="4.5"/>'
        '<path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4'
        'M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg></button>\n'
        '</div></header>\n\n'
        '<main class="wrap">\n'
        '  <div id="tab-stocks">\n'
        '  <div class="hero">\n'
        '    <h1>美股精選 · 形態評分</h1>\n'
        f'    <div class="sub">{d.get("universe", 0)} 隻精選美股 / ETF · 45 個技術形態 · 8 維度回測加權共振 · 技術指標評分 · 收市後自動更新</div>\n'
        '  </div>\n'
        '  <div id="regime"></div>\n'
        '  <div class="stats" id="stats"></div>\n'
        '  <div class="card">\n'
        '    <div class="filters">\n'
        '      <span class="patlvl" title="走勢圖形態線：主要＝只畫最重要幾條（清晰）；全部＝畫晒所有偵測到嘅線">'
        '<button data-patlvl="main" class="on">形態：主要</button>'
        '<button data-patlvl="all">全部</button>'
        '<button data-patlvl="none">冇</button></span>\n'
        '      <button class="chip" id="smatog" title="顯示／隱藏 SMA 20/50/200 均線（預設隱藏，個圖清爽啲）">均線</button>\n'
        '      <button class="chip on" data-f="10p">10+ 形態</button>\n'
        '      <button class="chip" data-f="all">\u5168\u90e8</button>\n'
        '      <button class="chip" data-f="worth" title="評分 ≥70 且未過熱（RSI 少過 75、距 MA50 少過 25%、ATR% 少過 6）｜分「優質」「偏高」兩級">值得入手</button>\n'
        '      <button class="chip" data-f="top15" title="評分 ≥70、未過熱、距 MA50 ≤8%、ATR% ≤4 之中評分最高 15 隻">精選 15</button>\n'
        f'      <button class="chip" data-f="macdneg" title="只顯示 MACD 柱狀 &lt; 0：MACD 線低於訊號線（負柱，包括「改善」同「惡化」）。數字＝今日幾多隻">MACD 柱狀 &lt; 0<b style="font-weight:800;opacity:.65;margin-left:5px">{macd_neg_n}</b></button>\n'
        '      <select id="sssSort" title="\u6392\u5e8f" style="margin-left:auto"></select>\n'
        '      <div class="searchwrap">'
        '<svg class="s-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" '
        'stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="M16.5 16.5L21 21"/></svg>'
        '<input type="search" id="q" placeholder="搜尋代號或公司名…" aria-label="搜尋股票代號或公司名" '
        'inputmode="search" enterkeyhint="search" autocomplete="off" autocapitalize="off" '
        'autocorrect="off" spellcheck="false">'
        '<kbd class="s-kbd" aria-hidden="true">/</kbd>'
        '<button type="button" class="s-clr" id="qclr" aria-label="清除搜尋" title="清除搜尋（Esc）">✕</button>'
        '</div>\n'
        '      <span class="s-cnt" id="qcnt" aria-live="polite"></span>\n'
        '      <div class="viewtog"><button data-v="cards" class="on">\u5716\u5361</button>'
        '<button data-v="table">\u8868\u683c</button></div>\n'
        '    </div>\n'
        '    <div class="s-bar" id="qbar"><span id="qbar-txt"></span>''<button type="button" id="qbar-clr">✕ 清除搜尋</button></div>\n'
        '    <div class="chart-hint">▶ 撳卡片或走勢圖睇大圖（表格模式下滑鼠移上走勢圖會放大）'
        + ('　·　卡片圖本地用日線畫，最後一支 K 線＝評分基準日（有形態線）' if charts else '')
        + '</div>\n'
        '    <div id="body"></div>\n'
        '  </div>\n'
        '  <div class="chart-modal" id="chart-modal" onclick="if(event.target===this)closeChart()">\n'
        '  <div class="card" id="chart-panel" role="dialog" aria-modal="true">\n'
        '    <div class="chart-hd">\n'
        '      <div><div class="chart-tk" id="ctk"></div>'
        '<div class="chart-nm" id="cnm"></div></div>\n'
        '      <div class="chart-meta" id="cmeta"></div>\n'
        '      <button class="chbtn-close" onclick="closeChart()" title="\u95dc\u9589">\u2715</button>\n'
        '    </div>\n'
        '    <div id="cbody" style="padding:10px 14px 6px"></div>\n'
        '    <div class="chart-note" id="cnote2">日線 · 均線（撳「均線」可開關）'
        '\u00b7 MACD(12,26,9) \u00b7 \u6210\u4ea4\u91cf'
        '<span style="opacity:.6"> — 最多最近 160 個交易日</span></div>\n'
        '  </div>\n'
        '  </div>\n\n'
        '  <div class="note" id="note" style="display:none"></div>\n'
        '  </div>\n'                       # ← 收 tab-stocks
        '\n'
        '  <div id="tab-mpf" style="display:none">\n'
        '    <div class="hero">\n'
        f'      <h1>MPF \u5f37\u7a4d\u91d1 \u00b7 {mpf_prov} \u9593\u53d7\u8a17\u4eba\u57fa\u91d1\u8a55\u5206</h1>\n'
        f'      <div class="sub">{mpf_prov} \u9593\u53d7\u8a17\u4eba \u00b7 {mpf_sch} \u500b\u8a08\u5283 \u2027 {mpf_n} \u96bb\u57fa\u91d1 \u00b7 \u7a4d\u91d1\u5c40\u5b98\u65b9\u57fa\u91d1\u8cc7\u6599 + \u6bcf\u65e5 NAV \u00b7 \u5b8f\u5229 / \u6c38\u660e / BCT \u6bcf\u65e5 NAV \u00b7 \u6bcf\u665a\u81ea\u52d5\u66f4\u65b0</div>\n'
        '    </div>\n'
        '    <div class="stats" id="mpfstats"></div>\n'
        '    <div class="card">\n'
        '      <div class="filters" id="mpfprov"></div>\n'
        '      <div class="filters" id="mpftier" style="margin-top:6px"></div>\n'
        '      <div class="filters">\n'
        '        <select id="mpfcls" title="\u8cc7\u7522\u985e\u5225"></select>\n'
        '        <select id="mpfsort" title="\u6392\u5e8f"></select>\n'
        '        <input type="search" id="mpfq" placeholder="\u641c\u5c0b\u57fa\u91d1\u540d\u6216\u4ee3\u865f\u2026">\n'
        '        <div class="mpf-tog"><button data-mv="cards">\u5716\u5361</button>'
        '<button data-mv="annual">\u5e74\u5ea6\u56de\u5831</button></div>\n'
        '      </div>\n'
        '      <div id="mpfbody"></div>\n'
        '    </div>\n'
        '    <div class="note">\u8cc7\u6599\u4f86\u6e90\uff1a\u7a4d\u91d1\u5c40\u5f37\u7a4d\u91d1\u57fa\u91d1\u5e73\u81fa <code>mfp.mpfa.org.hk</code>\uff08\u57fa\u91d1\u8cc7\u8a0a\u8868 + \u6bcf\u6708\u55ae\u4f4d\u50f9\u683c\uff09\u00b7 \u5b8f\u5229\u5b98\u7db2 <code>manulife.com.hk/bin/funds/*</code> '
        '\u00b7 \u6c38\u660e\u5b98\u7db2 <code>sunlife.com.hk/webservice/getmpforsofunddata</code> '
        '\u00b7 BCT \u5b98\u7db2 <code>bcthk.com/zh/mpf-orso/fund-information/fund-prices</code>\u3002'
        '\u6b77\u5e74\u56de\u5831\u70ba\u7a4d\u91d1\u5c40\u516c\u4f48\u7684 2021\u20132025 \u5e74\u5ea6\u6578\u5b57\uff1b'
        '\u4eca\u5e74\u4e00\u6b04\u70ba\u5e74\u521d\u81f3\u4eca\uff08YTD\uff0c\u6309\u6700\u65b0 NAV \u8a08\u7b97\uff09\u3002'
        '\u5b8f\u5229 / \u6c38\u660e / BCT \u5747\u7528\u6bcf\u65e5 NAV \u8d70\u52e2\u548c\u6280\u8853\u6307\u6a19\uff08SMA 3/6/12\u3001MACD 6/12/3\uff09\uff1b'
        'BCT 只包六個強積金計劃（ORSO 屬職業退休計劃，不屬強積金）。'
        '保守 / 貨幣市場 / 儲蓄基金（年化波幅約 1% 或以下）屬現金類，不作技術評分。'
        '\u8a55\u5206\u540c\u7f8e\u80a1\u4e00\u6a23 A\u2013F\uff0c\u4f46\u57fa\u91d1\u672c\u8eab\u8207\u80a1\u7968\u4e0d\u540c\uff0c\u53ea\u4f5c\u8d8b\u52e2\u53c3\u8003\u3002'
        '\u50c5\u4f9b\u53c3\u8003\uff0c\u4e0d\u69cb\u6210\u6295\u8cc7\u5efa\u8b70\u3002</div>\n'
        '  </div>\n'
        '\n'
        '  <footer><div id="foot"></div></footer>\n'
        '</main>\n\n'
        f'<script>window.__DATA__={payload};</script>\n'
        f'<script>window.__SIGSTATS__={signals_stats};</script>\n'
        f'<script>window.__CHARTS__={charts_json};</script>\n'
        f'<script>window.__CHARTMETA__={json.dumps(_load_chart_meta(), ensure_ascii=False)};</script>\n'
        f'<script>window.__MPF__={mpf_json};</script>\n'
        f'<script>{_macd_js()}</script>\n'
        f'<script>{_tdx_js()}</script>\n'
        f'<script>{_chart_js()}</script>\n'
        f'<script>{JS}</script>\n'
        f'<script>{_mpf_js()}</script>\n'
        '</body>\n</html>\n'
    )
    page = _apply_redirect(page, "stockscope/")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(page, encoding="utf-8")
    print(f"✅ 已生成 {OUT.name}  ({OUT.stat().st_size / 1024:.0f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(build())
