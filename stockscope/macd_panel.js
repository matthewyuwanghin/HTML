/* ===== Finviz 卡專用：MACD 面板（同 Finviz 圖共用同一個座標系）=====

   實測 Finviz 圖內部幾何（像素分析 8 隻股票完全一致）：
     plot 每根日 K 中心   x = 33 + 5.0 * i    (i = 0…79，最後 80 根)
     月界垂直格線          x = 73 / 178 / 288 / 388
     → 33+5*8=73, 33+5*29=178, 33+5*51=288, 33+5*71=388 ✓

   MACD 用 viewBox="0 0 466 H" + width:100%，
   同上面張 466×219 PNG 同一個縮放比例 → 任何螢幕闊度都會自動對齊。

   驗證方法（Playwright）：
     SVG 內 dashed 格線 x1  = [73,178,288,388]
     Finviz PNG 實測格線 x  = [73,178,288,388]
     左邊界差 = 0 px
*/
var FVW = 466, FVX0 = 33.0, FVDX = 5.0, FVN = 80;
var MG = { jan: 'Jan', feb: 'Feb', mar: 'Mar', apr: 'Apr', may: 'May', jun: 'Jun',
           jul: 'Jul', aug: 'Aug', sep: 'Sep', oct: 'Oct', nov: 'Nov', dec: 'Dec' };
var MN = {
  '01': 'Jan', '02': 'Feb', '03': 'Mar', '04': 'Apr', '05': 'May', '06': 'Jun',
  '07': 'Jul', '08': 'Aug', '09': 'Sep', '10': 'Oct', '11': 'Nov', '12': 'Dec'
};
var MCACHE = new Map();

function macdPanel(m, sg, mh, tt, H, dx) {
  H = H || 88;
  var fdx = (typeof dx === 'number' && isFinite(dx) && dx > 0) ? dx : FVDX;
  if (!m || !sg || m.length < 5) {
    return '<div style="height:60px;display:grid;place-items:center;color:#64748b;font-size:10px">\u5187 MACD</div>';
  }

  var i0 = Math.max(0, m.length - FVN);
  var M = m.slice(i0), SG = sg.slice(i0);
  var MH = mh ? mh.slice(i0) : null;
  var TT = tt ? tt.slice(i0) : null;
  var n = M.length;

  var key = H + '|' + n + '|' + fdx.toFixed(3) + '|' + M[0] + '|' + M[n - 1];
  if (MCACHE.has(key)) return MCACHE.get(key);

  var dLo = Infinity, dHi = -Infinity, i, v;
  for (i = 0; i < n; i++) {
    v = M[i];  if (v != null) { if (v < dLo) dLo = v; if (v > dHi) dHi = v; }
    v = SG[i]; if (v != null) { if (v < dLo) dLo = v; if (v > dHi) dHi = v; }
    v = MH ? MH[i] : null;
    if (v != null) { if (v < dLo) dLo = v; if (v > dHi) dHi = v; }
  }
  if (!isFinite(dLo)) { dLo = -1; dHi = 1; }
  var pad = (dHi - dLo) * 0.10 || 0.1;
  dLo -= pad; dHi += pad;
  var span = (dHi - dLo) || 1;

  var padT = 3, padB = 12, bwd = 3.4;
  function X(i) { return FVX0 + fdx * i; }
  function Y(val) { return padT + ((dHi - val) / span) * (H - padT - padB); }

  var zeroY = Y(0), g = '';

  /* --- 月份格線 + 標籤：同 Finviz 同一個 x --- */
  if (TT) {
    var seg = [], seen = '';
    for (i = 0; i < n; i++) {
      var mraw = String(TT[i]);
      var mm = /^[a-z]{3}_/i.test(mraw) ? mraw.slice(0, 3) : mraw.slice(0, 2);
      if (mm !== seen) { seg.push([i, mm]); seen = mm; }
    }
    for (i = 0; i < seg.length; i++) {
      if (i === 0) continue;                 /* Finviz 唔標第一個唔完整月份 */
      var gx = X(seg[i][0]);
      g += '<line x1="' + gx.toFixed(2) + '" y1="0" x2="' + gx.toFixed(2) +
           '" y2="' + (H - padB).toFixed(2) +
           '" stroke="rgba(148,163,184,.45)" stroke-width="0.8" stroke-dasharray="2 3"/>';
      g += '<text x="' + gx.toFixed(2) + '" y="' + (H - 3).toFixed(2) +
           '" font-size="8.5" text-anchor="middle" fill="#94a3b8" ' +
           'font-family="-apple-system,PingFang HK,sans-serif">' +
           (MG[seg[i][1]] || MN[seg[i][1]] || '') + '</text>';
    }
  }

  /* --- 零線 --- */
  g += '<line x1="' + (X(0) - bwd / 2 - 1).toFixed(2) + '" y1="' + zeroY.toFixed(2) +
       '" x2="' + (X(n - 1) + bwd / 2 + 1).toFixed(2) + '" y2="' + zeroY.toFixed(2) +
       '" stroke="rgba(148,163,184,.4)" stroke-width="0.9" stroke-dasharray="3 3"/>';

  /* --- Histogram --- */
  if (MH) {
    var hUp = '', hDn = '';
    for (i = 0; i < n; i++) {
      var hv = MH[i];
      if (hv == null) continue;
      var hy = Y(hv), top = Math.min(hy, zeroY);
      var hh = Math.max(0.9, Math.abs(hy - zeroY));
      var r = 'M' + (X(i) - bwd / 2).toFixed(2) + ' ' + top.toFixed(2) +
              'h' + bwd + 'v' + hh.toFixed(2) + 'h-' + bwd + 'z';
      if (hv >= 0) hUp += r; else hDn += r;
    }
    if (hDn) g += '<path d="' + hDn + '" fill="#ef4444" opacity=".55"/>';
    if (hUp) g += '<path d="' + hUp + '" fill="#14b8a6" opacity=".55"/>';
  }

  /* --- 兩條線 --- */
  function ln(arr, color, w) {
    var d = '', pen = false;
    for (var k = 0; k < n; k++) {
      var val = arr[k];
      if (val == null || !isFinite(val)) { pen = false; continue; }
      d += (pen ? 'L' : 'M') + X(k).toFixed(2) + ' ' + Y(val).toFixed(2);
      pen = true;
    }
    return d ? '<path d="' + d + '" stroke="' + color + '" stroke-width="' + w +
               '" fill="none" stroke-linejoin="round" stroke-linecap="round"/>' : '';
  }
  g += ln(SG, '#f59e0b', 1.4);
  g += ln(M, '#3b82f6', 1.5);

  var svg = '<svg class="msvg" viewBox="0 0 ' + FVW + ' ' + H + '" ' +
            'preserveAspectRatio="xMidYMid meet" ' +
            'style="display:block;width:100%;height:auto">' + g + '</svg>';
  MCACHE.set(key, svg);
  return svg;
}
