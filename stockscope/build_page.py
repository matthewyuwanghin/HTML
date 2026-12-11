#!/usr/bin/env python3
"""生成 StockScope 靜態網頁（讀 data/latest.json）。"""
from __future__ import annotations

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


def _macd_js() -> str:
    """讀取 MACD 面板渲染器（同 Finviz 圖共用座標系）。"""
    if MACD_JS_FILE.exists():
        return MACD_JS_FILE.read_text(encoding="utf-8")
    return ""


def _load_charts() -> set:
    """讀 Finviz 官方圖 manifest，回傳有圖嘅 ticker 集合。

    圖本身係 docs/data/charts/{TICKER}.webp，前端用 <img src> 直接攞，
    由瀏覽器自己 cache（比 base64 內嵌細 18 倍，且 git 可 delta 壓縮）。
    """
    if not CHARTS_FILE.exists():
        print(f"⚠️ 搵唔到 charts/index.json — 圖卡會用自繪 SVG")
        return set()
    try:
        d = json.loads(CHARTS_FILE.read_text(encoding="utf-8"))
        tk = set(d.get("tickers") or [])
        print(f"✅ {len(tk)} 張 Finviz 官方圖 ({d.get('fmt', '?')}"
              f"{' lossless' if d.get('lossless') else ''})"
              + (f"，{len(d.get('miss') or [])} 張缺" if d.get("miss") else ""))
        return tk
    except Exception as e:  # noqa: BLE001
        print(f"⚠️ charts/index.json 讀取失敗：{e}")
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
--text:#0f172a;--muted:#475569;--faint:#94a3b8;--green:#16a34a;--red:#dc2626;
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
.tk{font-weight:800;font-size:12.5px}
.nm{font-size:10px;color:var(--faint);max-width:190px;overflow:hidden;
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
.chart-nm{font-size:11px;color:var(--faint);margin-top:1px}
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
padding:11px 12px 9px;overflow:hidden;transition:border-color .13s,transform .13s,box-shadow .13s}
.fvcard:hover{border-color:#5b8def;transform:translateY(-2px);
box-shadow:0 10px 30px rgba(0,0,0,.55),0 0 0 1px rgba(91,141,239,.3)}
.fvhd{display:flex;align-items:center;gap:8px;margin:0 0 7px;flex-wrap:wrap}
.fvtk{font-size:17px;font-weight:800;letter-spacing:-.4px}
.fvnm{font-size:11px;color:var(--faint);flex:1;min-width:0;overflow:hidden;
text-overflow:ellipsis;white-space:nowrap}
.fvpcx{font-size:10px;font-weight:800;padding:2px 7px;border-radius:4px;
background:linear-gradient(135deg,rgba(168,85,247,.3),rgba(236,72,153,.26));
color:#e879f9;box-shadow:0 0 0 1px rgba(168,85,247,.35) inset}
.fvpx{font-size:15px;font-weight:800}
.fvch{font-size:12.5px;font-weight:700}
.fvsc{font-size:14px;font-weight:800}
.fvimg{width:100%;display:block;border-radius:6px 6px 0 0;background:#fff}
.fvmw{padding:5px 0 0;background:#fff;border-radius:0 0 6px 6px;border-top:1px solid #e6e9ef}
.fvml{display:flex;align-items:center;gap:10px;font-size:9.5px;color:#64748b;
font-weight:700;padding:0 7px 2px;letter-spacing:.03em}
.fvml i{display:inline-block;width:11px;height:2px;border-radius:1px;margin-right:3px;
vertical-align:middle}
.fvml .m{background:#3b82f6}
.fvml .s{background:#f59e0b}
.fvml .h{background:#14b8a6}
.fvperf{padding:9px 13px;font-size:11px;color:var(--faint);border-top:1px solid var(--line)}
"""

JS = r"""
const $=s=>document.querySelector(s);
let DATA=null,FILTER='all',SORT={key:'score',dir:-1},Q='';
let VIEW=localStorage.getItem('ss_view')||'cards';
let CHARTS=new Set(window.__CHARTS__||[]);   // 有官方圖嘅 ticker
const TKEY='ss_theme';
const setTheme=t=>{document.documentElement.dataset.theme=t;localStorage.setItem(TKEY,t)};
setTheme(localStorage.getItem(TKEY)||'dark');
if($('#theme'))$('#theme').onclick=()=>setTheme(
  document.documentElement.dataset.theme==='dark'?'light':'dark');
const money=v=>v==null?'\u2014':'$'+(v>=1000?v.toLocaleString('en-US',{maximumFractionDigits:0}):v.toFixed(2));
const pct=v=>v==null?'\u2014':(v>=0?'+':'')+v.toFixed(2)+'%';
const cls=v=>v==null?'':v>=0?'up':'dn';

const SCACHE=new Map();
function sparkSvg(ohlc, big){
  if(!ohlc||!ohlc.c||ohlc.c.length<3)
    return '<span class="sp-empty">\u2014</span>';
  const WD=big?240:92, HT=big?66:34;
  const k=WD+'|'+ohlc.c[0]+':'+ohlc.c[ohlc.c.length-1]+':'+ohlc.c.length;
  if(SCACHE.has(k))return SCACHE.get(k);

  // 大圖用最近 90 根（每根 ~2.6px，睇得清楚）；細圖用全部
  const nAll=ohlc.c.length;
  const from=big?Math.max(0,nAll-90):0;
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
  const X=x=>4+((WD-8)/n)*(x+0.5);   // 每根中心
  const bw=Math.max(1.4,((WD-8)/n)*0.68);

  let g='';

  // 由高到低嘅淡格線（大圖才有）
  if(big){
    for(let q=1;q<=3;q++){
      const yy=(padT+(HT-padT-padB)*(q/4)).toFixed(1);
      g+='<line x1="0" y1="'+yy+'" x2="'+WD+'" y2="'+yy+'" stroke="#1e293b" stroke-width=".7"/>';
    }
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
  const lx=X(n-1).toFixed(1), ly=y(C[nAll-1]).toFixed(1);
  g+='<circle cx="'+lx+'" cy="'+ly+'" r="'+(big?'2.6':'1.6')+'" fill="#5b8def"/>';

  const svg='<svg class="'+(big?'spark-lg':'spark')+'" viewBox="0 0 '+WD+' '+HT+
    '" width="'+WD+'" height="'+HT+'" preserveAspectRatio="none">'+g+'</svg>';
  SCACHE.set(k,svg);return svg;
}
function sc(v){return v>=78?'var(--green)':v>=68?'var(--cyan)':v>=55?'var(--amber)':'var(--red)'}
function gcls(g){return (g==='A'||g==='B'||g==='C'||g==='D'||g==='F')?g:'q'}
function filtered(){
  let o=DATA.rows||[];
  if(FILTER==='stock')o=o.filter(r=>r.type==='stock');
  else if(FILTER==='etf')o=o.filter(r=>r.type==='etf');
  else if(FILTER==='80')o=o.filter(r=>(r.score||0)>=80);
  else if(FILTER==='65')o=o.filter(r=>(r.score||0)>=65);
  else if(FILTER==='20p')o=o.filter(r=>(r.pattern_count||0)>=20);
  if(Q){const q=Q.toLowerCase();o=o.filter(r=>(r.ticker||'').toLowerCase().includes(q)||(r.name||'').toLowerCase().includes(q))}
  const k=SORT.key,d=SORT.dir;
  return [...o].sort((a,b)=>{
    let x=a[k],y=b[k];
    if(x==null)return 1;if(y==null)return -1;
    if(typeof x==='string')return x.localeCompare(y)*d;
    return (x-y)*d;
  });
}
function drawCards(rows){
  const t0=performance.now();
  let h='<div class="fvgrid">';
  for(const r of rows){
    const tk=r.ticker||'', has=CHARTS.has(tk);
    const pc=r.pattern_count||0;
    h+='<div class="fvcard" data-chart="'+tk+'"><div class="fvhd">'+
      '<span class="fvtk">'+tk+'</span>'+
      '<span class="g g-'+gcls(r.grade)+'">'+(r.grade||'?')+'</span>'+
      '<span class="fvpcx">'+pc+' \u5f62\u614b</span>'+
      '<span class="fvnm">'+(r.name||'')+'</span>'+
      '<span class="fvpx">'+money(r.price)+'</span>'+
      '<span class="fvch '+cls(r.change_pct)+'">'+pct(r.change_pct)+'</span>'+
      '<span class="fvsc" style="color:'+sc(r.score||0)+'">'+(r.score||0).toFixed(0)+'</span>'+
    '</div>';
    if(has){
      h+='<img class="fvimg" loading="lazy" decoding="async" alt="'+tk+'" '+
         'src="data/charts/'+encodeURIComponent(tk)+'.webp" '+
         'width="466" height="219">'+
         '<div class="fvmw">'+
           '<div class="fvml"><span><i class="m"></i>MACD</span>'+
           '<span><i class="s"></i>Signal</span><span><i class="h"></i>Histogram</span>'+
           '<span style="margin-left:auto">(12,26,9) \u00b7 \u6700\u5f8c 80 \u65e5</span></div>'+
           macdPanel(r.ohlc&&r.ohlc.m, r.ohlc&&r.ohlc.sg, r.ohlc&&r.ohlc.mh, r.ohlc&&r.ohlc.t, 88)+
         '</div>';
    }else{
      // 冇抓到官方圖 → fallback 用自繪
      h+='<div style="background:#fff;border-radius:6px;padding:4px">'+
         sparkSvg(r.ohlc,true)+'</div>'+
         '<div class="fvmw"><div class="fvml"><span><i class="m"></i>MACD</span>'+
         '<span><i class="s"></i>Signal</span><span><i class="h"></i>Histogram</span></div>'+
         macdPanel(r.ohlc&&r.ohlc.m, r.ohlc&&r.ohlc.sg, r.ohlc&&r.ohlc.mh, r.ohlc&&r.ohlc.t, 88)+
         '</div>';
    }
    h+='</div>';
  }
  h+='</div><div class="fvperf">\u986f\u793a '+rows.length+' / '+DATA.rows.length+
     ' \u96bb \u00b7 '+Math.round(performance.now()-t0)+' ms'+
     (CHARTS.size?' \u00b7 Finviz \u5b98\u65b9\u5716':' \u00b7 \u81ea\u7e6a\u5716')+
     '</div>';
  $('#body').innerHTML=h;
  $('#body').classList.add('cards');
  document.querySelectorAll('#body .fvcard').forEach(c=>{
    c.onclick=()=>openChart(c.dataset.chart);
  });
}

function draw(){
  const rows=filtered();
  if(!rows.length){$('#body').innerHTML='<div style="padding:40px;text-align:center;color:var(--faint)">\u6c92\u7b26\u5408\u689d\u4ef6\u5605\u80a1\u7968</div>';return}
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
      '<div class="nm">'+(r.name||'')+'</div></td>'+
      '<td>'+money(r.price)+'</td>'+
      '<td class="'+cls(r.change_pct)+'">'+pct(r.change_pct)+'</td>'+
      '<td class="ch-col"><div class="chwrap" data-chart="'+(r.ticker||'')+'" title="撳一下睇完整 K 線圖">'+
      sparkSvg(r.ohlc,true)+'<span class="ch-zoom">\u2922</span></div></td>'+
      '<td><span class="pc '+pcls+'">'+pc+'</span></td>'+
      '<td><span class="rs"><span class="rs-n rs-'+lvl+'">'+rs+'/8</span>'+
      (wd?'<b class="rs-w">W'+w+'</b>':'')+'</span></td>'+
      '<td style="font-weight:800;color:'+sc(r.score||0)+'">'+(r.score||0).toFixed(0)+'</td>'+
      '<td><span class="g g-'+gcls(r.grade)+'">'+(r.grade||'?')+'</span></td></tr>';
  }
  h+='</tbody></table><div style="padding:9px 13px;font-size:11px;color:var(--faint);'+
     'border-top:1px solid var(--line)">\u986f\u793a '+rows.length+' / '+DATA.rows.length+' \u96bb</div>';
  $('#body').innerHTML=h;
  document.querySelectorAll('thead th[data-s]').forEach(th=>{
    th.onclick=()=>{const k=th.dataset.s;
      if(SORT.key===k)SORT.dir*=-1;else SORT={key:k,dir:k==='ticker'?1:-1};
      draw();};
  });
}
document.querySelectorAll('.chip[data-f]').forEach(b=>{
  b.onclick=()=>{document.querySelectorAll('.chip[data-f]').forEach(x=>x.classList.remove('on'));
    b.classList.add('on');FILTER=b.dataset.f;draw();};
});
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
let qt;
if($('#q'))$('#q').oninput=e=>{clearTimeout(qt);qt=setTimeout(()=>{Q=e.target.value.trim();draw()},180)};
(function init(){
  DATA=window.__DATA__;
  const rows=DATA.rows||[];
  const n=rows.length||1;
  const avg=rows.reduce((s,r)=>s+(r.score||0),0)/n;
  const avgp=rows.reduce((s,r)=>s+(r.pattern_count||0),0)/n;
  const strong=rows.filter(r=>(r.pattern_count||0)>=20).length;
  const top=[...rows].sort((a,b)=>(b.score||0)-(a.score||0))[0];
  const b=DATA.backtest&&DATA.backtest.baseline&&DATA.backtest.baseline['20'];
  $('#stats').innerHTML=
    '<div class="stat"><div class="stat-k">\u5df2\u8a55\u5206</div><div class="stat-v">'+DATA.scored+
    '<small>/'+DATA.universe+'</small></div><div class="stat-s">'+DATA.errors+' \u96bb\u5931\u6557</div></div>'+
    '<div class="stat"><div class="stat-k">\u5e73\u5747\u5206</div><div class="stat-v" style="color:'+sc(avg)+'">'+
    avg.toFixed(0)+'<small>/100</small></div><div class="stat-s">\u6574\u9ad4\u5e73\u5747</div></div>'+
    '<div class="stat"><div class="stat-k">\u5e73\u5747\u5f62\u614b</div><div class="stat-v">'+avgp.toFixed(1)+
    '<small>\u500b</small></div><div class="stat-s">\u6bcf\u96bb\u80a1\u7968</div></div>'+
    '<div class="stat"><div class="stat-k">\u5f62\u614b\u5f37\u529b</div><div class="stat-v" style="color:var(--purple)">'+
    strong+'<small>/'+rows.length+'</small></div><div class="stat-s">20+ \u500b\u5f62\u614b</div></div>'+
    '<div class="stat"><div class="stat-k">\u6700\u9ad8\u5206</div><div class="stat-v" style="color:var(--cyan)">'+
    (top?top.ticker:'\u2014')+'</div><div class="stat-s">'+(top?top.score+' \u00b7 '+(top.label_zh||''):'')+'</div></div>';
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
      (b?'\u3002\u57fa\u6e96\u4e2d\u4f4d\u6578 '+b.median+'%\uff0c\u52dd\u7387 '+b.win+'%\uff08n='+b.n.toLocaleString()+'\uff09':'')+'\u3002';
  }
  $('#foot').innerHTML='StockScope v'+DATA.version+' \u00b7 \u8cc7\u6599\u6642\u9593 '+DATA.generated+
    '<br>\u81ea\u52d5\u66f4\u65b0\uff1a\u6bcf\u665a 23:20\uff08\u9999\u6e2f\u6642\u9593\uff09'+
    '<br><a href="../pattern_scan_report.html">\u2190 睇\u539f\u6709\u8a73\u7d30\u5f62\u614b\u5831\u544a\uff08\u542b\u8d70\u52e2\u5716\uff09</a>'+
    '<br><a href="../index.html">\u2190 \u8fd4\u4e3b\u9801</a>';
})();
"""


def build():
    if not DATA.exists():
        print(f"⚠️ 搵唔到 {DATA} — 跳過")
        return 1

    d = json.loads(DATA.read_text(encoding="utf-8"))
    charts = _load_charts()          # set() of tickers that have .webp
    charts_json = json.dumps(sorted(charts), ensure_ascii=False,
                             separators=(",", ":"))
    payload = json.dumps(d, ensure_ascii=False, separators=(",", ":"))

    page = (
        '<!DOCTYPE html>\n<html lang="zh-HK" data-theme="dark">\n<head>\n'
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'
        '<title>StockScope — 形態評分</title>\n'
        f'<style>{CSS}</style>\n'
        '</head>\n<body>\n'
        '<header><div class="wrap hd">\n'
        '  <div class="brand"><div class="brand-mark">'
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#fff" '
        'stroke-width="2.6" stroke-linecap="round"><path d="M3 17l5-6 4 3 5-7"/>'
        '<circle cx="20" cy="7" r="1.6" fill="#fff"/></svg></div>'
        'StockScope</div>\n'
        f'  <span class="pill">● {html.escape(d["date"])}</span>\n'
        '  <div class="spacer"></div>\n'
        '  <button class="icon-btn" id="theme" title="切換主題">'
        '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2"><circle cx="12" cy="12" r="4.5"/>'
        '<path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4'
        'M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg></button>\n'
        '</div></header>\n\n'
        '<main class="wrap">\n'
        '  <div class="hero">\n'
        '    <h1>全部美股 · 形態評分</h1>\n'
        '    <div class="sub">45 個技術形態 · 8 維度共振 · 回測加權評分 · 每晚自動更新</div>\n'
        '  </div>\n'
        '  <div class="stats" id="stats"></div>\n'
        '  <div class="card">\n'
        '    <div class="filters">\n'
        '      <button class="chip on" data-f="all">全部</button>\n'
        '      <button class="chip" data-f="stock">股票</button>\n'
        '      <button class="chip" data-f="etf">ETF</button>\n'
        '      <button class="chip" data-f="80">80 分以上</button>\n'
        '      <button class="chip" data-f="65">65 分以上</button>\n'
        '      <button class="chip" data-f="20p">20+ 形態</button>\n'
        '      <input type="search" id="q" placeholder="搜尋代號或公司名…">\n'
        '      <div class="viewtog"><button data-v="cards" class="on">\u5716\u5361</button>'
        '<button data-v="table">\u8868\u683c</button></div>\n'
        '    </div>\n'
        '    <div class="chart-hint">\u25b6 \u8d70\u52e2\u5716\u5df2\u653e\u5927\uff1a'
        '\u9f20\u6a19\u79fb\u4e0a\u53bb\u5373\u6642\u653e\u5927 1.8\u500d \u00b7 '
        '\u64b3\u4e00\u4e0b\u7747\u5b8c\u6574 K \u7dda + \u6210\u4ea4\u91cf + MACD</div>\n'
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
        '    <div class="chart-note">\u65e5\u7dda \u00b7 SMA 20/50/200 '
        '\u00b7 MACD(12,26,9) \u00b7 \u6210\u4ea4\u91cf'
        '<span style="opacity:.6"> \u2014 \u6578\u64da\u70ba\u6700\u65b0 120 \u500b\u4ea4\u6613\u65e5</span></div>\n'
        '  </div>\n'
        '  </div>\n\n'
        '  <div class="note" id="note" style="display:none"></div>\n'
        '  <footer><div id="foot"></div></footer>\n'
        '</main>\n\n'
        f'<script>window.__DATA__={payload};</script>\n'
        f'<script>window.__CHARTS__={charts_json};</script>\n'
        f'<script>{_macd_js()}</script>\n'
        f'<script>{_chart_js()}</script>\n'
        f'<script>{JS}</script>\n'
        '</body>\n</html>\n'
    )
    OUT.write_text(page, encoding="utf-8")
    print(f"✅ 已生成 {OUT.name}  ({OUT.stat().st_size / 1024:.0f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(build())
