/* ===== MPF 分頁 —— 同美股 stock card 一模一樣嘅卡片佈局 =====
   每隻基金一張 .fvcard：
     header（代號 · 評級 · 訊號數 · 名稱 · NAV · 日變幅 · 評分）
     → NAV 圖（466×219，同 Finviz 同一座標系 x = 33 + 5·i）
     → MACD 面板（macdPanel，同 NAV 圖 x 對齊）
     → 頂底面板（tdxPanel，同 MACD x 對齊）
     → A 波幅 / B 時機 / C 新鮮度 / D 止蝕 四個指標格
     → 止蝕 → 目標 bar（風險回報）
     → NAV 分布（250 日時長加權，代替美股嘅成交量分布）
     → 訊號清單（可摺疊）
     → 警告旗
   撳卡 / 撳圖 → 全螢幕大圖 modal（沿用 #chart-modal）
*/
(function () {
  'use strict';

  var MD = window.__MPF__ || null;
  var S = { prov: 'all', cls: 'all', q: '', sort: 'score' };
  try {
    var ls = localStorage.getItem('ss_mpf');
    if (ls) {
      var o = JSON.parse(ls);
      for (var k in o) if (k in S) S[k] = o[k];
    }
  } catch (e) { /* ignore */ }
  function save() {
    try { localStorage.setItem('ss_mpf', JSON.stringify(S)); } catch (e) { /* ignore */ }
  }

  var UP = 'var(--green)', DN = 'var(--red)';
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c];
    });
  }
  function pct(v, d) {
    if (v == null || !isFinite(v)) return '<span style="color:var(--faint)">\u2014</span>';
    var n = Number(v).toFixed(d == null ? 2 : d);
    return '<span class="' + (v > 0 ? 'up' : v < 0 ? 'dn' : '') + '">' + (v > 0 ? '+' : '') + n + '%</span>';
  }
  function pctTxt(v, d) {           /* 純文字（唔要 span） */
    if (v == null || !isFinite(v)) return '\u2014';
    return (v > 0 ? '+' : '') + Number(v).toFixed(d == null ? 2 : d) + '%';
  }
  function navFmt(v) {              /* NAV 小數位：大於 10 用 3 位，細過 10 用 4 位 */
    if (v == null || !isFinite(v)) return '\u2014';
    var n = Number(v);
    if (n === 0) return '0';
    return n.toFixed(n >= 100 ? 2 : n >= 10 ? 3 : 4);
  }
  function sc(v) {
    return v >= 78 ? 'var(--green)' : v >= 68 ? 'var(--cyan)' : v >= 55 ? 'var(--amber)' : 'var(--red)';
  }
  function provCls(p) { return /宏利/.test(p) ? 'manu' : 'sun'; }
  function provShort(p) { return /宏利/.test(p) ? '宏利' : '永明'; }
  function normCls(ac) { return String(ac || '').replace(/\u57fa\u91d1$/, ''); }
  function shortName(f) {
    return String(f.name || '').replace(/^\s*(\u5b8f\u5229|\u6c38\u660e)(MPF|\u5f37\u7a4d\u91d1)?\s*/, '');
  }
  function riskCls(r) { return r ? 'mfr-' + Math.max(1, Math.min(7, Math.round(r))) : 'mfr-na'; }
  function T(f) { return f && f.tech ? f.tech : null; }

  /* ── 排序 ─────────────────────────────────────────────────── */
  var SORTS = {
    score: { lbl: '\u8a55\u5206 \u9ad8\u2192\u4f4e', dir: -1, get: function (f) { return T(f) ? T(f).score : null; } },
    r12: { lbl: '1 \u5e74\u56de\u5831 \u9ad8\u2192\u4f4e', dir: -1, get: function (f) { return T(f) ? T(f).r12 : null; } },
    r3: { lbl: '3 \u5e74\u56de\u5831 \u9ad8\u2192\u4f4e', dir: -1, get: function (f) { return T(f) ? T(f).r3 : null; } },
    y5: { lbl: '5 \u5e74\u56de\u5831 \u9ad8\u2192\u4f4e', dir: -1, get: function (f) { return (f.cum_return || {})['5Y']; } },
    ytd: { lbl: 'YTD \u9ad8\u2192\u4f4e', dir: -1, get: function (f) { return (f.cum_return || {}).YTD; } },
    vol: { lbl: '\u6ce2\u5e45 \u4f4e\u2192\u9ad8', dir: 1, get: function (f) { return T(f) ? T(f).vol : null; } },
    risk: { lbl: '\u98a8\u96aa\u7d1a\u5225 \u4f4e\u2192\u9ad8', dir: 1, get: function (f) { return f.risk == null ? 99 : f.risk; } },
    chg: { lbl: '\u4e00\u65e5\u8b8a\u5e45 \u9ad8\u2192\u4f4e', dir: -1, get: function (f) { return f.change_pct == null ? null : f.change_pct; } },
    name: { lbl: '\u540d\u7a31 A\u2192Z', dir: 1, get: function (f) { return String(f.name || ''); }, str: true }
  };

  function rows() {
    var list = (MD && MD.funds) || [];
    return list.filter(function (f) {
      if (S.prov !== 'all' && provShort(f.provider) !== S.prov) return false;
      if (S.cls !== 'all' && normCls(f.asset_class) !== S.cls) return false;
      if (S.q) {
        var s = (f.name + ' ' + f.code + ' ' + (f.asset_class || '') + ' ' + (f.unit_class || '') + ' ' + (f.scheme || '')).toLowerCase();
        if (s.indexOf(S.q.toLowerCase()) < 0) return false;
      }
      return true;
    }).sort(function (a, b) {
      var sd = SORTS[S.sort] || SORTS.score;
      var A = sd.get(a), B = sd.get(b);
      if (sd.str) return sd.dir * String(A || '').localeCompare(String(B || ''), 'zh-Hant-HK');
      if (A == null && B == null) return 0;
      if (A == null) return 1;
      if (B == null) return -1;
      return sd.dir * (A - B);
    });
  }

  /* ── NAV 圖（同 Finviz 圖共用座標：x = 33 + 5·i，i = 0…79）───── */
  function navPanel(t, f, H) {
    H = H || 219;
    if (!t || !t.c || t.c.length < 5) return '';
    var W = 466, X0 = 33, DX = 5, n = t.c.length;
    var c = t.c, s20 = t.s20 || [], s50 = t.s50 || [], s200 = t.s200 || [], tt = t.t || [];
    var lo = Infinity, hi = -Infinity, i, v, j;
    for (i = 0; i < n; i++) {
      var arrs = [c, s20, s50, s200];
      for (j = 0; j < 4; j++) {
        v = arrs[j][i];
        if (v != null && isFinite(v)) { if (v < lo) lo = v; if (v > hi) hi = v; }
      }
    }
    if (!isFinite(lo) || !isFinite(hi)) return '';
    var pad = (hi - lo) * 0.10 || (hi * 0.01) || 0.01;
    lo -= pad; hi += pad;
    var padT = 50, padB = 18;
    var span = (hi - lo) || 1;
    function X(k) { return X0 + DX * k; }
    function Y(val) { return padT + ((hi - val) / span) * (H - padT - padB); }
    var g = '';

    /* 白色底 */
    g += '<rect x="0" y="0" width="' + W + '" height="' + H + '" fill="#ffffff"/>';

    /* 水平格線 + 右邊價格軸 */
    for (i = 0; i <= 4; i++) {
      var pv = hi - (hi - lo) * (i / 4);
      var gy = Y(pv);
      g += '<line x1="' + X(0).toFixed(1) + '" y1="' + gy.toFixed(1) + '" x2="435" y2="' + gy.toFixed(1) +
           '" stroke="#e3e7ec" stroke-width="0.8"/>';
      g += '<text x="438" y="' + (gy + 2.6).toFixed(1) + '" font-size="7.5" fill="#9aa0a8" ' +
           'font-family="-apple-system,PingFang HK,sans-serif">' + navFmt(pv) + '</text>';
    }

    /* 月界垂直格線（同 MACD / TDX 同一 x）+ 底部月份 */
    var seg = [], seen = '';
    for (i = 0; i < n; i++) {
      var mm = String(tt[i] || '').slice(0, 2);
      if (mm !== seen) { seg.push([i, mm]); seen = mm; }
    }
    var MN = { '01': 'Jan', '02': 'Feb', '03': 'Mar', '04': 'Apr', '05': 'May', '06': 'Jun',
               '07': 'Jul', '08': 'Aug', '09': 'Sep', '10': 'Oct', '11': 'Nov', '12': 'Dec' };
    for (i = 1; i < seg.length; i++) {
      var gx = X(seg[i][0]);
      g += '<line x1="' + gx.toFixed(1) + '" y1="' + (padT - 4) + '" x2="' + gx.toFixed(1) + '" y2="' + (H - padB + 2) +
           '" stroke="#dfe4ea" stroke-width="0.8" stroke-dasharray="2 3"/>';
      g += '<text x="' + gx.toFixed(1) + '" y="' + (H - 4) + '" font-size="8.5" text-anchor="middle" ' +
           'fill="#9aa3ad" font-family="-apple-system,PingFang HK,sans-serif">' + (MN[seg[i][1]] || '') + '</text>';
    }

    /* 收盤 / NAV 線 + 淡藍填充 */
    var d = '', area = '';
    for (i = 0; i < n; i++) {
      if (c[i] == null) continue;
      var px = X(i).toFixed(2), py = Y(c[i]).toFixed(2);
      d += (d ? 'L' : 'M') + px + ' ' + py;
      area += (area ? 'L' : 'M') + px + ' ' + py;
    }
    if (area) {
      area += 'L' + X(n - 1).toFixed(2) + ' ' + (H - padB) + 'L' + X(0).toFixed(2) + ' ' + (H - padB) + 'Z';
      g += '<path d="' + area + '" fill="rgba(47,111,237,.07)"/>';
    }

    /* SMA 20 / 50 / 200（同 Finviz 一樣嘅顏色）*/
    function ma(arr, color, w) {
      var dd = '', pen = false;
      for (var q = 0; q < n; q++) {
        var vv = arr[q];
        if (vv == null || !isFinite(vv)) { pen = false; continue; }
        dd += (pen ? 'L' : 'M') + X(q).toFixed(2) + ' ' + Y(vv).toFixed(2);
        pen = true;
      }
      return dd ? '<path d="' + dd + '" stroke="' + color + '" stroke-width="' + w +
                  '" fill="none" stroke-linejoin="round" stroke-linecap="round"/>' : '';
    }
    g += ma(s200, '#e6c96a', 1);
    g += ma(s50, '#ffa361', 1);
    g += ma(s20, '#ec86d8', 1);
    g += '<path d="' + d + '" stroke="#2f6fed" stroke-width="1.6" fill="none" ' +
         'stroke-linejoin="round" stroke-linecap="round"/>';

    /* 最後一點 + 黃色現價標籤（Finviz 風格）*/
    var last = null;
    for (i = n - 1; i >= 0; i--) if (c[i] != null) { last = i; break; }
    if (last != null) {
      var ly = Y(c[last]);
      g += '<circle cx="' + X(last).toFixed(1) + '" cy="' + ly.toFixed(1) + '" r="2.2" fill="#2f6fed"/>';
      g += '<rect x="436" y="' + (ly - 6).toFixed(1) + '" width="30" height="12" fill="#fff200"/>';
      g += '<text x="451" y="' + (ly + 2.4).toFixed(1) + '" font-size="7.2" font-weight="700" text-anchor="middle" ' +
           'fill="#1a1a1a" font-family="-apple-system,PingFang HK,sans-serif">' + navFmt(c[last]) + '</text>';
    }

    /* 左上：代號 + 日期；右上：一日變幅 */
    var cdStr = String(f.code || '');
    var cfs = cdStr.length > 9 ? 11.5 : cdStr.length > 7 ? 13 : 15;
    g += '<text x="4" y="16" font-size="' + cfs + '" font-weight="800" fill="#808080" ' +
         'font-family="-apple-system,PingFang HK,sans-serif" letter-spacing="-.3">' +
         esc(cdStr.slice(0, 14)) + '</text>';
    var dt = tt.length ? String(tt[tt.length - 1]) : '';
    var cw = 0, cd = String(f.code || '');
    var ck = cfs / 15;
    for (i = 0; i < cd.length; i++) cw += (/[A-Z]/.test(cd[i]) ? 10.6 : /[0-9]/.test(cd[i]) ? 8.8 : 5.4) * ck;
    g += '<text x="' + (6 + cw + 5).toFixed(1) + '" y="15" font-size="8.5" fill="#9aa3ad" ' +
         'font-family="-apple-system,PingFang HK,sans-serif">' + esc(dt) + '</text>';
    if (f.change_pct != null) {
      g += '<text x="432" y="15" font-size="10.5" font-weight="700" text-anchor="end" ' +
           'fill="' + (f.change_pct >= 0 ? '#009600' : '#d81e2b') + '" ' +
           'font-family="-apple-system,PingFang HK,sans-serif">' + pctTxt(f.change_pct, 2) + '</text>';
    }

    /* 左上 SMA 圖例（同 Finviz 一樣直接疊喺圖上）*/
    function leg(y, label, val, color) {
      return '<text x="5" y="' + y + '" font-size="7.6" font-weight="700" fill="' + color + '" ' +
             'font-family="-apple-system,PingFang HK,sans-serif">' + label +
             (val == null ? '' : ' \u00b7 ' + navFmt(val)) + '</text>';
    }
    g += leg(28, 'SMA 20', s20.length ? s20[s20.length - 1] : null, '#d968c2');
    g += leg(38, 'SMA 50', s50.length ? s50[s50.length - 1] : null, '#f08c3c');
    g += leg(48, 'SMA 200', s200.length ? s200[s200.length - 1] : null, '#c9a94a');

    return '<svg class="mfn-svg" viewBox="0 0 ' + W + ' ' + H + '" preserveAspectRatio="xMidYMid meet" ' +
           'style="display:block;width:100%;height:auto">' + g + '</svg>';
  }

  /* ── MACD 面板（重用 macd_panel.js，同 NAV 圖 x 對齊）────────── */
  function macdBlock(t, H) {
    var svg = (typeof macdPanel === 'function')
      ? macdPanel(t.m, t.sg, t.mh, t.t, H || 88) : '';
    return '<div class="fvmw">' +
      '<div class="fvml"><span><i class="m"></i>MACD</span>' +
      '<span><i class="s"></i>Signal</span><span><i class="h"></i>Histogram</span>' +
      '<span style="margin-left:auto">(12,26,9) \u00b7 \u6700\u5f8c 80 \u65e5</span></div>' +
      svg + '</div>';
  }

  /* ── 頂底面板（重用 tdx_panel.js）──────────────────────────── */
  function tdxBlock(t, H) {
    if (typeof tdxPanel !== 'function') return '';
    var cur = t.tb && t.tb.length ? t.tb[t.tb.length - 1] : null;
    var col = cur == null ? '#64748b' : cur >= 90 ? '#f87171' : cur >= 70 ? '#fbbf24' :
              cur <= 20 ? '#7dd3fc' : cur <= 40 ? '#a3e635' : '#22c55e';
    var lbl = cur == null ? '\u2014' : cur >= 90 ? '\u8d85\u8cb7' :
              cur <= 20 ? '\u8ce3\u5f97\u5c31\u5e95' : cur <= 40 ? '\u4f4e\u4f4d' : '\u4e2d\u6027';
    var svg = tdxPanel({ tb: t.tb, tb_yjd: t.tb_yjd, tb_tr: t.tb_tr, tb_top: t.tb_top, tb_t: t.t }, H || 96);
    if (!svg) return '';
    return '<div class="fvmw tbmw">' +
      '<div class="fvml"><span style="color:#22c55e"><i style="background:#22c55e"></i>\u9802\u5e95</span>' +
      '<span style="opacity:.55"><i style="background:#e2e8f0"></i>YJD</span>' +
      '<span style="opacity:.55"><i style="background:#fbbf24"></i>\u8da8\u52e2</span>' +
      '<span style="opacity:.55"><i style="background:#a855f7"></i>\u9802\u90e8</span>' +
      '<span style="margin-left:auto;color:' + col + ';font-weight:800">' +
        (cur == null ? '\u2014' : cur.toFixed(1)) + ' <span style="opacity:.7">' + lbl + '</span></span></div>' +
      svg + '</div>';
  }

  /* ── 四個指標格：A 波幅 / B 時機 / C 新鮮度 / D 止蝕 ─────────── */
  function metrics(t, f) {
    var vol = t.vol, h = '<div class="metrics">';
    var vc = '#4ade80', vl = '\u4f4e\u6ce2\u5e45';
    if (vol != null) {
      if (vol > 20) { vc = '#ef4444'; vl = '\u6975\u9ad8\u6ce2\u5e45'; }
      else if (vol > 12) { vc = '#f59e0b'; vl = '\u9ad8\u6ce2\u5e45'; }
      else if (vol > 6) { vc = '#a3e635'; vl = '\u4e2d\u6ce2\u5e45'; }
    }
    h += '<div class="met"><div class="met-k">A. \u6ce2\u5e45</div>' +
      '<div class="met-v" style="color:' + vc + '">' + vl + '</div>' +
      '<div class="met-s">\u5e74\u6ce2\u5e45 ' + (vol == null ? '\u2014' : vol.toFixed(1) + '%') + '</div></div>';

    var tmC = '#4ade80', tmL = '\u597d', d5 = t.dma50;
    if (d5 != null) {
      if (d5 >= 8) { tmC = '#ef4444'; tmL = '\u904e\u71b1'; }
      else if (d5 >= 4) { tmC = '#f59e0b'; tmL = '\u504f\u9ad8'; }
      else if (d5 <= -8) { tmC = '#7dd3fc'; tmL = '\u8d85\u8dcc'; }
      else if (d5 <= -4) { tmC = '#a3e635'; tmL = '\u504f\u4f4e'; }
    }
    h += '<div class="met"><div class="met-k">B. \u6642\u6a5f</div>' +
      '<div class="met-v" style="color:' + tmC + '">' + tmL + '</div>' +
      '<div class="met-s">\u8dddMA50 ' + (d5 == null ? '\u2014' : pctTxt(d5)) + '</div></div>';

    var ds = t.ds;
    var fC = ds == null ? 'var(--faint)' : ds <= 2 ? '#4ade80' : ds <= 5 ? '#86efac' :
             ds <= 10 ? '#a3e635' : ds <= 25 ? '#fbbf24' : '#f87171';
    var fSub = ds == null ? '\u2014' : ds === 0 ? '\u4eca\u65e5\u7834\u9802' :
               ds <= 2 ? '\u525b\u7834\u9802' : ds <= 10 ? '\u4ef2\u65b0\u9bae' :
               ds <= 25 ? '\u958b\u59cb\u820a' : '\u5df2\u8001\u5316';
    h += '<div class="met"><div class="met-k">C. \u65b0\u9bae\u5ea6</div>' +
      '<div class="met-v" style="color:' + fC + '">' + (ds == null ? '\u2014' : ds + '\u65e5') + '</div>' +
      '<div class="met-s">' + fSub + '</div></div>';

    var stop = t.stop, navv = f.nav;
    h += '<div class="met"><div class="met-k">D. \u6b62\u8755</div>' +
      '<div class="met-v" style="color:#f87171">' + (stop == null ? '\u2014' : navFmt(stop)) + '</div>' +
      '<div class="met-s">' + (stop && navv ? '\u8755 ' + pctTxt((stop / navv - 1) * 100) : '\u2014') + '</div></div>';
    h += '</div>';
    return h;
  }

  /* ── 止蝕 → 目標 bar（同美股一樣）──────────────────────────── */
  function tgtBar(t, f) {
    var nav = f.nav, stop = t.stop, t1 = t.t1, t2 = t.t2;
    if (!(stop && t1 && t2 && stop < nav && t2 > nav)) return '';
    var lo = stop, hi = t2, sp = hi - lo;
    if (!(sp > 0)) return '';
    var pP = (nav - lo) / sp * 100, p1 = (t1 - lo) / sp * 100;
    var rr = t.rr;
    var rc = rr >= 2 ? 'rr-good' : rr >= 1.2 ? 'rr-mid' : 'rr-bad';
    return '<div class="tgt"><div class="tgt-tr">' +
      '<span style="color:#f87171"><svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" style="vertical-align:-1px"><circle cx="12" cy="12" r="9"/><path d="M6 6l12 12"/></svg> \u6b62\u8755 ' + navFmt(stop) +
        ' <span style="opacity:.8">(' + pctTxt((stop / nav - 1) * 100) + ')</span></span>' +
      '<span class="rr ' + rc + '">\u98a8\u96aa\u56de\u5831 1:' + (rr == null ? '\u2014' : rr.toFixed(1)) + '</span>' +
      '<span style="color:#4ade80"><svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" style="vertical-align:-1px"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4"/></svg> ' +
        navFmt(t1) + ' / ' + navFmt(t2) +
        ' <span style="opacity:.8">(' + pctTxt((t1 / nav - 1) * 100) + ' / ' + pctTxt((t2 / nav - 1) * 100) + ')</span></span>' +
      '</div><div class="tgt-bar">' +
      '<div class="tgt-mk" style="left:' + pP.toFixed(1) + '%"></div>' +
      '<div class="tgt-mk" style="left:' + Math.max(0, Math.min(100, p1)).toFixed(1) + '%;background:#14b8a6"></div>' +
      '</div><div class="tgt-lbl"><span>' + navFmt(stop) + '</span>' +
      '<span style="color:var(--text);font-weight:800">\u73fe\u50f9 ' + navFmt(nav) + '</span>' +
      '<span>' + navFmt(t2) + '</span></div></div>';
  }

  /* ── NAV 分布（代替美股嘅籌碼分布）────────────────────────── */
  function profPanel(t, f) {
    var pf = t.prof;
    if (!pf || !pf.vp || !pf.vp.length) return '';
    var vp = pf.vp, price = f.nav;
    var MOB = window.innerWidth <= 560;
    var i, b;
    if (MOB && vp.length > 12) {
      var m12 = [];
      for (b = 0; b < vp.length; b += 2) {
        var a2 = vp[b], z2 = vp[b + 1] || vp[b];
        m12.push([a2[0], z2[1], a2[2] + (z2[2] || 0)]);
      }
      vp = m12;
    }
    var mx = 0;
    for (i = 0; i < vp.length; i++) if (vp[i][2] > mx) mx = vp[i][2];
    if (mx <= 0) return '';
    var ci = -1;
    for (i = 0; i < vp.length; i++) { if (price >= vp[i][0] && price <= vp[i][1]) { ci = i; break; } }
    if (ci < 0) ci = price < vp[0][0] ? 0 : vp.length - 1;

    var bcls, blbl;
    if (pf.trapped >= 60) { bcls = 'bad'; blbl = pf.trapped.toFixed(0) + '% \u9ad8\u4f4d\u87e0\u8ca8'; }
    else if (pf.trapped >= 35) { bcls = 'mid'; blbl = pf.trapped.toFixed(0) + '% \u9ad8\u4f4d\u87e0\u8ca8'; }
    else { bcls = 'good'; blbl = pf.trapped.toFixed(0) + '% \u9ad8\u4f4d\u87e0\u8ca8'; }

    var h = '<div class="vp"><div class="vp-hd">' +
      '<span class="vp-t">NAV \u5206\u5e03 \u00b7 250 \u65e5</span>' +
      '<span class="vp-badge ' + bcls + '">' + blbl + '</span></div>';
    h += '<div class="vp-rows">';
    for (i = vp.length - 1; i >= 0; i--) {
      var lo = vp[i][0], hi = vp[i][1], v = vp[i][2];
      var w = (v / mx * 100).toFixed(1);
      var isPoc = Math.abs(lo - pf.poc) < 1e-6 || (pf.poc >= lo && pf.poc <= hi);
      var mid = (lo + hi) / 2;
      var cls = isPoc ? 'poc' : (mid > price ? 'trap' : (mid < price ? 'prof' : 'thin'));
      h += '<div class="vp-r' + (i === ci ? ' cur' : '') + '" title="' + navFmt(lo) + '\u2013' + navFmt(hi) + ' \u00b7 ' + v.toFixed(1) + '%">' +
        '<span class="vp-p">' + navFmt(mid) + '</span>' +
        '<span class="vp-bw"><span class="vp-b ' + cls + '" style="width:' + w + '%"></span>' +
        (i === ci ? '<span class="vp-now" style="left:' + Math.min(98, Math.max(0, (price - lo) / (hi - lo || 1) * 100)).toFixed(0) + '%"></span>' : '') +
        '</span></div>';
    }
    h += '</div>';
    h += '<div class="vp-ft">' +
      '<span>\u5e73\u5747 NAV <b>' + navFmt(pf.ac) + '</b> (' + (pf.ac_dist == null ? '\u2014' : pctTxt(pf.ac_dist)) + ')</span>' +
      '<span>POC <b>' + navFmt(pf.poc) + '</b></span>' +
      '<span>\u96c6\u4e2d\u5ea6 <b>' + (pf.conc * 100).toFixed(0) + '</b></span></div>';
    h += '<div class="vp-sum">' + esc(pf.label) + '</div>';
    h += '</div>';
    return h;
  }

  /* ── 訊號清單（可摺疊，同美股形態清單一樣）──────────────────── */
  function sigList(t) {
    var ss = t.sigs || [];
    if (!ss.length) return '';
    var h = '<div class="patl" data-pc="' + ss.length + '">' +
      '<div class="patl-hd"><span class="patl-arw">\u25b6</span>' +
      '\u8a0a\u865f\u6e05\u55ae (' + ss.length + ')</div><div class="patl-body">';
    for (var i = 0; i < ss.length; i++) {
      h += '<span class="ptag g-' + esc(ss[i][1] || 'ma') + '">' + esc(ss[i][0]) + '</span>';
    }
    return h + '</div></div>';
  }

  /* ── 警告旗 ──────────────────────────────────────────────── */
  function flagsRow(t) {
    var h = '<div class="flags">';
    var v = t.vol;
    var vc = v == null ? 'var(--faint)' : v >= 24 ? '#ef4444' : v >= 16 ? '#f59e0b' : v >= 6 ? '#a3e635' : '#4ade80';
    h += '<span class="fl" style="background:rgba(255,255,255,.06);color:' + vc + '">\u5e74\u6ce2\u5e45 ' +
         (v == null ? '\u2014' : v.toFixed(1) + '%') + '</span>';
    if (t.rsi != null) {
      h += '<span class="fl" style="background:rgba(255,255,255,.06);color:' +
           (t.rsi >= 85 ? '#fca5a5' : t.rsi >= 72 ? '#fcd34d' : t.rsi <= 30 ? '#7dd3fc' : 'var(--faint)') +
           '">RSI ' + t.rsi.toFixed(0) + '</span>';
    }
    if (t.atr_wk_pct != null) {
      h += '<span class="fl" style="background:rgba(255,255,255,.06);color:var(--faint)">\u9031ATR ' +
           t.atr_wk_pct.toFixed(2) + '%</span>';
    }
    var flg = t.flags || [];
    for (var i = 0; i < flg.length; i++) {
      h += '<span class="fl ' + (flg[i][0] === 'extreme' ? 'fl-ex' : 'fl-wr') + '">' +
           (flg[i][0] === 'extreme' ? '\u2717 ' : '! ') + esc(flg[i][1]) + '</span>';
    }
    if (!flg.length) h += '<span class="fl fl-ok">\u2713 \u5187\u8b66\u544a</span>';
    return h + '</div>';
  }

  /* ── 一張卡 ──────────────────────────────────────────────── */
  function card(f) {
    var t = T(f);
    var lvl = '', flg = (t && t.flags) || [];
    for (var i = 0; i < flg.length; i++) if (flg[i][0] === 'extreme') { lvl = ' danger'; break; }
    if (!lvl) for (var j = 0; j < flg.length; j++) if (flg[j][0] === 'warn') { lvl = ' warn'; break; }

    var code = String(f.code || '');
    var h = '<div class="fvcard' + lvl + (t ? '' : ' mf-plain') + '" data-code="' + esc(code) + '"><div class="fvhd">' +
      '<span class="fvtk' + (code.length > 8 ? ' mf-long' : '') + '">' + esc(code) + '</span>' +
      (t ? '<span class="g g-' + esc(t.grade) + '">' + esc(t.grade) + '</span>' : '') +
      '<span class="fvpcx">' + (t ? (t.sigs || []).length + ' \u8a0a\u865f' : '\u2014') + '</span>' +
      '<span class="fvnm"><span class="mf-prov ' + provCls(f.provider) + '">' + provShort(f.provider) + '</span>' +
        esc(shortName(f)) +
        (f.unit_class && f.unit_class !== '--' ? '<span class="mf-unit">' + esc(f.unit_class) + '</span>' : '') +
      '</span>' +
      '<span class="fvpx">' + (f.interest_rate ? f.interest_rate.toFixed(3) + '%' : navFmt(f.nav)) + '</span>' +
      (f.change_pct == null ? '' : '<span class="fvch ' + (f.change_pct > 0 ? 'up' : f.change_pct < 0 ? 'dn' : '') + '">' + pctTxt(f.change_pct, 2) + '</span>') +
      (t ? '<span class="fvsc" style="color:' + sc(t.score) + '">' + t.score + '</span>' : '<span class="fvsc" style="color:var(--faint)">\u2014</span>') +
      '</div>';

    if (t) {
      h += '<div class="fvwrap" role="button" tabindex="0" aria-label="\u653e\u5927 ' + esc(code) + ' \u5716\u8868">' +
        '<div class="mfchart">' + navPanel(t, f) + '</div>' +
        '<span class="fvzoom" aria-hidden="true">' +
          '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5L21 21M10.5 7.5v6M7.5 10.5h6"/></svg>' +
        '</span></div>';
      h += macdBlock(t, 88);
      h += tdxBlock(t, 96);
      h += metrics(t, f);
      h += tgtBar(t, f);
      h += profPanel(t, f);
      h += sigList(t);
      h += flagsRow(t);
    } else {
      /* 冇 NAV 歷史（例如宏利利息基金只出年利率）*/
      h += '<div class="mfchart mfno"><div class="mfno-t">\u6c92\u6709 NAV \u6b77\u53f2\u8d70\u52e2</div>' +
        '<div class="mfno-s">' + (f.interest_rate
          ? '\u6b0a\u76ca\u53ea\u4f9b\u61c9\u5e74\u5229\u7387 ' + f.interest_rate.toFixed(3) + '%\uff08\u4fdd\u8b49\u5229\u7387\u578b\u8ca8\u5e63\u57fa\u91d1\uff09'
          : '\u5b98\u7db2\u672a\u63d0\u4f9b\u6b77\u53f2\u6de8\u503c') + '</div></div>';
    }
    h += '</div>';
    return h;
  }

  /* ── 大圖 modal（沿用 #chart-modal）────────────────────────── */
  function openMpf(code) {
    var f = null, list = (MD && MD.funds) || [];
    for (var i = 0; i < list.length; i++) if (list[i].code === code) { f = list[i]; break; }
    if (!f) return;
    var panel = document.getElementById('chart-panel');
    if (!panel) return;
    var t = T(f);
    document.getElementById('ctk').textContent = f.code;
    document.getElementById('cnm').textContent = f.name + (f.unit_class && f.unit_class !== '--' ? ' \u00b7 ' + f.unit_class : '') + ' \u00b7 ' + provShort(f.provider);
    var meta = '<span style="font-size:15px;font-weight:800">' +
      (f.interest_rate ? f.interest_rate.toFixed(3) + '%' : navFmt(f.nav)) + '</span>' +
      (f.change_pct == null ? '' : '<span class="' + (f.change_pct > 0 ? 'up' : f.change_pct < 0 ? 'dn' : '') + '" style="font-size:13px;font-weight:700">' + pctTxt(f.change_pct, 2) + '</span>') +
      (t ? '<span class="g g-' + esc(t.grade) + '" style="width:26px;height:26px;font-size:12px">' + esc(t.grade) + '</span>' +
           '<span style="font-size:13px;color:' + sc(t.score) + ';font-weight:700">' + t.score + ' \u5206</span>' : '') +
      (f.risk != null ? '<span class="mf-risk ' + riskCls(f.risk) + '" title="\u98a8\u96aa\u7d1a\u5225">' + f.risk + '</span>' : '');
    document.getElementById('cmeta').innerHTML = meta;
    var note = document.getElementById('cnote2');
    if (note) {
      note.innerHTML = 'NAV \u65e5\u7dda \u00b7 SMA 20/50/200 \u00b7 MACD(12,26,9) \u00b7 \u9802\u5e95 (\u901a\u9054\u4fe1)' +
        '<span style="opacity:.6"> \u2014 \u5716\u8868\u986f\u793a\u6700\u5f8c 80 \u500b NAV\uff0c\u8cc7\u6599\u70ba\u5b98\u65b9\u6bcf\u65e5\u6de8\u503c</span>';
    }

    var html = '';
    if (t) {
      html += '<div class="mfchart" style="border-radius:7px 7px 0 0">' + navPanel(t, f, 250) + '</div>';
      html += '<div class="fvmw" style="border-radius:0 0 7px 7px;padding:5px 0 7px">' +
        '<div class="fvml"><span><i class="m"></i>MACD</span><span><i class="s"></i>Signal</span>' +
        '<span><i class="h"></i>Histogram</span><span style="margin-left:auto">(12,26,9) \u00b7 \u6700\u5f8c 80 \u65e5</span></div>' +
        ((typeof macdPanel === 'function') ? macdPanel(t.m, t.sg, t.mh, t.t, 100) : '') + '</div>';
      html += '<div class="fvmw tbmw" style="border-radius:7px;margin-top:6px">' +
        '<div class="fvml"><span style="color:#22c55e"><i style="background:#22c55e"></i>\u9802\u5e95</span>' +
        '<span style="opacity:.55"><i style="background:#e2e8f0"></i>YJD</span>' +
        '<span style="opacity:.55"><i style="background:#fbbf24"></i>\u8da8\u52e2</span>' +
        '<span style="opacity:.55"><i style="background:#a855f7"></i>\u9802\u90e8</span></div>' +
        ((typeof tdxPanel === 'function') ? tdxPanel({ tb: t.tb, tb_yjd: t.tb_yjd, tb_tr: t.tb_tr, tb_top: t.tb_top, tb_t: t.t }, 108) : '') +
        '</div>';
      html += metrics(t, f);
      html += tgtBar(t, f);
      html += mpfDetail(f, t);
      html += profPanel(t, f);
      html += sigList(t);
      html += flagsRow(t);
    } else {
      html += '<div class="mfchart mfno"><div class="mfno-t">\u6c92\u6709 NAV \u6b77\u53f2\u8d70\u52e2</div></div>';
      html += mpfDetail(f, t);
    }
    document.getElementById('cbody').innerHTML = html;
    document.getElementById('chart-modal').classList.add('on');
    document.body.style.overflow = 'hidden';
    panel.scrollTop = 0;
  }

  /* ── 詳情（modal 用）：回報、曆年、成立日、目標 ─────────────── */
  function mpfDetail(f, t) {
    var cv = f.cum_return || {}, cal = f.calendar_returns || {};
    var kv = [];
    function add(k, v) { kv.push('<span>' + k + '<b>' + v + '</b></span>'); }
    add('\u6210\u7acb', esc(f.launch || '\u2014'));
    add('\u98a8\u96aa\u7d1a\u5225', f.risk == null ? '\u2014' : f.risk);
    add('\u8cc7\u7522\u985e\u5225', esc(f.asset_class || '\u2014') + (f.unit_class && f.unit_class !== '--' ? ' \u00b7 \u55ae\u4f4d ' + esc(f.unit_class) : ''));
    add('\u4f30\u503c\u65e5', esc(f.as_of || '\u2014'));
    add('3M', pct(cv['3M'], 2)); add('YTD', pct(cv.YTD, 2));
    add('1Y', pct(cv['1Y'], 2)); add('3Y', pct(cv['3Y'], 2));
    add('5Y', pct(cv['5Y'], 2)); add('10Y', pct(cv['10Y'], 2));
    if (cv.SIP != null) add('\u6210\u7acb\u81f3\u4eca', pct(cv.SIP, 2));
    if (f.interest_rate != null && f.interest_rate > 0) add('\u5e74\u5229\u7387', f.interest_rate.toFixed(3) + '%');
    if (t) {
      add('1\u5e74\u56de\u5831(\u8a08\u7b97)', pct(t.r12, 2));
      add('\u6b77\u53f2\u9ad8\u4f4d', navFmt(t.hi250));
      add('\u8ddd\u9ad8\u4f4d', pct(t.from_hi, 1));
    }
    var calKeys = Object.keys(cal).sort().reverse();
    var calHtml = calKeys.length
      ? calKeys.map(function (k) { return '<i>' + esc(k) + ' ' + pct(cal[k], 1) + '</i>'; }).join('')
      : '';
    var obj = f.objective ? '<div class="mpfd-obj">' + esc(f.objective).replace(/\r?\n/g, '<br>') + '</div>' : '';
    return '<div class="mpfd"><div class="mpfd-kv">' + kv.join('') + '</div>' +
      (calHtml ? '<div class="mpfd-cal"><span style="font-size:10.5px;color:var(--faint);margin-right:4px">\u66c6\u5e74\u56de\u5831</span>' + calHtml + '</div>' : '') +
      obj + '</div>';
  }

  /* ── 繪製 ────────────────────────────────────────────────── */
  function draw() {
    var host = document.getElementById('mpfbody');
    if (!host) return;
    var list = rows();
    var h = '';
    if (!list.length) {
      h = '<div style="padding:40px;text-align:center;color:var(--faint)">\u6c92\u7b26\u5408\u689d\u4ef6\u5605\u57fa\u91d1</div>';
    } else {
      h = '<div class="fvgrid">' + list.map(card).join('') + '</div>';
    }
    var total = ((MD && MD.funds) || []).length;
    h += '<div class="fvperf">\u986f\u793a ' + list.length + ' / ' + total + ' \u96bb\u57fa\u91d1 \u00b7 ' +
      (MD ? esc(MD.generated) : '') + ' \u00b7 \u64b3\u4e00\u4e0b\u5361\u7247\u653e\u5927\u5716\u8868</div>';
    host.innerHTML = h;
    host.classList.add('cards');

    host.querySelectorAll('.fvcard').forEach(function (c) {
      c.onclick = function () { openMpf(c.dataset.code); };
      c.querySelectorAll('.patl-hd').forEach(function (hd) {
        hd.onclick = function (ev) { ev.stopPropagation(); hd.parentElement.classList.toggle('open'); };
      });
      var w = c.querySelector('.fvwrap');
      if (w) {
        w.onclick = function (ev) { ev.stopPropagation(); openMpf(c.dataset.code); };
        w.onkeydown = function (ev) {
          if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); openMpf(c.dataset.code); }
        };
      }
    });
  }

  function stats() {
    var host = document.getElementById('mpfstats');
    if (!host || !MD) return;
    var f = MD.funds || [];
    var manu = f.filter(function (x) { return provShort(x.provider) === '\u5b8f\u5229'; }).length;
    var sun = f.length - manu;
    var dates = f.map(function (x) { return x.as_of; }).filter(Boolean).sort();
    var latest = dates.length ? dates[dates.length - 1] : '\u2014';
    var scored = f.filter(function (x) { return x.tech; });
    var ab = scored.filter(function (x) { return x.tech.grade === 'A' || x.tech.grade === 'B'; }).length;
    var avg = scored.length ? scored.reduce(function (s, x) { return s + (x.tech.score || 0); }, 0) / scored.length : 0;
    var top = scored.slice().sort(function (a, b) { return (b.tech.score || 0) - (a.tech.score || 0); })[0];
    host.innerHTML =
      '<div class="stat"><div class="stat-k">\u57fa\u91d1\u7e3d\u6578</div><div class="stat-v">' + f.length +
        '</div><div class="stat-s">\u5b8f\u5229 ' + manu + ' \u00b7 \u6c38\u660e ' + sun + '</div></div>' +
      '<div class="stat"><div class="stat-k">\u6700\u65b0\u4f30\u503c\u65e5</div><div class="stat-v" ' +
        'style="font-size:15px">' + esc(latest) + '</div><div class="stat-s">\u5b98\u65b9\u6bcf\u65e5 NAV</div></div>' +
      '<div class="stat"><div class="stat-k">A / B \u7d1a</div><div class="stat-v" style="color:var(--green)">' + ab +
        '<small>/' + scored.length + '</small></div><div class="stat-s">\u8d8b\u52e2\u8a55\u5206 68+</div></div>' +
      '<div class="stat"><div class="stat-k">\u5e73\u5747\u8a55\u5206</div><div class="stat-v" style="color:' + sc(avg) + '">' +
        avg.toFixed(0) + '<small>/100</small></div><div class="stat-s">\u6574\u9ad4\u5e73\u5747</div></div>' +
      '<div class="stat"><div class="stat-k">\u6700\u9ad8\u5206</div><div class="stat-v" style="font-size:15px;color:var(--cyan)">' +
        esc(top ? top.code : '\u2014') + '</div><div class="stat-s">' + (top ? top.tech.score + ' \u00b7 ' + esc(shortName(top)) : '') + '</div></div>';
  }

  /* ── 篩選器 ──────────────────────────────────────────────── */
  function buildControls() {
    var pb = document.querySelectorAll('#mpfprov .chip');
    pb.forEach(function (b) {
      b.classList.toggle('on', b.dataset.p === S.prov);
      b.onclick = function () {
        pb.forEach(function (x) { x.classList.remove('on'); });
        b.classList.add('on'); S.prov = b.dataset.p; save(); draw();
      };
    });
    var qq = document.getElementById('mpfq');
    if (qq) {
      qq.value = S.q || '';
      var qt;
      qq.oninput = function () {
        clearTimeout(qt);
        qt = setTimeout(function () { S.q = qq.value.trim(); save(); draw(); }, 160);
      };
    }
    var sel = document.getElementById('mpfcls');
    if (sel) {
      var clsSet = {};
      ((MD && MD.funds) || []).forEach(function (f) { clsSet[normCls(f.asset_class)] = 1; });
      var order = ['\u80a1\u7968', '\u6df7\u5408\u8cc7\u7522', '\u50b5\u5238', '\u8ca8\u5e63\u5e02\u5834', '\u4fdd\u8b49'];
      var keys = Object.keys(clsSet).sort(function (a, b) {
        var ia = order.indexOf(a), ib = order.indexOf(b);
        return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib) || a.localeCompare(b, 'zh-Hant-HK');
      });
      var so = '<option value="all">\u5168\u90e8\u985e\u5225</option>' +
        keys.map(function (k) { return '<option value="' + esc(k) + '">' + esc(k) + '</option>'; }).join('');
      sel.innerHTML = so;
      if (S.cls !== 'all' && !clsSet[S.cls]) S.cls = 'all';
      sel.value = S.cls;
      sel.onchange = function () { S.cls = sel.value; save(); draw(); };
    }
    var ss = document.getElementById('mpfsort');
    if (ss) {
      ss.innerHTML = Object.keys(SORTS).map(function (k) {
        return '<option value="' + k + '">' + SORTS[k].lbl + '</option>';
      }).join('');
      if (!SORTS[S.sort]) S.sort = 'score';
      ss.value = S.sort;
      ss.onchange = function () { S.sort = ss.value; save(); draw(); };
    }
  }

  var inited = false;
  var NOTE0 = null;                 /* 美股 modal 底部原本嗰句說明 */
  function init() {
    /* #chart-modal 原本住喺 #tab-stocks 入面；MPF 分頁開住嗰陣 tab-stocks
       係 display:none，modal 會跟住隱形 → 搬去 body 一次過解決。*/
    var cm = document.getElementById('chart-modal');
    if (cm && cm.parentNode !== document.body) document.body.appendChild(cm);

    if (!MD) {
      var b = document.getElementById('mpfbody');
      if (b) b.innerHTML = '<div class="note">\u5c1a\u672a\u6709 MPF \u8cc7\u6599 \u2014 \u8acb\u5148\u57f7\u884c <code>python3 mpf/fetch_mpf.py --history 260</code></div>';
      return;
    }
    var ne0 = document.getElementById('cnote2');
    if (ne0 && NOTE0 == null) NOTE0 = ne0.innerHTML;
    buildControls();
    stats();
    draw();
    inited = true;
  }

  /* ── 分頁切換 ────────────────────────────────────────────── */
  window.ssTab = function (name) {
    var isMpf = name === 'mpf';
    var s = document.getElementById('tab-stocks'), m = document.getElementById('tab-mpf');
    if (s) s.style.display = isMpf ? 'none' : 'block';
    if (m) m.style.display = isMpf ? 'block' : 'none';
    document.querySelectorAll('.tab[data-tab]').forEach(function (t) {
      t.classList.toggle('on', t.dataset.tab === name);
    });
    try { localStorage.setItem('ss_tab', name); } catch (e) { /* ignore */ }
    if (isMpf && !inited) init();
    else if (!isMpf && NOTE0 != null) {
      var ne = document.getElementById('cnote2');
      if (ne) ne.innerHTML = NOTE0;      /* 返去美股：還原底部說明 */
    }
  };
  window.__mpfInit = init;
  window.openMpf = openMpf;

  document.addEventListener('DOMContentLoaded', function () {
    var last = 'stocks';
    try { last = localStorage.getItem('ss_tab') || 'stocks'; } catch (e) { /* ignore */ }
    if (window.location.hash === '#mpf') last = 'mpf';
    if (last === 'mpf') window.ssTab('mpf');
  });
})();
