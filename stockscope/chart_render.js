/* Finviz 式完整圖表渲染器 —— 依賴主 script 嘅 $ / money / pct / cls / sc */
(function(){
'use strict';

/* 本地 esc（主 script 冇），IIFE 內宣告唔會撞名 */
function esc(v){
  return String(v==null?'':v).replace(/[&<>"']/g,function(c){
    return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];
  });
}

/* ================================================================
   Finviz 式完整圖表
   主圖：K 線 + SMA20/50/200 + 價格軸
   副圖：成交量柱
   副圖：MACD + Signal + Histogram
   ================================================================ */
function fullChart(ohlc, opts){
  if(!ohlc || !ohlc.c || ohlc.c.length < 10)
    return '<div class="chart-empty">冇足夠歷史數據</div>';
  opts = opts || {};
  const W = opts.w || 900, SIDE = 52;
  const PH = 260, VH = 54, MH = 74, PAD = 8;
  const H = PH + VH + MH + PAD * 3;
  const n = ohlc.c.length;
  const cw = (W - SIDE - 8) / n;         // 每根蠟燭闊度
  const bw = Math.max(1.4, cw * 0.66);

  /* ---- 主圖 Y 軸範圍（包含均線）---- */
  let hi = -Infinity, lo = Infinity;
  for(let i=0;i<n;i++){
    if(ohlc.h[i] > hi) hi = ohlc.h[i];
    if(ohlc.l[i] < lo) lo = ohlc.l[i];
  }
  ['s20','s50','s200'].forEach(k=>{
    (ohlc[k]||[]).forEach(v=>{
      if(v==null) return;
      if(v>hi) hi=v; if(v<lo) lo=v;
    });
  });
  const priceSpan = (hi-lo)||1;
  const py = v => PAD + PH*(1-(v-lo)/priceSpan);
  const px = i => 4 + cw*i + cw/2;

  /* ---- 成交量 ---- */
  const vmax = Math.max.apply(null, ohlc.v||[1]) || 1;
  const vy0 = PAD*2 + PH;
  const vy = v => vy0 + VH*(1 - v/vmax);

  /* ---- MACD ---- */
  const mv = (ohlc.m||[]).concat(ohlc.sg||[], ohlc.mh||[]).filter(x=>x!=null);
  const mAbs = mv.length ? Math.max.apply(null, mv.map(Math.abs)) : 1;
  const my0 = vy0 + VH + PAD;
  const my = v => my0 + MH/2 - (v/mAbs)*(MH/2 - 4);

  let g = '';

  /* ---------- 主圖網格 + 右側價格軸 ---------- */
  const niceTicks = (()=>{
    const raw = priceSpan/5;
    const mag = Math.pow(10, Math.floor(Math.log10(raw)));
    const norm = raw/mag;
    const step = (norm<=1?1:norm<=2?2:norm<=5?5:10)*mag;
    const out = [];
    for(let v=Math.ceil(lo/step)*step; v<=hi; v+=step) out.push(v);
    return out;
  })();
  niceTicks.forEach(v=>{
    const y = py(v);
    g += `<line x1="4" y1="${y.toFixed(1)}" x2="${W-SIDE}" y2="${y.toFixed(1)}"
            stroke="rgba(148,163,184,.13)" stroke-width="1"/>`;
    g += `<text x="${W-SIDE+6}" y="${(y+3.5).toFixed(1)}" fill="#94a3b8"
            font-size="9.5" font-family="ui-monospace,monospace">${v>=100?v.toFixed(0):v.toFixed(2)}</text>`;
  });

  /* ---------- 蠟燭 + 影線 ---------- */
  for(let i=0;i<n;i++){
    const o = ohlc.o?.[i] ?? ohlc.c[i];
    const cl = ohlc.c[i];
    const up = cl >= o;
    const col = up ? '#22c55e' : '#ef4444';
    const cx = px(i);
    // 影線
    g += `<line x1="${cx.toFixed(1)}" y1="${py(ohlc.h[i]).toFixed(1)}"
            x2="${cx.toFixed(1)}" y2="${py(ohlc.l[i]).toFixed(1)}"
            stroke="${col}" stroke-width=".85" opacity=".75"/>`;
    // 實體
    const yo = py(o), yc = py(cl);
    const top = Math.min(yo,yc), bh = Math.max(1, Math.abs(yc-yo));
    g += `<rect x="${(cx-bw/2).toFixed(1)}" y="${top.toFixed(1)}"
            width="${bw.toFixed(1)}" height="${bh.toFixed(1)}"
            fill="${col}" opacity=".92"/>`;
  }

  /* ---------- 均線 ---------- */
  const MA = [
    ['s20',  '#f472b6', 'SMA20'],
    ['s50',  '#fbbf24', 'SMA50'],
    ['s200', '#a78bfa', 'SMA200'],
  ];
  MA.forEach(([k,col])=>{
    const arr = ohlc[k]||[];
    let pts = [];
    for(let i=0;i<n;i++){
      const v = arr[i];
      if(v==null) continue;
      pts.push(px(i).toFixed(1)+','+py(v).toFixed(1));
    }
    if(pts.length > 1)
      g += `<polyline points="${pts.join(' ')}" fill="none" stroke="${col}"
              stroke-width="1.4" opacity=".92"/>`;
  });

  /* ---------- 現價線 ---------- */
  const last = ohlc.c[n-1];
  g += `<line x1="4" y1="${py(last).toFixed(1)}" x2="${W-SIDE}" y2="${py(last).toFixed(1)}"
          stroke="#e8edf7" stroke-width="1" stroke-dasharray="3,3" opacity=".5"/>`;
  g += `<rect x="${W-SIDE}" y="${(py(last)-7).toFixed(1)}" width="${SIDE-4}" height="14"
          fill="#e8edf7" rx="3" opacity=".9"/>`;
  g += `<text x="${W-SIDE+5}" y="${(py(last)+3.5).toFixed(1)}" fill="#0a0e17"
          font-size="9.5" font-weight="700" font-family="ui-monospace,monospace">${last.toFixed(2)}</text>`;

  /* ---------- 成交量 ---------- */
  g += `<line x1="4" y1="${vy0}" x2="${W-SIDE}" y2="${vy0}"
          stroke="rgba(148,163,184,.2)" stroke-width="1"/>`;
  g += `<rect x="4" y="${vy0+1}" width="46" height="13" rx="3"
          fill="rgba(10,14,23,.82)"/>`;
  g += `<text x="7" y="${vy0+10}" fill="#64748b" font-size="8.5">成交量</text>`;
  for(let i=0;i<n;i++){
    const o = ohlc.o?.[i] ?? ohlc.c[i];
    const up = ohlc.c[i] >= o;
    const bh2 = Math.max(1, VH * ((ohlc.v?.[i]||0)/vmax));
    g += `<rect x="${(px(i)-bw/2).toFixed(1)}" y="${(vy0+VH-bh2).toFixed(1)}"
            width="${bw.toFixed(1)}" height="${bh2.toFixed(1)}"
            fill="${up?'#22c55e':'#ef4444'}" opacity=".55"/>`;
  }

  /* ---------- MACD ---------- */
  g += `<line x1="4" y1="${my0}" x2="${W-SIDE}" y2="${my0}"
          stroke="rgba(148,163,184,.2)" stroke-width="1"/>`;
  g += `<rect x="4" y="${my0+1}" width="92" height="13" rx="3"
          fill="rgba(10,14,23,.82)"/>`;
  g += `<text x="7" y="${my0+10}" fill="#64748b" font-size="8.5">MACD (12, 26, 9)</text>`;
  // 零軸
  g += `<line x1="4" y1="${my(0).toFixed(1)}" x2="${W-SIDE}" y2="${my(0).toFixed(1)}"
          stroke="rgba(148,163,184,.28)" stroke-width="1"/>`;
  // Histogram
  for(let i=0;i<n;i++){
    const h = (ohlc.mh||[])[i];
    if(h==null) continue;
    const y0 = my(0), y1 = my(h);
    const top = Math.min(y0,y1), bh3 = Math.max(1, Math.abs(y1-y0));
    g += `<rect x="${(px(i)-bw/2).toFixed(1)}" y="${top.toFixed(1)}"
            width="${bw.toFixed(1)}" height="${bh3.toFixed(1)}"
            fill="${h>=0?'#22c55e':'#ef4444'}" opacity=".5"/>`;
  }
  // MACD 線 + Signal
  [['m','#5b8def'],['sg','#f97316']].forEach(([k,col])=>{
    const arr = ohlc[k]||[];
    let pts = [];
    for(let i=0;i<n;i++){
      const v = arr[i];
      if(v==null) continue;
      pts.push(px(i).toFixed(1)+','+my(v).toFixed(1));
    }
    if(pts.length > 1)
      g += `<polyline points="${pts.join(' ')}" fill="none" stroke="${col}"
              stroke-width="1.35" opacity=".95"/>`;
  });

  /* ---------- X 軸日期 ---------- */
  const stepT = Math.max(1, Math.floor(n/6));
  for(let i=0;i<n;i+=stepT){
    const t = (ohlc.t||[])[i];
    if(!t) continue;
    // 夾住文字，避免第一個/最後一個日期被切
    const tx = Math.max(18, Math.min(W - SIDE - 18, px(i)));
    g += `<text x="${tx.toFixed(1)}" y="${H-1}" fill="#64748b"
            font-size="8.5" text-anchor="middle">${t}</text>`;
  }

  /* ---------- 圖例 ---------- */
  let lx = 8;
  const leg = (col,label)=>{
    const s = `<line x1="${lx}" y1="9" x2="${lx+11}" y2="9" stroke="${col}" stroke-width="2"/>
      <text x="${lx+15}" y="12" fill="#94a3b8" font-size="9">${label}</text>`;
    lx += 15 + label.length*5.6 + 12;
    return s;
  };
  const legend = leg('#f472b6','SMA20') + leg('#fbbf24','SMA50') +
                 leg('#a78bfa','SMA200') + leg('#5b8def','MACD') +
                 leg('#f97316','Signal');

  return `<svg class="full-chart" viewBox="0 0 ${W} ${H+10}" width="100%"
            preserveAspectRatio="xMidYMid meet" style="max-width:${W}px"
            xmlns="http://www.w3.org/2000/svg">${legend}${g}</svg>`;
}

/* ---------- 圖表展開 ---------- */
function openChart(ticker){
  const r = (window.__DATA__.rows||[]).find(x => x.ticker === ticker);
  if(!r) return;
  const panel = $('#chart-panel');
  if(!panel) return;
  $('#ctk').textContent = r.ticker;
  $('#cnm').textContent = r.name || '';
  const col = sc(r.score||0);
  $('#cmeta').innerHTML =
    `<span style="font-size:13px;font-weight:800">${money(r.price)}</span>` +
    `<span class="${cls(r.change_pct)}" style="font-size:12px;font-weight:700">${pct(r.change_pct)}</span>` +
    `<span class="g g-${esc(String(r.grade||'?'))}" style="width:24px;height:24px;font-size:11px">${esc(String(r.grade||'?'))}</span>` +
    `<span style="font-size:12px;color:${col};font-weight:700">${(r.score||0).toFixed(0)} 分</span>` +
    `<span class="pc ${(r.pattern_count||0)>=20?'pc-3':(r.pattern_count||0)>=15?'pc-2':'pc-1'}">${r.pattern_count||0} 形態</span>`;
  // 彈窗內按實際可用寬度畫圖（最少 640，最多 1080）
  const avail = Math.max(640, Math.min(1080, (window.innerWidth||1200) - 100));
  $('#cbody').innerHTML = fullChart(r.ohlc, {w: avail});

  const modal = $('#chart-modal');
  if(modal){
    modal.classList.add('on');
    document.body.style.overflow = 'hidden';   // 鎖住背景捲動
    panel.scrollTop = 0;
  } else {
    panel.style.display = 'block';
  }

  // 高亮該行
  document.querySelectorAll('tbody tr').forEach(tr=>tr.classList.remove('row-on'));
  const tr = document.querySelector(`tbody tr[data-t="${ticker}"]`);
  if(tr) tr.classList.add('row-on');
}

function closeChart(){
  const modal = $('#chart-modal');
  if(modal) modal.classList.remove('on');
  const panel = $('#chart-panel');
  if(panel) panel.style.display = '';   // 還原（modal 用 .on 控制顯示）
  document.body.style.overflow = '';
  document.querySelectorAll('tbody tr').forEach(tr=>tr.classList.remove('row-on'));
}

/* ESC 關閉 + 視窗大細改變時重畫 */
document.addEventListener('keydown', function(e){
  if(e.key === 'Escape') closeChart();
});
let _rzT;
window.addEventListener('resize', function(){
  const modal = $('#chart-modal');
  if(!modal || !modal.classList.contains('on')) return;
  clearTimeout(_rzT);
  _rzT = setTimeout(function(){
    const act = document.querySelector('tbody tr.row-on');
    if(act) openChart(act.dataset.t);
  }, 220);
});

document.addEventListener('click', e => {
  const b = e.target.closest('[data-chart]');
  if(b) openChart(b.dataset.chart);
});


/* 導出 */
window.fullChart  = fullChart;
window.openChart  = openChart;
window.closeChart = closeChart;
})();
