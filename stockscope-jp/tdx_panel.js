/* ===== Finviz 卡專用：通達信「頂底」複合指標面板 =====

   同 MACD 面板共用同一個座標系（見 macd_panel.js）：
     plot 每根日 K 中心   x = 33 + 5.0 * i    (i = 0…79，最後 80 根)
     月界垂直格線          x = 73 / 178 / 288 / 388

   指標公式（通達信 TDX）：
     CS:=(CLOSE-LLV(LOW,8))/(HHV(HIGH,8)-LLV(LOW,8))*100;
     YJD:=EMA(CS,3);
     趋势线:=3*SMA(27日擺動,5,1)-2*SMA(SMA(27日擺動,5,1),3,1);
     顶部:=EMA(60日擺動,5);
     顶底:=(YJD+趋势线+顶部)/3;

   固定 0–100 刻度（因為係擺動指標），另畫四條參考線：
     90 頂線(紅) · 40 定投(黃) · 20 底線(白)
*/
var TBW = 466, TBX0 = 33.0, TBDX = 5.0, TBN = 80;
var TBMN = {
  '01': 'Jan', '02': 'Feb', '03': 'Mar', '04': 'Apr', '05': 'May', '06': 'Jun',
  '07': 'Jul', '08': 'Aug', '09': 'Sep', '10': 'Oct', '11': 'Nov', '12': 'Dec'
};
var TBCACHE = new Map();

function tdxPanel(o, H) {
  H = H || 96;
  if (!o || !o.tb || o.tb.length < 5) return '';

  var tb = o.tb, yjd = o.tb_yjd || [], tr = o.tb_tr || [], top = o.tb_top || [];
  var tt = o.tb_t || o.t || null;

  var i0 = Math.max(0, tb.length - TBN);
  var TB = tb.slice(i0), YJ = yjd.slice(i0), TR = tr.slice(i0), TP = top.slice(i0);
  var TT = tt ? tt.slice(i0) : null;
  var n = TB.length;

  var key = 'TB|' + H + '|' + n + '|' + TB[0] + '|' + TB[n - 1];
  if (TBCACHE.has(key)) return TBCACHE.get(key);

  var padT = 4, padB = 13, bwd = 3.4;
  var lo = 0, hi = 100;                 /* 固定 0–100 刻度 */
  var span = hi - lo;

  function X(i) { return TBX0 + TBDX * i; }
  function Y(v) { return padT + ((hi - v) / span) * (H - padT - padB); }

  var g = '';
  var i, gx;

  /* --- 月份格線 + 標籤（同 MACD / Finviz 對齊）--- */
  if (TT) {
    var seg = [], seen = '';
    for (i = 0; i < n; i++) {
      var mm = String(TT[i]).slice(0, 2);
      if (mm !== seen) { seg.push([i, mm]); seen = mm; }
    }
    for (i = 1; i < seg.length; i++) {
      gx = X(seg[i][0]);
      g += '<line x1="' + gx.toFixed(2) + '" y1="0" x2="' + gx.toFixed(2) +
           '" y2="' + (H - padB).toFixed(2) +
           '" stroke="rgba(148,163,184,.38)" stroke-width="0.8" stroke-dasharray="2 3"/>';
      g += '<text x="' + gx.toFixed(2) + '" y="' + (H - 3).toFixed(2) +
           '" font-size="8.5" text-anchor="middle" fill="#94a3b8" ' +
           'font-family="-apple-system,PingFang HK,sans-serif">' +
           (TBMN[seg[i][1]] || '') + '</text>';
    }
  }

  /* --- 四條水平參考線 --- */
  var x0 = (X(0) - bwd / 2 - 1).toFixed(2);
  var x1 = (X(n - 1) + bwd / 2 + 1).toFixed(2);

  /* 90 頂線 紅 */
  g += '<line x1="' + x0 + '" y1="' + Y(90).toFixed(2) + '" x2="' + x1 +
       '" y2="' + Y(90).toFixed(2) +
       '" stroke="rgba(239,68,68,.75)" stroke-width="1" stroke-dasharray="4 3"/>';
  g += '<text x="' + (parseFloat(x1) + 1.5) + '" y="' + (Y(90) + 2.4).toFixed(2) +
       '" font-size="7" fill="#f87171" font-weight="700">90</text>';

  /* 40 定投 黃 */
  g += '<line x1="' + x0 + '" y1="' + Y(40).toFixed(2) + '" x2="' + x1 +
       '" y2="' + Y(40).toFixed(2) +
       '" stroke="rgba(251,191,36,.7)" stroke-width="1" stroke-dasharray="4 3"/>';
  g += '<text x="' + (parseFloat(x1) + 1.5) + '" y="' + (Y(40) + 2.4).toFixed(2) +
       '" font-size="7" fill="#fbbf24" font-weight="700">40</text>';

  /* 20 底線 白 */
  g += '<line x1="' + x0 + '" y1="' + Y(20).toFixed(2) + '" x2="' + x1 +
       '" y2="' + Y(20).toFixed(2) +
       '" stroke="rgba(226,232,240,.6)" stroke-width="1" stroke-dasharray="4 3"/>';
  g += '<text x="' + (parseFloat(x1) + 1.5) + '" y="' + (Y(20) + 2.4).toFixed(2) +
       '" font-size="7" fill="#e2e8f0" font-weight="700">20</text>';

  /* --- 畫線 helper --- */
  function ln(arr, color, w, op) {
    var d = '', pen = false;
    for (var k = 0; k < n; k++) {
      var val = arr[k];
      if (val == null || !isFinite(val)) { pen = false; continue; }
      d += (pen ? 'L' : 'M') + X(k).toFixed(2) + ' ' + Y(val).toFixed(2);
      pen = true;
    }
    return d ? '<path d="' + d + '" stroke="' + color + '" stroke-width="' + w +
               '" fill="none" stroke-linejoin="round" stroke-linecap="round"' +
               (op != null ? ' opacity="' + op + '"' : '') + '/>' : '';
  }

  /* 三條輔助線（幼、半透明）先畫 */
  g += ln(YJ, '#e2e8f0', 0.75, 0.5);      /* YJD  白 */
  g += ln(TR, '#fbbf24', 0.75, 0.5);      /* 趋势线 黃 */
  g += ln(TP, '#a855f7', 0.75, 0.5);      /* 顶部  紫 */

  /* 主線「頂底」綠色粗線最後畫（喺最上層）*/
  g += ln(TB, '#22c55e', 1.7);

  var svg = '<svg class="tbsvg" viewBox="0 0 ' + TBW + ' ' + H + '" ' +
            'preserveAspectRatio="xMidYMid meet" ' +
            'style="display:block;width:100%;height:auto">' + g + '</svg>';
  TBCACHE.set(key, svg);
  return svg;
}
