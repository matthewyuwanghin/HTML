/* ================================================================
   StockScope 圖表引擎 v2 —— 完全 SVG 向量，任意縮放都清晰
   設計對齊 matplotlib 參考圖：
     主圖  K線 + MA20(橙虛線) + MA50(藍虛線) + 右側價格軸 + 45° 日期
     副圖  成交量柱（teal 升 / 紅 跌）
     副圖  MACD(12,26,9)：藍粗線 + 橙粗線 + teal/紅柱狀
   ================================================================ */
(function () {
  'use strict';

  /* 本地 esc（主 script 冇），IIFE 內宣告唔會撞名 */
  function esc(v) {
    return String(v == null ? '' : v).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  var C_UP = '#14b8a6';      // teal 升
  var C_DN = '#ef4444';      // 紅 跌
  var C_MA20 = '#f59e0b';    // 橙 虛線
  var C_MA50 = '#3b82f6';    // 藍 虛線
  var C_MACD = '#3b82f6';
  var C_SIG = '#f59e0b';
  var C_GRID = 'rgba(148,163,184,.14)';
  var C_AXIS = '#8b98a9';
  var C_TXT = '#a8b4c4';

  function nf(v, d) {
    if (v == null || !isFinite(v)) return '';
    var s = Math.abs(v) >= 1000
      ? v.toLocaleString('en-US', { maximumFractionDigits: 0 })
      : v.toFixed(d == null ? 2 : d);
    return s;
  }

  /* 等分刻度（唔用 d3，簡潔可靠） */
  function ticks(lo, hi, want) {
    if (!(hi > lo)) return [lo];
    var raw = (hi - lo) / (want || 5);
    var mag = Math.pow(10, Math.floor(Math.log(raw) / Math.LN10));
    var norm = raw / mag;
    var step = (norm >= 5 ? 10 : norm >= 2 ? 5 : norm >= 1 ? 2 : 1) * mag;
    var out = [];
    var t = Math.ceil(lo / step) * step;
    for (; t <= hi + step * 1e-6; t += step) out.push(+t.toFixed(10));
    return out;
  }

  /* --------------------------------------------------------------
     fullChart(ohlc, opts)
       opts.w : 總闊度（預設 1000）
       opts.h : 主圖高度（預設 300）
     -------------------------------------------------------------- */
  /* ==============================================================
     指標條（Finviz 主圖下面嘅補充格）：MACD(12,26,9) + 大資金
     --------------------------------------------------------------
     大圖用：上面係 Finviz 版面日線圖，下面補兩條指標，資訊唔會少。
     ============================================================== */
  function indicatorStrip(ohlc, opts) {
    opts = opts || {};
    if (!ohlc || !ohlc.c || ohlc.c.length < 5) return '';
    var W = Math.max(320, opts.w || 932);
    var n = ohlc.c.length, C = ohlc.c, Hi = ohlc.h || C, Lo = ohlc.l || C;
    var MACD = ohlc.m || [], SIG = ohlc.sg || [], HIST = ohlc.mh || [];
    var ML = 8, MR = 58, MW = W - ML - MR;
    var H1 = 82, GAP = 22, H2 = 74, H = H1 + GAP + H2 + 4;
    var bw = MW / n;
    var X = function (i) { return ML + bw * (i + 0.5); };
    var cw = Math.max(1, bw * 0.62);
    var d0 = 4, d1 = d0 + H1, g0 = d1 + GAP, g1 = g0 + H2;
    var i, g = '';

    /* MACD 範圍 */
    var dLo = Infinity, dHi = -Infinity;
    for (i = 0; i < n; i++) {
      [MACD[i], SIG[i], HIST[i]].forEach(function (v) {
        if (v == null) return;
        if (v < dLo) dLo = v;
        if (v > dHi) dHi = v;
      });
    }
    if (!isFinite(dLo)) { dLo = -1; dHi = 1; }
    var pd = (dHi - dLo) * 0.12 || 1; dLo -= pd; dHi += pd;
    var DY = function (v) { return d0 + (dHi - v) / (dHi - dLo) * H1; };
    var zy = DY(0);

    /* MACD 格線 + 右軸 */
    ticks(dLo, dHi, 3).forEach(function (v) {
      var yy = DY(v);
      var isZ = Math.abs(v) < 1e-9;
      g += '<line x1="' + ML + '" y1="' + yy.toFixed(1) + '" x2="' + (W - MR) + '" y2="' + yy.toFixed(1) +
           '" stroke="' + (isZ ? 'rgba(148,163,184,.45)' : C_GRID) + '" stroke-width="1"' +
           (isZ ? ' stroke-dasharray="3 3"' : '') + '/>';
      g += '<text x="' + (W - MR + 6) + '" y="' + (yy + 3.5).toFixed(1) + '" fill="' + C_AXIS +
           '" font-size="11" font-family="ui-monospace,Menlo,monospace">' + nf(v, 1) + '</text>';
    });
    /* MACD 柱 */
    for (i = 0; i < n; i++) {
      var hv = HIST[i];
      if (hv == null) continue;
      var hy = DY(hv), tp = Math.min(hy, zy), hh = Math.max(0.7, Math.abs(hy - zy));
      g += '<rect x="' + (X(i) - cw / 2).toFixed(1) + '" y="' + tp.toFixed(1) + '" width="' + cw.toFixed(1) +
           '" height="' + hh.toFixed(1) + '" fill="' + (hv >= 0 ? C_UP : C_DN) + '" opacity=".55"/>';
    }
    function sline(arr, col, w) {
      var seg = [], out = '';
      for (var k = 0; k < n; k++) {
        var v = arr[k];
        if (v == null || !isFinite(v)) {
          if (seg.length > 1) out += '<polyline points="' + seg.join(' ') + '" fill="none" stroke="' + col +
            '" stroke-width="' + w + '" stroke-linejoin="round"/>';
          seg = []; continue;
        }
        seg.push(X(k).toFixed(1) + ',' + DY(v).toFixed(1));
      }
      if (seg.length > 1) out += '<polyline points="' + seg.join(' ') + '" fill="none" stroke="' + col +
        '" stroke-width="' + w + '" stroke-linejoin="round"/>';
      return out;
    }
    g += sline(MACD, C_MACD, 2) + sline(SIG, C_SIG, 2);
    g += '<text x="' + (ML + 2) + '" y="' + (d0 + 11) + '" fill="' + C_AXIS +
         '" font-size="11" font-weight="600" font-family="ui-monospace,Menlo,monospace">MACD (12,26,9)</text>';

    /* 大資金（龍頭之神） */
    var rsv = [], dv1 = [], dv2 = [], dma = [], kk;
    for (i = 0; i < n; i++) {
      var gll = Infinity, ghh = -Infinity;
      for (kk = Math.max(0, i - 29); kk <= i; kk++) {
        if (Lo[kk] < gll) gll = Lo[kk];
        if (Hi[kk] > ghh) ghh = Hi[kk];
      }
      var gsp = (ghh - gll) || 1e-9;
      rsv.push((C[i] - gll) / gsp * 100);
    }
    for (i = 0; i < n; i++) {
      if (i < 2) { dv1.push(null); continue; }
      dv1.push((rsv[i] * C[i] + rsv[i - 1] * C[i - 1] + rsv[i - 2] * C[i - 2]) / 3);
    }
    for (i = 0; i < n; i++) dv2.push(dv1[i] != null && dv1[i] > 10 ? dv1[i] / 2 : 0);
    for (i = 0; i < n; i++) {
      if (i < 4) { dma.push(null); continue; }
      dma.push((dv2[i] + dv2[i - 1] + dv2[i - 2] + dv2[i - 3] + dv2[i - 4]) / 5);
    }
    var gMax = 0;
    for (i = 0; i < n; i++) {
      if (dv2[i] > gMax) gMax = dv2[i];
      if (dma[i] != null && dma[i] > gMax) gMax = dma[i];
    }
    if (!(gMax > 0)) gMax = 1;
    var GY = function (v) { return g1 - (v / gMax) * H2; };
    g += '<line x1="' + ML + '" y1="' + g1 + '" x2="' + (W - MR) + '" y2="' + g1 +
         '" stroke="' + C_GRID + '" stroke-width="1"/>';
    for (i = 0; i < n; i++) {
      if (!(dv2[i] > 0)) continue;
      var gy = GY(dv2[i]);
      g += '<rect x="' + (X(i) - cw / 2).toFixed(1) + '" y="' + gy.toFixed(1) + '" width="' + cw.toFixed(1) +
           '" height="' + (g1 - gy).toFixed(1) + '" fill="' + C_DN + '" opacity=".62"/>';
    }
    var segd = [], o2 = '';
    for (i = 0; i < n; i++) {
      if (dma[i] == null) {
        if (segd.length > 1) o2 += '<polyline points="' + segd.join(' ') + '" fill="none" stroke="' + C_MA50 +
          '" stroke-width="2" stroke-linejoin="round"/>';
        segd = []; continue;
      }
      segd.push(X(i).toFixed(1) + ',' + GY(dma[i]).toFixed(1));
    }
    if (segd.length > 1) o2 += '<polyline points="' + segd.join(' ') + '" fill="none" stroke="' + C_MA50 +
      '" stroke-width="2" stroke-linejoin="round"/>';
    g += o2;
    g += '<text x="' + (ML + 2) + '" y="' + (g0 + 12) + '" fill="' + C_AXIS +
         '" font-size="11" font-weight="600" font-family="ui-monospace,Menlo,monospace">\u5927\u8cc7\u91d1\uff08\u9f8d\u982d\u4e4b\u795e\uff09</text>';

    return '<svg class="ind-strip" viewBox="0 0 ' + W + ' ' + H + '" width="100%" ' +
      'preserveAspectRatio="xMidYMid meet" style="display:block;height:auto">' + g + '</svg>';
  }

  function fullChart(ohlc, opts) {
    if (!ohlc || !ohlc.c || ohlc.c.length < 5)
      return '<div class="chart-empty">冇足夠歷史數據</div>';

    opts = opts || {};
    var W = Math.max(320, opts.w || 1000);
    var ML = 10;                       // 左邊距（唔用，留白）
    var MR = W < 500 ? 54 : 62;        // 右邊價格軸（手機窄版收窄）
    var MT = 8;                        // 頂
    var MH = opts.h || (W < 500 ? 240 : 300); // 主圖高（手機窄版矮少少）
    var GAP = 16;
    var VH = Math.round(W < 500 ? 54 : W < 700 ? 60 : 74);   // 成交量高
    var GAP2 = 16;
    var DM = Math.round(VH * 1.5);     // MACD 高
    var GAP3 = 14;
    var DG = Math.round(VH * 1.25);    // 大資金高
    var XH = 62;                       // X 軸日期區（45° 文字）
    var H = MT + MH + GAP + VH + GAP2 + DM + GAP3 + DG + XH;

    var n = ohlc.c.length;
    var C = ohlc.c, O = ohlc.o || C, Hi = ohlc.h || C, Lo = ohlc.l || C;
    var V = ohlc.v || [];
    var MA20 = ohlc.s20 || [], MA50 = ohlc.s50 || [];
    var MACD = ohlc.m || [], SIG = ohlc.sg || [], HIST = ohlc.mh || [];
    var T = ohlc.t || [];

    var PW = W - ML - MR;              // 繪圖區闊度
    var y0 = MT, y1 = MT + MH;         // 主圖上下
    var vy0 = y1 + GAP, vy1 = vy0 + VH;
    var dy0 = vy1 + GAP2, dy1 = dy0 + DM;
    var gy0 = dy1 + GAP3, gy1 = gy0 + DG;

    /* ---- 縮放範圍（K線 + MA，唔包 MA200 避免壓扁）---- */
    var pHi = -Infinity, pLo = Infinity, i;
    for (i = 0; i < n; i++) {
      if (Hi[i] > pHi) pHi = Hi[i];
      if (Lo[i] < pLo) pLo = Lo[i];
    }
    for (i = 0; i < n; i++) {
      [MA20[i], MA50[i]].forEach(function (v) {
        if (v != null && v > pHi) pHi = v;
        if (v != null && v < pLo) pLo = v;
      });
    }
    /* ---- 極端價位差距（合股／暴跌）→ 改用對數刻度 ----
       例：SXTC 一年內由 536,000 跌到 0.71；線性刻度只會變一條垂直線，乜都睇唔到。
       對數刻度下每一段升跌都睇得返，軸上標 10 嘅次方。 */
    var LOGY = (pHi > 0 && pLo > 0 && pHi / pLo > 50);
    var lg = function (v) { return Math.log(Math.max(v, 1e-12)) / Math.LN10; };
    function logTicks(lo, hi, want) {
      var a = Math.ceil(lg(lo)), b = Math.floor(lg(hi)), out = [], k;
      for (k = a; k <= b; k++) out.push(Math.pow(10, k));
      if (out.length > (want || 5) + 2) {
        var step = Math.ceil(out.length / (want || 5));
        out = out.filter(function (_, i2) { return i2 % step === 0; });
      }
      if (out.length < 2) out = [lo, hi];
      return out;
    }
    var pPad = (pHi - pLo) * 0.06 || 1, pY0, pY1;
    if (LOGY) {
      var _lp = (lg(pHi) - lg(pLo)) * 0.06 || 0.02;
      pY0 = lg(pLo) - _lp; pY1 = lg(pHi) + _lp;
      pLo = Math.pow(10, pY0); pHi = Math.pow(10, pY1);
    } else {
      pHi += pPad; pLo -= pPad; pY0 = pLo; pY1 = pHi;
    }

    var vHi = 0;
    for (i = 0; i < n; i++) if ((V[i] || 0) > vHi) vHi = V[i] || 0;
    vHi = vHi * 1.12 || 1;

    var dLo = Infinity, dHi = -Infinity;
    for (i = 0; i < n; i++) {
      [MACD[i], SIG[i], HIST[i]].forEach(function (v) {
        if (v == null) return;
        if (v < dLo) dLo = v;
        if (v > dHi) dHi = v;
      });
    }
    if (!isFinite(dLo)) { dLo = -1; dHi = 1; }
    var dPad = (dHi - dLo) * 0.12 || 1;
    dLo -= dPad; dHi += dPad;

    /* ---- 座標函數 ---- */
    var bw = PW / n;                                  // 每根闊度
    var X = function (i) { return ML + bw * (i + 0.5); };
    var PY = function (v) { return y0 + (pY1 - (LOGY ? lg(v) : v)) / (pY1 - pY0) * MH; };
    var VY = function (v) { return vy1 - (v / vHi) * VH; };
    var DY = function (v) { return dy0 + (dHi - v) / (dHi - dLo) * DM; };
    var cw = Math.max(1.2, bw * 0.62);                // 蠟燭身闊

    var g = '';
    var defs = '';

    /* ---- 主圖格線 + 右軸價格 ---- */
    var pT = LOGY ? logTicks(pLo, pHi, W < 700 ? 4 : 6) : ticks(pLo, pHi, W < 700 ? 4 : 6);
    pT.forEach(function (v) {
      var yy = PY(v).toFixed(1);
      g += '<line x1="' + ML + '" y1="' + yy + '" x2="' + (W - MR) + '" y2="' + yy +
           '" stroke="' + C_GRID + '" stroke-width="1"/>';
      g += '<text x="' + (W - MR + 8) + '" y="' + (+yy + 3.5).toFixed(1) +
           '" fill="' + C_AXIS + '" font-size="' + (W < 700 ? 9 : 10.5) +
           '" font-family="ui-monospace,Menlo,monospace">' + nf(v, Math.abs(v) >= 100 ? 0 : 2) + '</text>';
    });

    /* ---- 成交量格線 ---- */
    [0.5, 1].forEach(function (f) {
      var val = vHi * f;
      var yy = VY(val).toFixed(1);
      g += '<line x1="' + ML + '" y1="' + yy + '" x2="' + (W - MR) + '" y2="' + yy +
           '" stroke="' + C_GRID + '" stroke-width="1"/>';
      g += '<text x="' + (W - MR + 8) + '" y="' + (+yy + 3.5).toFixed(1) +
           '" fill="' + C_AXIS + '" font-size="' + (W < 700 ? 8.5 : 9.5) +
           '" font-family="ui-monospace,Menlo,monospace">' + vf(val, vHi) + '</text>';
    });

    /* ---- MACD 零線 + 格線 ---- */
    var dT = ticks(dLo, dHi, W < 700 ? 3 : 5);
    dT.forEach(function (v) {
      var yy = DY(v).toFixed(1);
      var isZero = Math.abs(v) < 1e-9;
      g += '<line x1="' + ML + '" y1="' + yy + '" x2="' + (W - MR) + '" y2="' + yy +
           '" stroke="' + (isZero ? 'rgba(148,163,184,.42)' : C_GRID) +
           '" stroke-width="1"' + (isZero ? ' stroke-dasharray="3 3"' : '') + '/>';
      g += '<text x="' + (W - MR + 8) + '" y="' + (+yy + 3.5).toFixed(1) +
           '" fill="' + C_AXIS + '" font-size="' + (W < 700 ? 8.5 : 9.5) +
           '" font-family="ui-monospace,Menlo,monospace">' + nf(v, 1) + '</text>';
    });

    /* ---- 成交量柱 ---- */
    for (i = 0; i < n; i++) {
      var vv = V[i] || 0;
      if (!vv) continue;
      var upv = C[i] >= (O[i] != null ? O[i] : C[i]);
      var by = VY(vv), bh = Math.max(0.8, vy1 - by);
      g += '<rect x="' + (X(i) - cw / 2).toFixed(1) + '" y="' + by.toFixed(1) +
           '" width="' + cw.toFixed(1) + '" height="' + bh.toFixed(1) +
           '" fill="' + (upv ? C_UP : C_DN) + '" opacity=".78"/>';
    }

    /* ---- MACD 柱狀 ---- */
    var zeroY = DY(0);
    for (i = 0; i < n; i++) {
      var hv = HIST[i];
      if (hv == null) continue;
      var hy = DY(hv);
      var top = Math.min(hy, zeroY), hh = Math.max(0.7, Math.abs(hy - zeroY));
      g += '<rect x="' + (X(i) - cw / 2).toFixed(1) + '" y="' + top.toFixed(1) +
           '" width="' + cw.toFixed(1) + '" height="' + hh.toFixed(1) +
           '" fill="' + (hv >= 0 ? C_UP : C_DN) + '" opacity=".62"/>';
    }

    /* ---- 形態線（三角／楔形／通道／雙底頂／頭肩／支持阻力）---- */
    if (opts.row) {
      var _ov = patOverlay(ohlc, opts.row, X, PY, n,
                           { top: y0, bot: y1, labels: true, fs: W < 700 ? 8.5 : 10 });
      if (_ov && _ov.svg) g += _ov.svg;
    }

    /* ---- K 線 ---- */
    for (i = 0; i < n; i++) {
      var o = O[i] != null ? O[i] : C[i];
      var up = C[i] >= o;
      var col = up ? C_UP : C_DN;
      var yo = PY(o), yc = PY(C[i]);
      var btop = Math.min(yo, yc), bhh = Math.max(1, Math.abs(yc - yo));
      // 影線
      g += '<line x1="' + X(i).toFixed(1) + '" y1="' + PY(Hi[i]).toFixed(1) +
           '" x2="' + X(i).toFixed(1) + '" y2="' + PY(Lo[i]).toFixed(1) +
           '" stroke="' + col + '" stroke-width="' + (bw > 3 ? 1.15 : 0.9) +
           '" opacity=".85"/>';
      // 實體
      g += '<rect x="' + (X(i) - cw / 2).toFixed(1) + '" y="' + btop.toFixed(1) +
           '" width="' + cw.toFixed(1) + '" height="' + bhh.toFixed(1) +
           '" fill="' + col + '"' +
           (up ? '' : ' opacity=".92"') + '/>';
    }

    /* ---- MA 虛線 ---- */
    function dashLine(arr, color, label, dash) {
      var pts = [];
      for (var k = 0; k < n; k++) {
        var v = arr[k];
        if (v == null || !isFinite(v)) { pts.push(null); continue; }
        pts.push(X(k).toFixed(1) + ',' + PY(v).toFixed(1));
      }
      var out = '';
      var seg = [];
      for (var k2 = 0; k2 < pts.length; k2++) {
        if (pts[k2] == null) {
          if (seg.length > 1) out += '<polyline points="' + seg.join(' ') +
            '" fill="none" stroke="' + color + '" stroke-width="2" stroke-dasharray="' + dash +
            '" stroke-linecap="round" stroke-linejoin="round"/>';
          seg = [];
        } else seg.push(pts[k2]);
      }
      if (seg.length > 1) out += '<polyline points="' + seg.join(' ') +
        '" fill="none" stroke="' + color + '" stroke-width="2" stroke-dasharray="' + dash +
        '" stroke-linecap="round" stroke-linejoin="round"/>';
      return out;
    }
    g += dashLine(MA20, C_MA20, 'MA20', '7 4');
    g += dashLine(MA50, C_MA50, 'MA50', '7 4');

    /* ---- MACD 線 ---- */
    function solidLine(arr, color, w) {
      var pts = [];
      for (var k = 0; k < n; k++) {
        var v = arr[k];
        if (v == null || !isFinite(v)) continue;
        pts.push(X(k).toFixed(1) + ',' + DY(v).toFixed(1));
      }
      if (pts.length < 2) return '';
      return '<polyline points="' + pts.join(' ') + '" fill="none" stroke="' + color +
        '" stroke-width="' + w + '" stroke-linecap="round" stroke-linejoin="round"/>';
    }
    g += solidLine(MACD, C_MACD, W < 700 ? 1.8 : 2.3);
    g += solidLine(SIG, C_SIG, W < 700 ? 1.8 : 2.3);

    /* ---- 最新價水平虛線 + 右側標籤 ---- */
    var lastC = C[n - 1];
    var lastY = PY(lastC);
    g += '<line x1="' + ML + '" y1="' + lastY.toFixed(1) + '" x2="' + (W - MR) + '" y2="' +
         lastY.toFixed(1) + '" stroke="rgba(148,163,184,.5)" stroke-width="1" stroke-dasharray="4 4"/>';
    g += '<rect x="' + (W - MR + 2) + '" y="' + (lastY - 8.5).toFixed(1) +
         '" width="' + (MR - 6) + '" height="17" rx="3" fill="' +
         (lastC >= (O[n - 1] != null ? O[n - 1] : lastC) ? C_UP : C_DN) + '"/>';
    g += '<text x="' + (W - MR + 6) + '" y="' + (lastY + 4).toFixed(1) +
         '" fill="#04101b" font-size="10" font-weight="700" font-family="ui-monospace,Menlo,monospace">' +
         nf(lastC, lastC < 1 ? 4 : 2) + '</text>';

    /* ---- 大資金（龍頭之神）---- */
    var rsv = [], dv1 = [], dv2 = [], dma = [];
    for (i = 0; i < n; i++) {
      var gll = Infinity, ghh = -Infinity, kk;
      for (kk = Math.max(0, i - 29); kk <= i; kk++) {
        if (Lo[kk] < gll) gll = Lo[kk];
        if (Hi[kk] > ghh) ghh = Hi[kk];
      }
      var gsp = (ghh - gll) || 1e-9;
      rsv.push((C[i] - gll) / gsp * 100);
    }
    for (i = 0; i < n; i++) {
      if (i < 2) { dv1.push(null); continue; }
      dv1.push((rsv[i] * C[i] + rsv[i - 1] * C[i - 1] + rsv[i - 2] * C[i - 2]) / 3);
    }
    for (i = 0; i < n; i++) dv2.push(dv1[i] != null && dv1[i] > 10 ? dv1[i] / 2 : 0);
    for (i = 0; i < n; i++) {
      if (i < 4) { dma.push(null); continue; }
      dma.push((dv2[i] + dv2[i - 1] + dv2[i - 2] + dv2[i - 3] + dv2[i - 4]) / 5);
    }
    var gMax = 0;
    for (i = 0; i < n; i++) {
      if (dv2[i] > gMax) gMax = dv2[i];
      if (dma[i] != null && dma[i] > gMax) gMax = dma[i];
    }
    if (!(gMax > 0)) gMax = 1;
    var GY = function (v) { return gy1 - (v / gMax) * DG; };
    g += '<line x1="' + ML + '" y1="' + gy1 + '" x2="' + (W - MR) + '" y2="' + gy1 +
         '" stroke="' + C_GRID + '" stroke-width="1"/>';
    for (i = 0; i < n; i++) {
      if (!(dv2[i] > 0)) continue;
      var gyy = GY(dv2[i]);
      g += '<rect x="' + (X(i) - cw / 2).toFixed(1) + '" y="' + gyy.toFixed(1) +
           '" width="' + cw.toFixed(1) + '" height="' + (gy1 - gyy).toFixed(1) +
           '" fill="' + C_DN + '" opacity=".72"/>';
    }
    var gp = [];
    for (i = 0; i < n; i++) {
      if (dma[i] == null) continue;
      gp.push(X(i).toFixed(1) + ',' + GY(dma[i]).toFixed(1));
    }
    if (gp.length > 1)
      g += '<polyline points="' + gp.join(' ') + '" fill="none" stroke="#fbbf24" stroke-width="1.8"' +
           ' stroke-linecap="round" stroke-linejoin="round"/>';
    g += '<text x="' + (ML + 2) + '" y="' + (gy0 + 11) + '" fill="' + C_AXIS +
         '" font-size="9.5" font-weight="700" letter-spacing=".04em">動能</text>';
    g += '<line x1="' + (ML + 2) + '" y1="' + (gy0 + 15) + '" x2="' + (ML + 58) + '" y2="' +
         (gy0 + 15) + '" stroke="' + C_GRID + '" stroke-width="1"/>';
    g += '<text x="' + (W - 6) + '" y="' + ((gy0 + gy1) / 2).toFixed(1) + '" fill="' + C_AXIS +
         '" font-size="9" opacity=".85" transform="rotate(90 ' + (W - 6) + ' ' +
         ((gy0 + gy1) / 2).toFixed(1) + ')" text-anchor="middle">動能</text>';

    /* ---- X 軸日期（45° 旋轉）---- */
    var wantT = W < 700 ? 5 : 8;
    var stepT = Math.max(1, Math.floor(n / wantT));
    var xBase = gy1 + 16;
    for (i = 0; i < n; i += stepT) {
      var t = T[i];
      if (!t) continue;
      var tx = X(i);
      g += '<line x1="' + tx.toFixed(1) + '" y1="' + dy1 + '" x2="' + tx.toFixed(1) +
           '" y2="' + (dy1 + 4) + '" stroke="' + C_GRID + '" stroke-width="1"/>';
      g += '<text x="' + tx.toFixed(1) + '" y="' + xBase +
           '" fill="#9aa8bb" font-size="' + (W < 700 ? 9 : 10.5) +
           '" font-family="ui-monospace,Menlo,monospace" text-anchor="end"' +
           ' transform="rotate(-45 ' + tx.toFixed(1) + ' ' + xBase + ')">' + esc(t) + '</text>';
    }

    /* ---- 圖例（主圖左上）---- */
    // 圖例底色（半透明，避免同 K 線打架）
    g += '<rect x="' + (ML + 2) + '" y="' + (y0 + 2) + '" width="150" height="18" rx="4" fill="#0a0e17" opacity=".78"/>';
    var lx = ML + 6, ly = y0 + 13;
    var fs = W < 700 ? 10 : 11.5;
    g += '<line x1="' + lx + '" y1="' + ly + '" x2="' + (lx + 16) + '" y2="' + ly +
         '" stroke="' + C_MA20 + '" stroke-width="2.2" stroke-dasharray="7 4" stroke-linecap="round"/>';
    g += '<text x="' + (lx + 21) + '" y="' + (ly + 3.8) + '" fill="' + C_TXT +
         '" font-size="' + fs + '" font-weight="600">MA20</text>';
    var lx2 = lx + 21 + (fs * 4.2);
    g += '<line x1="' + lx2 + '" y1="' + ly + '" x2="' + (lx2 + 16) + '" y2="' + ly +
         '" stroke="' + C_MA50 + '" stroke-width="2.2" stroke-dasharray="7 4" stroke-linecap="round"/>';
    g += '<text x="' + (lx2 + 21) + '" y="' + (ly + 3.8) + '" fill="' + C_TXT +
         '" font-size="' + fs + '" font-weight="600">MA50</text>';

    /* ---- Y 軸標題（旋轉）---- */
    var midY = (y0 + y1) / 2;
    g += '<text x="' + (W - 6) + '" y="' + midY.toFixed(1) + '" fill="' + C_AXIS +
         '" font-size="9.5" opacity=".85" transform="rotate(90 ' + (W - 6) + ' ' + midY.toFixed(1) +
         ')" text-anchor="middle">Price</text>';

    var vMidY = (vy0 + vy1) / 2;
    g += '<text x="' + (W - 6) + '" y="' + vMidY.toFixed(1) + '" fill="' + C_AXIS +
         '" font-size="9" opacity=".85" transform="rotate(90 ' + (W - 6) + ' ' + vMidY.toFixed(1) +
         ')" text-anchor="middle">Volume</text>';

    var dMidY = (dy0 + dy1) / 2;
    g += '<text x="' + (W - 6) + '" y="' + dMidY.toFixed(1) + '" fill="' + C_AXIS +
         '" font-size="9" opacity=".85" transform="rotate(90 ' + (W - 6) + ' ' + dMidY.toFixed(1) +
         ')" text-anchor="middle">MACD</text>';

    /* ---- 分區標記（成交量 / MACD 標籤）---- */
    g += '<text x="' + (ML + 2) + '" y="' + (vy0 + 11) + '" fill="' + C_AXIS +
         '" font-size="9.5" font-weight="700" letter-spacing=".04em">VOLUME</text>';
    g += '<line x1="' + (ML + 2) + '" y1="' + (vy0 + 15) + '" x2="' + (ML + 58) + '" y2="' +
         (vy0 + 15) + '" stroke="' + C_GRID + '" stroke-width="1"/>';

    /* ---- MACD 圖例 ---- */
    var mlx = ML + 2, mly = dy0 + 11;
    g += '<line x1="' + mlx + '" y1="' + mly + '" x2="' + (mlx + 14) + '" y2="' + mly +
         '" stroke="' + C_MACD + '" stroke-width="2.3"/>';
    g += '<text x="' + (mlx + 19) + '" y="' + (mly + 3.6) + '" fill="' + C_TXT +
         '" font-size="9.5" font-weight="600">MACD (12,26,9)</text>';
    var mlx2 = mlx + 19 + 112;
    g += '<line x1="' + mlx2 + '" y1="' + mly + '" x2="' + (mlx2 + 14) + '" y2="' + mly +
         '" stroke="' + C_SIG + '" stroke-width="2.3"/>';
    g += '<text x="' + (mlx2 + 19) + '" y="' + (mly + 3.6) + '" fill="' + C_TXT +
         '" font-size="9.5" font-weight="600">Signal</text>';

    return '<svg class="full-chart" viewBox="0 0 ' + W + ' ' + H + '" width="100%" ' +
      'preserveAspectRatio="xMidYMid meet" ' +
      'style="display:block;height:auto;overflow:visible">' + defs + g + '</svg>';
  }

  /* 成交量刻度文字（K/M/B） */
  /* ==============================================================
     形態線（pattern lines）—— 卡片細圖同大圖共用
     --------------------------------------------------------------
     由 ohlc + row.patterns 即場計算，唔使用 Finviz 圖：
       · 三角形／楔形／通道 → 上下樞紐回歸線（延伸去最右）
       · 支持／阻力／整固 → 水平虛線（冇就用成交量 POC）
       · 雙底／雙頂 → 兩個樞紐連線 + 頸線
       · 頭肩頂／頭肩底 → 三個樞紐 + 頸線
     X(i) / Y(v) 由呼叫者提供（window 內嘅 index）；opts.top/bot 用嚟夾住，
     唔會畫出圖外面。
     ============================================================== */
  var PAT_LIN = /triangle|wedge|channel|flag|pennant|rectangle|ascending|descending|symmetrical/;
  var PAT_LEV = /support|resistance|s\/r|consolidation|breakout|range/;
  var PAT_DBL = /double bottom|double top/;
  var PAT_HS = /head and shoulders|inverse head/;

  function patInfo(row) {
    var ps = (row && row.patterns) || [];
    var o = { lin: [], lev: [], dbl: [], hs: [] };
    for (var i = 0; i < ps.length; i++) {
      var p = String(ps[i]), q = p.toLowerCase();
      if (PAT_LIN.test(q)) o.lin.push(p);
      if (PAT_LEV.test(q)) o.lev.push(p);
      if (PAT_DBL.test(q)) o.dbl.push(p);
      if (PAT_HS.test(q)) o.hs.push(p);
    }
    return o;
  }

  function patTags(row) {
    var o = patInfo(row), t = [];
    if (o.lin.length) t.push('\u25b2 ' + o.lin[0]);
    if (o.lev.length) t.push('\u2500 S/R');
    if (o.dbl.length) t.push('\u25b2 ' + o.dbl[0]);
    if (o.hs.length) t.push('\u25b2 ' + o.hs[0]);
    return t.slice(0, 3);
  }

  function patOverlay(ohlc, row, X, Y, n, opts) {
    opts = opts || {};
    var none = { svg: '', tags: [] };
    if (!ohlc || !ohlc.c || !n) return none;
    var C = ohlc.c, H = ohlc.h || C, Lo = ohlc.l || C;
    var L = C.length, off = Math.max(0, L - n), m = L - off;
    if (m < 20) return none;
    var info = patInfo(row);
    var top = opts.top == null ? -1e9 : opts.top;
    var bot = opts.bot == null ? 1e9 : opts.bot;
    var fs = opts.fs || 10, showLabel = !!opts.labels;
    var tags = patTags(row);
    if (!info.lin.length && !info.lev.length && !info.dbl.length && !info.hs.length) {
      var poc0 = (row && row.prof && row.prof.poc) || null;
      if (!poc0) return none;
    }

    function cAt(i) { return C[off + i]; }
    function hAt(i) { return H[off + i]; }
    function lAt(i) { return Lo[off + i]; }
    function cy(v) {
      var yv = Y(v);
      if (yv == null || !isFinite(yv)) return null;
      return Math.max(top + 2, Math.min(bot - 2, yv));
    }
    var s = '';
    var labelsOnly = !!opts.labelsOnly;   /* 只畫文字（畫喺最上層，唔會被現價標籤蓋住） */
    function line(x1, y1, x2, y2, col, w, dash, op) {
      if (labelsOnly) return;
      if (y1 == null || y2 == null) return;
      s += '<line x1="' + x1.toFixed(1) + '" y1="' + y1.toFixed(1) + '" x2="' + x2.toFixed(1) +
           '" y2="' + y2.toFixed(1) + '" stroke="' + col + '" stroke-width="' + w + '"' +
           (dash ? ' stroke-dasharray="' + dash + '"' : '') +
           ' opacity="' + (op == null ? 1 : op) + '" stroke-linecap="round"/>';
    }
    function text(x, y, str, col, anchor) {
      if (!showLabel || y == null) return;

      // 白色外框（halo）令文字唔會同軸上價位數字疊住睇唔清
      var _an = anchor || 'start';
      // 白底小標籤（好似 TradingView 價位籤），細圖都睇得清，唔會同均線糊埋一齊
      var _tw = String(str).length * fs * 0.62 + 8;
      var _bx = _an === 'end' ? (x - 4 - _tw) : (x - 4);
      s += '<rect x="' + _bx.toFixed(1) + '" y="' + (y - 3 - fs * 0.86).toFixed(1) +
           '" width="' + _tw.toFixed(1) + '" height="' + (fs * 1.22).toFixed(1) +
           '" rx="3" fill="#fff" opacity=".82"/>';
      s += '<text x="' + (x - 4).toFixed(1) + '" y="' + (y - 3).toFixed(1) + '" fill="' + col +
           '" stroke="#fff" stroke-width="2.2" paint-order="stroke" font-size="' + fs +
           '" font-weight="700" font-family="ui-monospace,Menlo,monospace" text-anchor="' +
           _an + '">' + str + '</text>';
    }

    /* ---- 樞紐（fractal） ---- */
    var k = 3, ph = [], pl = [], i, j;
    for (i = k; i < m - k; i++) {
      var isH = true, isL = true;
      for (j = i - k; j <= i + k; j++) {
        if (hAt(j) > hAt(i)) isH = false;
        if (lAt(j) < lAt(i)) isL = false;
      }
      if (isH) ph.push(i);
      if (isL) pl.push(i);
    }
    function fit(idx, val) {
      if (idx.length < 2) return null;
      // val 可以係 function（hAt/lAt）或者 array
      var get = (typeof val === 'function') ? val : function (i) { return val[i]; };
      var sx = 0, sy = 0, sxx = 0, sxy = 0, q;
      for (q = 0; q < idx.length; q++) {
        var yv = get(idx[q]);
        if (yv == null || !isFinite(yv)) continue;
        sx += idx[q]; sy += yv;
        sxx += idx[q] * idx[q]; sxy += idx[q] * yv;
      }
      var d = idx.length * sxx - sx * sx;
      if (!d) return null;
      var mm = (idx.length * sxy - sx * sy) / d;
      return { m: mm, b: (sy - mm * sx) / idx.length };
    }

    /* ---- 三角形／楔形／通道：上下樞紐線 ---- */
    if (info.lin.length) {
      var hiIdx = ph.slice(-4), loIdx = pl.slice(-4);
      var fh = fit(hiIdx, hAt), fl = fit(loIdx, lAt);
      if (fh) {
        line(X(hiIdx[0]), cy(fh.m * hiIdx[0] + fh.b), X(m - 1), cy(fh.m * (m - 1) + fh.b),
             '#1d4ed8', 1.6, null, 0.95);
      }
      if (fl) {
        line(X(loIdx[0]), cy(fl.m * loIdx[0] + fl.b), X(m - 1), cy(fl.m * (m - 1) + fl.b),
             '#1d4ed8', 1.6, null, 0.95);
      }
    }

    /* ---- 支持／阻力（冇就用成交量 POC） ---- */
    var prof = (row && row.prof) || {};
    var price = cAt(m - 1);
    var sup = null, res = null, q2;
    for (q2 = 0; q2 < pl.length; q2++) {
      var lv = lAt(pl[q2]);
      if (lv < price * 0.995 && (sup == null || lv > sup)) sup = lv;
    }
    for (q2 = 0; q2 < ph.length; q2++) {
      var hv = hAt(ph[q2]);
      if (hv > price * 1.005 && (res == null || hv < res)) res = hv;
    }
    if (info.lev.length) {
      if (sup == null) sup = prof.val || null;
      if (res == null) res = prof.vah || null;
      if (sup) {
        line(X(0), cy(sup), X(m - 1), cy(sup), '#0e9f6e', 1.1, '5 4', 0.9);
        text(X(m - 1), cy(sup), 'S ' + nf(sup, Math.abs(sup) >= 100 ? 0 : 2), '#0e9f6e', 'end');
      }
      if (res) {
        line(X(0), cy(res), X(m - 1), cy(res), '#e11d48', 1.1, '5 4', 0.9);
        text(X(m - 1), cy(res), 'R ' + nf(res, Math.abs(res) >= 100 ? 0 : 2), '#e11d48', 'end');
      }
    } else if (prof.poc) {
      line(X(0), cy(prof.poc), X(m - 1), cy(prof.poc), '#94a3b8', 0.9, '2 3', 0.85);
      text(X(m - 1), cy(prof.poc), 'POC ' + nf(prof.poc, Math.abs(prof.poc) >= 100 ? 0 : 2),
           '#64748b', 'end');
    }

    /* ---- 雙底／雙頂 ---- */
    if (info.dbl.length) {
      var isBottom = /bottom/i.test(info.dbl[0]);
      var piv = isBottom ? pl : ph;
      if (piv.length >= 2) {
        var a = piv[piv.length - 2], b = piv[piv.length - 1];
        if (b - a >= 4) {
          var va = isBottom ? lAt(a) : hAt(a), vb = isBottom ? lAt(b) : hAt(b);
          line(X(a), cy(va), X(b), cy(vb), '#f59e0b', 1.4, null, 0.95);
          s += '<circle cx="' + X(a).toFixed(1) + '" cy="' + cy(va).toFixed(1) +
               '" r="3" fill="#f59e0b"/><circle cx="' + X(b).toFixed(1) + '" cy="' +
               cy(vb).toFixed(1) + '" r="3" fill="#f59e0b"/>';
          var nl = isBottom ? -1e9 : 1e9, q3;
          for (q3 = a; q3 <= b; q3++) {
            var zz = isBottom ? hAt(q3) : lAt(q3);
            if (isBottom ? zz > nl : zz < nl) nl = zz;
          }
          line(X(a), cy(nl), X(m - 1), cy(nl), '#f59e0b', 1.0, '3 3', 0.85);
          text(X(a) + 3, cy(nl), 'neckline', '#f59e0b', 'start');
        }
      }
    }

    /* ---- 頭肩頂／頭肩底 ---- */
    if (info.hs.length) {
      var inv = /inverse/i.test(info.hs[0]);
      var piv2 = inv ? pl : ph;
      if (piv2.length >= 3) {
        var p1 = piv2[piv2.length - 3], p2 = piv2[piv2.length - 2], p3 = piv2[piv2.length - 1];
        [p1, p2, p3].forEach(function (qq) {
          var vv = inv ? lAt(qq) : hAt(qq);
          s += '<circle cx="' + X(qq).toFixed(1) + '" cy="' + cy(vv).toFixed(1) +
               '" r="2.8" fill="#8b5cf6"/>';
        });
        var n1 = inv ? hAt(p1) : lAt(p1), n2 = inv ? hAt(p3) : lAt(p3);
        var nl2 = (n1 + n2) / 2;
        line(X(p1), cy(nl2), X(m - 1), cy(nl2), '#8b5cf6', 1.0, '3 3', 0.85);
      }
    }

    return { svg: s ? '<g class="patline">' + s + '</g>' : '', tags: tags };
  }

  window.patOverlay = patOverlay;
  window.patTags = patTags;

  function vf(v, ref) {
    if (v == null || !isFinite(v)) return '';
    if (ref >= 1e9) return (v / 1e9).toFixed(1) + 'B';
    if (ref >= 1e6) return (v / 1e6).toFixed(0) + 'M';
    if (ref >= 1e3) return (v / 1e3).toFixed(0) + 'K';
    return v.toFixed(0);
  }

  /* --------------------------------------------------------------
     彈窗開關
     -------------------------------------------------------------- */
  /* --------------------------------------------------------------
     Finviz 大圖彈窗（手機用：撳圖放大，唔使捲）
     -------------------------------------------------------------- */
  function scoreTag(r, col) {
    if (r.score == null)
      return '<span style="font-size:13px;color:var(--faint);font-weight:700">' + (r.cash_like ? '現金類' : '—') + '</span>';
    return '<span class="g g-' + esc(String(r.grade || '?')) +
      '" style="width:26px;height:26px;font-size:12px">' + esc(String(r.grade || '?')) + '</span>' +
      '<span style="font-size:13px;color:' + col + ';font-weight:700">' + r.score.toFixed(0) + ' 分</span>';
  }

  /* 大圖：Finviz 版面日線圖（比例 932:438＝2.128:1，同 Finviz 官方圖一樣）
     ＋ 下面補 MACD／大資金指標條。冇 finvizSvg 就用返舊 fullChart。 */
  function mainChart(r, avail) {
    if (typeof window.finvizSvg === 'function') {
      var s1 = window.finvizSvg(r.ohlc, r, true);   // 大圖用 3:1（同 Finviz 大圖比例）
      return s1 + indicatorStrip(r.ohlc, { w: avail });
    }
    return fullChart(r.ohlc, { w: avail, row: r });
  }

  function openFinviz(ticker) {
    var r = (window.__DATA__.rows || []).find(function (x) { return x.ticker === ticker; });
    if (!r) return;
    var panel = document.getElementById('chart-panel');
    if (!panel) return;

    document.getElementById('ctk').textContent = r.ticker;
    document.getElementById('cnm').textContent = r.name || '';

    var col = sc(r.score || 0);
    document.getElementById('cmeta').innerHTML =
      '<span style="font-size:15px;font-weight:800">' + money(r.price) + '</span>' +
      '<span class="' + cls(r.change_pct) + '" style="font-size:13px;font-weight:700">' +
      pct(r.change_pct) + '</span>' +
      scoreTag(r, col);

    /* 走勢圖一律本地 SVG（同 latest.json 同一支 K 線，唔再用 Finviz 圖） */
    var avail = Math.max(320, Math.min(1180, (window.innerWidth || 1200) - 60));
    var html = mainChart(r, avail);
    var _tags = (typeof patTags === 'function' ? patTags(r) : []);
    if (_tags.length) {
      html += '<div class="fvpat" style="margin:6px 2px 0;font-size:11px;color:#94a3b8">' +
        _tags.map(function (t) { return '<span style="margin-right:10px">' + esc(t) + '</span>'; })
             .join('') +
        '<span style="opacity:.7">西尾線：藍＝三角／楔形／通道'
        + '　緑＝支持　紅＝阻力　橙＝頸線</span></div>';
    }

    if (typeof window.usPanelHtml === 'function')
      html += '<div style="margin-top:6px">' + window.usPanelHtml(r) + '</div>';
    document.getElementById('cbody').innerHTML = html;
    var note = document.getElementById('cnote') || document.getElementById('cnote2') || document.querySelector('.chart-note');
    if (note) {
      note.style.display = '';
      var _nb = (r.ohlc && r.ohlc.c && r.ohlc.c.length) || 160;
      note.innerHTML = '\u2715 \u95dc\u9589\uff1a\u6372\u9762\u4e0b\u62c9\u3001\u6478\u80cc\u666f\u3001\u6309 ESC \u00b7 \u65e5\u7dda \u00b7 SMA 20/50 \u00b7 MACD(12,26,9) \u00b7 \u6210\u4ea4\u91cf \u2014 \u6700\u65b0 ' + _nb + ' \u500b\u4ea4\u6613\u65e5';
    }
    document.getElementById('chart-modal').classList.add('on');
    document.body.style.overflow = 'hidden';
  }

  function openChart(ticker) {
    var r = (window.__DATA__.rows || []).find(function (x) { return x.ticker === ticker; });
    if (!r) return;
    var panel = document.getElementById('chart-panel');
    if (!panel) return;

    document.getElementById('ctk').textContent = r.ticker;
    document.getElementById('cnm').textContent = r.name || '';

    var col = sc(r.score || 0);
    document.getElementById('cmeta').innerHTML =
      '<span style="font-size:15px;font-weight:800">' + money(r.price) + '</span>' +
      '<span class="' + cls(r.change_pct) + '" style="font-size:13px;font-weight:700">' +
      pct(r.change_pct) + '</span>' +
      scoreTag(r, col) +
      (r.cash_like ? '' : '<span class="pc ' + ((r.pattern_count || 0) >= 20 ? 'pc-3' :
        (r.pattern_count || 0) >= 15 ? 'pc-2' : 'pc-1') + '">' + (r.pattern_count || 0) + ' 形態</span>');

    // 按可用寬度畫圖（手機用返螢幕闊度，最多 1180）
    var avail = Math.max(320, Math.min(1180, (window.innerWidth || 1200) - 68));
    var _ch = mainChart(r, avail);
    if (typeof window.usPanelHtml === 'function')
      _ch += '<div style="margin-top:6px">' + window.usPanelHtml(r) + '</div>';
    // 極端價位（合股／暴跌）→ 圖用對數刻度，喺圖上面用 HTML 講清楚（唔會壓住 K 線）
    var _cc = (r.ohlc && r.ohlc.c) || [], _pos = [], _kx;
    for (_kx = 0; _kx < _cc.length; _kx++) if (_cc[_kx] > 0) _pos.push(_cc[_kx]);
    var _logNote = '';
    if (_pos.length > 5) {
      var _mn = Math.min.apply(null, _pos), _mx = Math.max.apply(null, _pos);
      if (_mn > 0 && _mx / _mn > 50) {
        _logNote = '<div style="display:flex;gap:7px;align-items:flex-start;background:rgba(245,158,11,.12);' +
          'border:1px solid rgba(245,158,11,.34);border-radius:7px;padding:6px 9px;margin:0 0 7px;' +
          'font-size:11.5px;line-height:1.5;color:#fbbf24"><span>\u2696\ufe0f</span><span>' +
          '\u5c0d\u6578\u523b\u5ea6\uff1a\u6b64\u80a1\u50f9\u4f4d\u66fe\u51fa\u73fe\u6975\u7aef\u8df3\u8b8a' +
          '\uff08\u5408\u80a1\uff0f\u66b4\u8dcc\uff09\uff0cY \u8ef8\u7528\u5c0d\u6578\u6bd4\u4f8b\uff0c' +
          '\u6bcf\u4e00\u6bb5\u5347\u8dcc\u90fd\u7747\u5f97\u6e05\u695a\u3002</span></div>';
      }
    }
    document.getElementById('cbody').innerHTML = _logNote + _ch;

    var modal = document.getElementById('chart-modal');
    if (modal) {
      modal.classList.add('on');
      document.body.style.overflow = 'hidden';
      panel.scrollTop = 0;
    } else {
      panel.style.display = 'block';
    }

    document.querySelectorAll('tbody tr').forEach(function (tr) { tr.classList.remove('row-on'); });
    var tr2 = document.querySelector('tbody tr[data-t="' + ticker + '"]');
    if (tr2) tr2.classList.add('row-on');
  }

  function closeChart() {
    var modal = document.getElementById('chart-modal');
    if (modal) modal.classList.remove('on');
    var panel = document.getElementById('chart-panel');
    if (panel) panel.style.display = '';
    document.body.style.overflow = '';
    document.querySelectorAll('tbody tr').forEach(function (tr) { tr.classList.remove('row-on'); });
  }

  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') closeChart();
  });

  var _rzT;
  window.addEventListener('resize', function () {
    var modal = document.getElementById('chart-modal');
    if (!modal || !modal.classList.contains('on')) return;
    clearTimeout(_rzT);
    _rzT = setTimeout(function () {
      var act = document.querySelector('tbody tr.row-on');
      if (act) openChart(act.dataset.t);
    }, 220);
  });

  /* 撳 [data-chart] 開圖 */
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-chart]');
    if (!b) return;
    e.preventDefault();
    openChart(b.dataset.chart);
  });

  /* 導出 */
  window.fullChart = fullChart;
  window.openChart = openChart;
  window.openFinviz = openFinviz;
  window.indicatorStrip = indicatorStrip;
  window.closeChart = closeChart;
})();
