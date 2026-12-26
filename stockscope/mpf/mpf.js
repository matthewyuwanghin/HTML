(function () {
  'use strict';

  var MD = window.__MPF__ || null;
  var S = { prov: 'all', cls: 'all', q: '', sort: 'y25', tier: 'all' };
  try {
    var ls = localStorage.getItem('ss_mpf');
    if (ls) { var o = JSON.parse(ls); for (var k in o) if (k in S) S[k] = o[k]; }
  } catch (e) { /* ignore */ }
  var VMODE = 'cards';
  try { var mv0 = localStorage.getItem('ss_mpf_v'); if (mv0 === 'annual' || mv0 === 'cards') VMODE = mv0; } catch (e) { /* ignore */ }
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
  function pctTxt(v, d) {
    if (v == null || !isFinite(v)) return '\u2014';
    return (v > 0 ? '+' : '') + Number(v).toFixed(d == null ? 2 : d) + '%';
  }
  function num(v, d) {
    if (v == null || !isFinite(v)) return '\u2014';
    return Number(v).toFixed(d == null ? 2 : d);
  }
  function navFmt(v) {
    if (v == null || !isFinite(v)) return '\u2014';
    var n = Number(v);
    // NAV = 0 \u4ee3\u8868\u57fa\u91d1\u516c\u53f8\u5187\u516c\u5e03\uff08\u4f8b\u5982\u4fdd\u8b49\u57fa\u91d1\u53ea\u5831\u5229\u7387\uff09\uff0c\u5514\u597d\u986f\u793a\u6210 $0.000
    if (!(n > 0)) return '\u672a\u516c\u5e03';
    return n.toFixed(n >= 100 ? 2 : n >= 10 ? 3 : 4);
  }
  function sc(v) {
    return v >= 78 ? 'var(--green)' : v >= 68 ? 'var(--cyan)' : v >= 55 ? 'var(--amber)' : 'var(--red)';
  }
  function T(f) { return f && f.tech ? f.tech : null; }
  /* 優質／偏高：唔追高既係「優質」（距 MA50 ≤8%、年波幅 <25%） */
  function mpfHot(f) {
    var t = T(f); if (!t) return false;
    return (t.rsi != null && t.rsi >= 75) || (t.dma50 != null && t.dma50 >= 20);
  }
  function mpfWorth(f) {
    var t = T(f); if (!t || t.monthly || t.score == null) return false;
    return t.score >= 70 && !mpfHot(f);
  }
  function mpfPremium(f) {
    var t = T(f); if (!t || t.monthly) return false;
    return t.dma50 != null && t.dma50 <= 8 && (t.vol == null || t.vol < 25);
  }
  /* MPF 冇即時價：每隻基金一日只公布一次 NAV（有時 T+1 先出）
     → 卡片標「● NAV MM-DD」，超過 7 日未更新就轉紅提醒 */
  function navAge(d) {
    if (!d) return null;
    var t = new Date(String(d).slice(0, 10) + 'T00:00:00Z').getTime();
    if (isNaN(t)) return null;
    var a = Math.floor((Date.now() - t) / 86400000);
    return a < 0 ? 0 : a;
  }
  function navCls(a) { return a == null ? 'nd-na' : a <= 3 ? 'nd-ok' : a <= 7 ? 'nd-warn' : 'nd-stale'; }
  function navTxt(d, a) {
    if (!d) return 'NAV \u2014';
    return '\u25cf NAV ' + String(d).slice(5) + (a == null || a <= 7 ? '' : ' \u26a0 ' + a + '\u65e5');
  }

  /* ── 受託人調色板（動態：11 間都要有自己嘅色）──────────────── */
  var PROV_COLORS = [
    ['rgba(34,197,94,.16)', '#4ade80', 'rgba(34,197,94,.35)'],
    ['rgba(245,158,11,.16)', '#fbbf24', 'rgba(245,158,11,.35)'],
    ['rgba(91,141,239,.16)', '#93b4f5', 'rgba(91,141,239,.35)'],
    ['rgba(168,85,247,.16)', '#c084fc', 'rgba(168,85,247,.35)'],
    ['rgba(20,184,166,.16)', '#2dd4bf', 'rgba(20,184,166,.35)'],
    ['rgba(244,63,94,.16)', '#fb7185', 'rgba(244,63,94,.35)'],
    ['rgba(251,146,60,.16)', '#fb923c', 'rgba(251,146,60,.35)'],
    ['rgba(56,189,248,.16)', '#7dd3fc', 'rgba(56,189,248,.35)'],
    ['rgba(232,121,249,.16)', '#f0abfc', 'rgba(232,121,249,.35)'],
    ['rgba(163,230,53,.16)', '#bef264', 'rgba(163,230,53,.35)'],
    ['rgba(148,163,184,.16)', '#cbd5e1', 'rgba(148,163,184,.35)']
  ];
  var _provIdx = {};
  function provIdx(p) {
    var k = String(p || '');
    if (!(_provIdx[k] >= 0)) {
      var i = 0, s = 0;
      for (; i < k.length; i++) s = (s * 31 + k.charCodeAt(i)) % 100000;
      _provIdx[k] = s % PROV_COLORS.length;
    }
    return _provIdx[k];
  }
  function provCls(p) { return 'mp' + provIdx(p); }
  function provColor(p) { return PROV_COLORS[provIdx(p)]; }
  function provShort(p) { var k = String(p || ''); return PROV_SHORT[k] || k || '\u2014'; }

  var PROV_ALIAS = {
    '友邦信託': 'aia 友邦',
    '銀聯信託': 'bct 銀聯 bankcommunications',
    'BCT 銀聯信託': 'bct 銀聯信託 銀聯 bcthk bankcommunications',
    '交通': 'bank of communications 交通銀行',
    '東亞': 'bea 東亞銀行',
    '中銀保誠': 'boc-prudential 中銀保誠',
    '中國人壽': 'chinalife 中國人壽',
    'HSBC': 'hsbc 匯豐 滙豐 汇丰',
    '宏利': 'manulife 宏利',
    '萬通': 'yuet loong 萬通',
    '渣打信托': 'standard chartered 渣打',
    '永明': 'sunlife 永明'
  };
  /* ── 目前只顯示 3 間受託人（宏利 / 永明 / BCT）── */
  var PROV_ALLOW = ['宏利', '永明', 'BCT'];
  function inScope(p) {
    var s = String(p || '');
    for (var i = 0; i < PROV_ALLOW.length; i++) {
      if (s.indexOf(PROV_ALLOW[i]) >= 0) return true;
    }
    return false;
  }
  var PROV_SHORT = {
    '宏利 Manulife': '宏利',
    '永明 Sun Life': '永明',
    'BCT 銀聯信託': 'BCT'
  };
  function provAlias(p) { return PROV_ALIAS[String(p || '')] || ''; }
  function normCls(ac) { return String(ac || '').replace(/\u57fa\u91d1$/, ''); }
  function riskCls(r) { return r ? 'mfr-' + Math.max(1, Math.min(7, Math.round(r))) : 'mfr-na'; }
  function shortName(f) {
    var n = String(f.name || '');
    /* 去掉「宏利MPF」「永明彩虹」呢類前綴 */
    return n.replace(/^\s*BCT\s+/, '')
            .replace(/^\s*[\u5b8f\u5229\u6c38\u660e]?\s*(MPF|\u5f37\u7a4d\u91d1|\u5f69\u8679)?\s*/, '')
            .replace(/^\s*[\u5b8f\u5229\u6c38\u660e]\s*/, '') || n;
  }

  /* ── 每月 NAV → 技術物件（畀冇每日數據嘅 393 隻用）────────────── */
  var MONTH_TAGS = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'];
  function monthTech(nav_months) {
    if (!nav_months || !nav_months.length) return null;
    var c = [], t = [], ok = true, i;
    for (i = 0; i < nav_months.length; i++) {
      var p = nav_months[i][1];
      if (p == null || !isFinite(p)) { ok = false; break; }
      c.push(Number(p));
      t.push(String(nav_months[i][0] || ''));
    }
    if (!ok || c.length < 3) return null;
    var n = c.length;
    function sma(a, k) {
      var out = [], s = 0;
      for (var q = 0; q < a.length; q++) {
        s += a[q];
        if (q >= k) s -= a[q - k];
        out.push(q >= k - 1 ? s / k : null);
      }
      return out;
    }
    var s3 = sma(c, 3), s6 = sma(c, 6), s12 = sma(c, Math.min(12, n));
    function emaArr(a, k) {
      var al = 2 / (k + 1), v = null, out = [];
      for (var q = 0; q < a.length; q++) {
        v = v == null ? a[q] : al * a[q] + (1 - al) * v;
        out.push(v);
      }
      return out;
    }
    var f1 = n >= 9 ? 6 : 3, f2 = n >= 9 ? 12 : 6;
    var ef = emaArr(c, f1), es = emaArr(c, f2);
    var macd = [], sg = [], mh = [], prev = null;
    for (i = 0; i < n; i++) {
      var m = ef[i] - es[i];
      macd.push(m);
      prev = prev == null ? m : 0.6 * m + 0.4 * prev;
      sg.push(prev);
      mh.push(m - prev);
    }
    /* 月度波幅（年化）用月回報標準差 */
    var rs = [];
    for (i = 1; i < n; i++) rs.push(c[i] / c[i - 1] - 1);
    var mu = rs.reduce(function (s, x) { return s + x; }, 0) / rs.length;
    var sd = Math.sqrt(rs.reduce(function (s, x) { return s + (x - mu) * (x - mu); }, 0) / Math.max(1, rs.length - 1));
    var vol = sd * Math.sqrt(12) * 100;
    var dma6 = s6.length && s6[n - 1] ? (c[n - 1] / s6[n - 1] - 1) * 100 : null;
    var hi = -Infinity, hiI = 0;
    for (i = 0; i < n; i++) if (c[i] > hi) { hi = c[i]; hiI = i; }
    var from_hi = (c[n - 1] / hi - 1) * 100;
    var r12 = n >= 13 ? (c[n - 1] / c[n - 13] - 1) * 100 : null;
    var r6 = n >= 7 ? (c[n - 1] / c[n - 7] - 1) * 100 : null;
    var r3 = n >= 4 ? (c[n - 1] / c[n - 4] - 1) * 100 : null;
    var mchg = n >= 2 ? (c[n - 1] / c[n - 2] - 1) * 100 : null;
    var cal = {};
    return {
      monthly: true, c: c, t: t, s20: s3, s50: s6, s200: s12,
      m: macd, sg: sg, mh: mh, n: n,
      vol: vol, dma50: dma6, ds: n - 1 - hiI,
      hi250: hi, from_hi: from_hi,
      r12: r12, r6: r6, r3: r3, mchg: mchg,
      stop: null, t1: null, t2: null, rr: null,
      score: null, grade: null, sigs: [], flags: [],
      prof: null
    };
  }
  function techOf(f) {
    if (T(f)) return T(f);
    return monthTech(f && f.nav_months);
  }

  /* ── 排序 ─────────────────────────────────────────────────── */
  /* 積金局最新一個完整年度（資料入面最大嘅年份） */
  var LASTY = (function () {
    var y = '';
    ((MD && MD.funds) || []).forEach(function (f) {
      Object.keys(f.calendar_returns || {}).forEach(function (k) { if (/^\d{4}$/.test(k) && k > y) y = k; });
    });
    return y || '2025';
  })();
  function calLast(f) { return (f.calendar_returns || {})[LASTY]; }
  function calAvg(f) {
    var c = f.calendar_returns || {}, ks = Object.keys(c), i, s = 0, n = 0;
    for (i = 0; i < ks.length; i++) if (c[ks[i]] != null && isFinite(c[ks[i]])) { s += c[ks[i]]; n++; }
    return n ? s / n : null;
  }
  var SORTS = {
    y25: { lbl: LASTY + ' 年回報 高→低', dir: -1, get: calLast },
    avg: { lbl: '\u6b77\u5e74\u5e73\u5747 \u9ad8\u2192\u4f4e', dir: -1, get: calAvg },
    risk: { lbl: '風險級別 低→高', dir: 1, get: function (f) { return f.risk_level == null ? null : +f.risk_level; } },
    fer: { lbl: '\u958b\u652f\u6bd4\u7387 \u4f4e\u2192\u9ad8', dir: 1, get: function (f) { return f.fer == null ? 1e9 : f.fer; } },
    size: { lbl: '\u57fa\u91d1\u898f\u6a21 \u5927\u2192\u5c0f', dir: -1, get: function (f) { return f.size_mhkd == null ? null : f.size_mhkd; } },
    nav: { lbl: '\u6700\u65b0 NAV \u9ad8\u2192\u4f4e', dir: -1, get: function (f) { return f.nav == null ? null : f.nav; } },
    chg: { lbl: '\u4e00\u65e5\u8b8a\u5e45 \u9ad8\u2192\u4f4e', dir: -1, get: function (f) { return f.change_pct == null ? null : f.change_pct; } },
    score: { lbl: '\u8a55\u5206 \u9ad8\u2192\u4f4e', dir: -1, get: function (f) { var t = T(f); return t ? t.score : null; } },
    name: { lbl: '\u540d\u7a31 A\u2192Z', dir: 1, get: function (f) { return String(f.name || ''); }, str: true }
  };

  /* MPF 分數分佈同股票唔同（好多債券／貨幣基金，中位只 41 分），
     所以「精選 15」= 全部基金評分最高 15 隻；「優質」跟美股同一條規則 */
  function tierPool(kind) {
    var all = ((MD && MD.funds) || []).filter(function (f) {
      var t = T(f); return inScope(f.provider) && t && !t.monthly && t.score != null;
    }).sort(function (a, b) { return (T(b).score || 0) - (T(a).score || 0); });
    if (kind === 'premium') return all.filter(function (f) { return mpfWorth(f) && mpfPremium(f); });
    if (kind === 'top15') return all.slice(0, 15);
    return null;
  }
  function tierKeep() { return (!S.tier || S.tier === 'all') ? null : tierPool(S.tier); }
  function rows() {
    var list = (MD && MD.funds) || [], i0;
    for (i0 = 0; i0 < list.length; i0++) list[i0]._i = i0;
    var keep = tierKeep();
    if (keep) { var kl = keep; list = list.filter(function (f) { return kl.indexOf(f) >= 0; }); }
    return list.filter(function (f) {
      if (!inScope(f.provider)) return false;
      if (S.prov !== 'all' && String(f.provider) !== S.prov) return false;
      if (S.cls !== 'all' && normCls(f.asset) !== S.cls) return false;
      if (S.q) {
        var s = (f.name + ' ' + (f.code || '') + ' ' + (f.asset_class_full || '') + ' ' +
                 (f.asset || '') + ' ' + (f.scheme || '') + ' ' + (f.provider || '') + ' ' + provAlias(f.provider)).toLowerCase();
        if (s.indexOf(S.q.toLowerCase()) < 0) return false;
      }
      return true;
    }).sort(function (a, b) {
      var sd = SORTS[S.sort] || SORTS.y25;
      var A = sd.get(a), B = sd.get(b);
      if (sd.str) return sd.dir * String(A || '').localeCompare(String(B || ''), 'zh-Hant-HK');
      if (A == null && B == null) return 0;
      if (A == null) return 1;
      if (B == null) return -1;
      return sd.dir * (A - B);
    });
  }

  /* ── NAV 圖（同 Finviz 圖共用座標）──────────────────────────── */
  function navPanel(t, f, H) {
    H = H || 219;
    if (!t || !t.c || t.c.length < 2) return '';
    var W = 466, X0 = 33, n = t.c.length;
    var DX = t.monthly ? Math.max(6, (W - X0 - 34) / Math.max(1, n - 1)) : 5;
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

    g += '<rect x="0" y="0" width="' + W + '" height="' + H + '" fill="#ffffff"/>';

    for (i = 0; i <= 4; i++) {
      var pv = hi - (hi - lo) * (i / 4);
      var gy = Y(pv);
      g += '<line x1="' + X(0).toFixed(1) + '" y1="' + gy.toFixed(1) + '" x2="435" y2="' + gy.toFixed(1) +
           '" stroke="#e3e7ec" stroke-width="0.8"/>';
      g += '<text x="438" y="' + (gy + 2.6).toFixed(1) + '" font-size="7.5" fill="#9aa0a8" ' +
           'font-family="-apple-system,PingFang HK,sans-serif">' + navFmt(pv) + '</text>';
    }

    /* 月界垂直格線 + 底部月份 */
    var seg = [], seen = '';
    for (i = 0; i < n; i++) {
      var mraw = String(tt[i] || '');
      var mm = /^[a-z]{3}_/i.test(mraw) ? mraw.slice(0, 3) : mraw.slice(0, 2);
      if (mm !== seen) { seg.push([i, mm]); seen = mm; }
    }
    var MN = { '01': 'Jan', '02': 'Feb', '03': 'Mar', '04': 'Apr', '05': 'May', '06': 'Jun',
               '07': 'Jul', '08': 'Aug', '09': 'Sep', '10': 'Oct', '11': 'Nov', '12': 'Dec' };
    var MG = { jan: 'Jan', feb: 'Feb', mar: 'Mar', apr: 'Apr', may: 'May', jun: 'Jun',
               jul: 'Jul', aug: 'Aug', sep: 'Sep', oct: 'Oct', nov: 'Nov', dec: 'Dec' };
    for (i = 1; i < seg.length; i++) {
      var lbl = MG[seg[i][1]] || MN[seg[i][1]] || '';
      var gx = X(seg[i][0]);
      g += '<line x1="' + gx.toFixed(1) + '" y1="' + (padT - 4) + '" x2="' + gx.toFixed(1) + '" y2="' + (H - padB + 2) +
           '" stroke="#dfe4ea" stroke-width="0.8" stroke-dasharray="2 3"/>';
      g += '<text x="' + gx.toFixed(1) + '" y="' + (H - 4) + '" font-size="8.5" text-anchor="middle" ' +
           'fill="#9aa3ad" font-family="-apple-system,PingFang HK,sans-serif">' + lbl + '</text>';
    }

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

    var last = null;
    for (i = n - 1; i >= 0; i--) if (c[i] != null) { last = i; break; }
    if (last != null) {
      var ly = Y(c[last]);
      g += '<circle cx="' + X(last).toFixed(1) + '" cy="' + ly.toFixed(1) + '" r="2.2" fill="#2f6fed"/>';
      g += '<rect x="436" y="' + (ly - 6).toFixed(1) + '" width="30" height="12" fill="#fff200"/>';
      g += '<text x="451" y="' + (ly + 2.4).toFixed(1) + '" font-size="7.2" font-weight="700" text-anchor="middle" ' +
           'fill="#1a1a1a" font-family="-apple-system,PingFang HK,sans-serif">' + navFmt(c[last]) + '</text>';
    }

    var code = String(f.code || ''), cfs = 15, cdStr = code;
    if (code.length > 9) cfs = 11.5; else if (code.length > 7) cfs = 13;
    g += '<text x="4" y="16" font-size="' + cfs + '" font-weight="800" fill="#808080" ' +
         'font-family="-apple-system,PingFang HK,sans-serif" letter-spacing="-.3">' +
         esc(cdStr.slice(0, 14)) + '</text>';
    var dt = tt.length ? String(tt[tt.length - 1]) : '';
    if (t.monthly && /^[a-z]{3}_\d{2}$/i.test(dt)) {
      dt = (MG[dt.slice(0, 3)] || dt.slice(0, 3)) + ' 20' + dt.slice(4);
    }
    var cw = 0, ck = cfs / 15;
    for (i = 0; i < cdStr.length; i++) cw += (/[A-Z]/.test(cdStr[i]) ? 10.6 : /[0-9]/.test(cdStr[i]) ? 8.8 : 5.4) * ck;
    g += '<text x="' + (6 + cw + 5).toFixed(1) + '" y="15" font-size="8.5" fill="#9aa3ad" ' +
         'font-family="-apple-system,PingFang HK,sans-serif">' + esc(dt) + '</text>';
    if (f.change_pct != null) {
      g += '<text x="432" y="15" font-size="10.5" font-weight="700" text-anchor="end" ' +
           'fill="' + (f.change_pct >= 0 ? '#009600' : '#d81e2b') + '" ' +
           'font-family="-apple-system,PingFang HK,sans-serif">' + pctTxt(f.change_pct, 2) + '</text>';
    }

    function leg(y, label, val, color) {
      return '<text x="5" y="' + y + '" font-size="7.6" font-weight="700" fill="' + color + '" ' +
             'font-family="-apple-system,PingFang HK,sans-serif">' + label +
             (val == null ? '' : ' \u00b7 ' + navFmt(val)) + '</text>';
    }
    g += leg(28, t.monthly ? 'SMA 3' : 'SMA 20', s20.length ? s20[n - 1] : null, '#d968c2');
    g += leg(38, t.monthly ? 'SMA 6' : 'SMA 50', s50.length ? s50[n - 1] : null, '#f08c3c');
    g += leg(48, t.monthly ? 'SMA 12' : 'SMA 200', s200.length ? s200[n - 1] : null, '#c9a94a');

    return '<svg class="mfn-svg" viewBox="0 0 ' + W + ' ' + H + '" preserveAspectRatio="xMidYMid meet" ' +
           'style="display:block;width:100%;height:auto">' + g + '</svg>';
  }

  /* ── MACD 面板 ─────────────────────────────────────────────── */
  function macdBlock(t, H) {
    if (typeof macdPanel !== 'function') return '';
    var dxm = t.monthly ? Math.max(6, (466 - 33 - 34) / Math.max(1, (t.c ? t.c.length : 12) - 1)) : 5;
    var svg = macdPanel(t.m, t.sg, t.mh, t.t, H || 88, dxm);
    if (!svg) return '';
    return '<div class="fvmw">' +
      '<div class="fvml"><span><i class="m"></i>MACD</span>' +
      '<span><i class="s"></i>Signal</span><span><i class="h"></i>Histogram</span>' +
      '<span style="margin-left:auto">' + (t.monthly ? '(6,12,3)' : '(12,26,9)') +
      ' \u00b7 ' + (t.monthly ? '\u6700\u5f8c ' + t.n + ' \u6708' : '\u6700\u5f8c 80 \u65e5') + '</span></div>' +
      svg + '</div>';
  }

  /* ── 頂底面板（每日數據先至有）─────────────────────────────── */
  /* ── 龍頭之神（動能強弱 + 訊號）───────────────────────────── */
  /* 公式來源：用家提供（通達信/富途）；MPF 冇 OHLC，全部以「收盤 NAV」代入 */
  function _llv(a, k, i) { var s = Infinity, j; for (j = Math.max(0, i - k + 1); j <= i; j++) if (a[j] < s) s = a[j]; return s; }
  function _hhv(a, k, i) { var s = -Infinity, j; for (j = Math.max(0, i - k + 1); j <= i; j++) if (a[j] > s) s = a[j]; return s; }
  function _ma(a, k, i) { if (i < k - 1) return null; var s = 0, j; for (j = i - k + 1; j <= i; j++) s += a[j]; return s / k; }
  function _smaArr(a, k, m) {
    var r = [], prev = null, i, j;
    for (i = 0; i < a.length; i++) {
      if (i < k - 1) { r.push(null); continue; }
      if (prev == null) { var s = 0; for (j = i - k + 1; j <= i; j++) s += a[j]; prev = s / k; r.push(prev); }
      else { prev = (m * a[i] + (k - m) * prev) / k; r.push(prev); }
    }
    return r;
  }
  function _emaArr(a, k) {
    var r = [], e = null, f = 2 / (k + 1);
    for (var i = 0; i < a.length; i++) { e = (e == null) ? a[i] : a[i] * f + e * (1 - f); r.push(e); }
    return r;
  }
  function _crossUp(a, b, i) { return i > 0 && a[i - 1] != null && a[i] != null && a[i - 1] <= b && a[i] > b; }
  function dragonBlock(t, f, compact) {
    if (!t || t.cash_like || !t.c || t.c.length < 30) return '';
    var C = t.c, TT = t.t || [], n = C.length, i, j;
    var varSim = [], var1 = [], var2 = [], ma5 = [], rsv5 = [], v4 = [], v13 = [], v14 = [], sig = [];
    for (i = 0; i < n; i++) {
      var lo = _llv(C, 30, i), hi = _hhv(C, 30, i), sp = (hi - lo) || 1e-9;
      varSim.push((C[i] - lo) / sp);
      var1.push(_ma(varSim.map(function (v, q) { return v * 100 * C[q]; }), 3, i));
    }
    for (i = 0; i < n; i++) var2.push(var1[i] != null && var1[i] > 10 ? var1[i] / 2 : 0);
    for (i = 0; i < n; i++) ma5.push(_ma(var2, 5, i));
    /* 下面 v4/v13/v14 只用來計「龍頭之神訊號」，唔再畫出嚟 */
    for (i = 0; i < n; i++) {
      var lo5 = _llv(C, 5, i), hi5 = _hhv(C, 5, i), sp5 = (hi5 - lo5) || 1e-9;
      rsv5.push((C[i] - lo5) / sp5 * 100);
    }
    var s1 = _smaArr(rsv5, 5, 1), s2 = _smaArr(s1.map(function (v) { return v == null ? 0 : v; }), 3, 1);
    for (i = 0; i < n; i++) v4.push(s1[i] == null ? null : 4 * s1[i] - 3 * (s2[i] || 0));
    var lo21 = _emaArr(C.map(function (v, q) { return (v - _llv(C, 21, q)) / (((_hhv(C, 21, q)) - _llv(C, 21, q)) || 1e-9) * 100; }), 5);
    var mid21 = _emaArr(C.map(function (v, q) { return (v - _llv(C, 21, q)) / (((_hhv(C, 21, q)) - _llv(C, 21, q)) || 1e-9) * 50; }), 13);
    for (i = 0; i < n; i++) { v13.push(lo21[i]); v14.push(mid21[i]); }
    /* 訊號：VAR9（VAR4 上穿 8 兼升市）/ VAR15（VAR13 上穿 VAR14）/ VAR17（原公式：升>5%） */
    var lastSig = -999;
    for (i = 0; i < n; i++) {
      var v9 = _crossUp(v4, 8, i) && i > 0 && C[i] > C[i - 1];
      var v15 = _crossUp(v13, v14[i] == null ? 0 : v14[i], i);
      var v17 = i > 0 && C[i] / C[i - 1] > 1.05 && C[i] >= C[i - 1];
      var hit = false;
      if (v9 || v15 || v17) { if ((i - lastSig) > 20 || lastSig < 0) { hit = true; lastSig = i; } }
      sig.push(hit ? 1 : 0);
    }
    var mx = 0;
    for (j = 0; j < n; j++) { if (var2[j] > mx) mx = var2[j]; if (ma5[j] != null && ma5[j] > mx) mx = ma5[j]; }
    if (!(mx > 0)) mx = 1;
    var W = 466, X0 = 33, H1 = 64, Y2 = H1 + 8;
    var dxc = (W - X0 - 34) / Math.max(1, n - 1);
    var base1 = Y2 - 6;
    var h = '<svg viewBox="0 0 466 ' + (Y2 + 6) + '" style="width:100%;display:block" xmlns="http://www.w3.org/2000/svg">';
    h += '<line x1="' + X0 + '" y1="' + base1 + '" x2="' + (W - 34) + '" y2="' + base1 + '" stroke="rgba(148,163,184,.35)" stroke-width="1"/>';
    for (j = 0; j < n; j++) {
      var x = X0 + dxc * j, hgt = var2[j] / mx * (H1 - 8);
      if (hgt > 0) h += '<rect x="' + (x - 2.2).toFixed(1) + '" y="' + (base1 - hgt).toFixed(1) + '" width="4.4" height="' + hgt.toFixed(1) + '" fill="#ef4444" opacity=".75"/>';
      if (sig[j]) h += '<path d="M' + x.toFixed(1) + ' ' + (base1 - hgt - 12).toFixed(1) + ' l4 6 l-4 6 l-4 -6 z" fill="#facc15"/>';
    }
    var p = [];
    for (j = 0; j < n; j++) { if (ma5[j] != null) p.push((p.length ? 'L' : 'M') + (X0 + dxc * j).toFixed(1) + ' ' + (base1 - ma5[j] / mx * (H1 - 8)).toFixed(1)); }
    if (p.length) h += '<path d="' + p.join('') + '" fill="none" stroke="#fbbf24" stroke-width="1.8"/>';
    h += '<text x="4" y="' + (base1 - (H1 - 8) + 7) + '" fill="#94a3b8" font-size="9">' + mx.toFixed(0) + '</text>';
    h += '<text x="4" y="' + (base1 + 10) + '" fill="#64748b" font-size="9">0</text>';
    h += '</svg>';
    var sigDates = [];
    for (j = 0; j < n; j++) if (sig[j]) sigDates.push(TT[j] || '');
    var cur2 = var2[n - 1], curMa = ma5[n - 1];
    return '<div class="fvmw tbmw" style="margin-top:6px">' +
      '<div class="fvml"><span><i style="background:#ef4444"></i>動能強弱</span>' +
      '<span style="opacity:.7">龍頭之神</span>' +
      '<span><i style="background:#fbbf24"></i>動能均線(5)</span>' +
      '<span style="margin-left:auto;font-weight:800">今:' + (cur2 || 0).toFixed(1) + ' · 均線 ' + (curMa == null ? '—' : curMa.toFixed(1)) + '</span></div>' +
      h +
      (compact ? '' : '<div style="font-size:10px;color:var(--faint);padding:2px 4px 0">龍頭之神訊號：' +
        (sigDates.length ? sigDates.slice(-6).join('、') : '近 80 日無') + '</div>') + '</div>';
  }

  function tdxBlock(t, H) {
    if (t.monthly || t.cash_like || typeof tdxPanel !== 'function') return '';
    var cur = t.tb && t.tb.length ? t.tb[t.tb.length - 1] : null;
    /* 面板係白底 → 用深色字 */
    var col = cur == null ? '#64748b' : cur >= 90 ? '#dc2626' : cur >= 70 ? '#b45309' :
              cur <= 20 ? '#0369a1' : cur <= 40 ? '#4d7c0f' : '#15803d';
    var lbl = cur == null ? '\u2014' : cur >= 90 ? '\u8d85\u8cb7' :
              cur <= 20 ? '超賣' : cur <= 40 ? '低位' : '中性';
    var svg = tdxPanel({ tb: t.tb, tb_yjd: t.tb_yjd, tb_tr: t.tb_tr, tb_top: t.tb_top, tb_t: t.t }, H || 96);
    if (!svg) return '';
    return '<div class="fvmw tbmw">' +
      '<div class="fvml"><span style="color:#15803d"><i style="background:#22c55e"></i>\u9802\u5e95</span>' +
      '<span style="opacity:.55"><i style="background:#e2e8f0"></i>YJD</span>' +
      '<span style="opacity:.55"><i style="background:#fbbf24"></i>\u8da8\u52e2</span>' +
      '<span style="opacity:.55"><i style="background:#a855f7"></i>\u9802\u90e8</span>' +
      '<span style="margin-left:auto;color:' + col + ';font-weight:800">' +
        (cur == null ? '\u2014' : cur.toFixed(1)) + ' <span style="opacity:.7">' + lbl + '</span></span></div>' +
      svg + '</div>';
  }

  /* ── 指標格 ───────────────────────────────────────────────── */
  function metrics(t, f) {
    var h = '<div class="metrics">';
    var vol = t.vol, vc = '#4ade80', vl = '\u4f4e\u6ce2\u5e45';
    if (vol != null) {
      if (vol > 20) { vc = '#ef4444'; vl = '\u6975\u9ad8\u6ce2\u5e45'; }
      else if (vol > 12) { vc = '#f59e0b'; vl = '\u9ad8\u6ce2\u5e45'; }
      else if (vol > 6) { vc = '#a3e635'; vl = '\u4e2d\u6ce2\u5e45'; }
    }
    h += '<div class="met"><div class="met-k">A. \u6ce2\u5e45</div>' +
      '<div class="met-v" style="color:' + vc + '">' + vl + '</div>' +
      '<div class="met-s">\u5e74\u6ce2\u5e45 ' + (vol == null ? '\u2014' : num(vol, 1) + '%') + '</div></div>';

    var d5 = t.dma50;
    var tmC = '#4ade80', tmL = '\u597d';
    if (d5 != null) {
      if (d5 >= 8) { tmC = '#ef4444'; tmL = '\u904e\u71b1'; }
      else if (d5 >= 4) { tmC = '#f59e0b'; tmL = '\u504f\u9ad8'; }
      else if (d5 <= -8) { tmC = '#7dd3fc'; tmL = '\u8d85\u8dcc'; }
      else if (d5 <= -4) { tmC = '#a3e635'; tmL = '\u504f\u4f4e'; }
    }
    if (t.cash_like) {
      ['B. 時機', 'C. 新鮮度', 'D. 止蝕'].forEach(function (k) {
        h += '<div class="met"><div class="met-k">' + k + '</div>' +
          '<div class="met-v" style="color:var(--faint)">—</div><div class="met-s">現金類不適用</div></div>';
      });
      return h + '</div>';
    }
    h += '<div class="met"><div class="met-k">B. 時機</div>' +
      '<div class="met-v" style="color:' + tmC + '">' + tmL + '</div>' +
      '<div class="met-s">\u8dddMA' + (t.monthly ? '6' : '50') + ' ' + (d5 == null ? '\u2014' : pctTxt(d5)) + '</div></div>';

    var ds = t.ds, fSub;
    if (t.monthly) {
      var fC2 = ds == null ? 'var(--faint)' : ds <= 2 ? '#4ade80' : ds <= 5 ? '#a3e635' : '#fbbf24';
      fSub = ds == null ? '\u2014' : ds === 0 ? '\u4eca\u6708\u65b0\u9ad8' :
             ds <= 2 ? '\u8fd1\u6708\u65b0\u9ad8' : ds + ' \u6708\u524d\u898b\u9ad8';
      h += '<div class="met"><div class="met-k">C. \u65b0\u9bae\u5ea6</div>' +
        '<div class="met-v" style="color:' + fC2 + '">' + (ds == null ? '\u2014' : ds + '\u6708') + '</div>' +
        '<div class="met-s">' + fSub + '</div></div>';
    } else {
      var fC = ds == null ? 'var(--faint)' : ds <= 2 ? '#4ade80' : ds <= 5 ? '#86efac' :
               ds <= 10 ? '#a3e635' : ds <= 25 ? '#fbbf24' : '#f87171';
      fSub = ds == null ? '\u2014' : ds === 0 ? '\u4eca\u65e5\u7834\u9802' :
             ds <= 2 ? '\u525b\u7834\u9802' : ds <= 10 ? '\u4ef2\u65b0\u9bae' :
             ds <= 25 ? '\u958b\u59cb\u820a' : '\u5df2\u8001\u5316';
      h += '<div class="met"><div class="met-k">C. \u65b0\u9bae\u5ea6</div>' +
        '<div class="met-v" style="color:' + fC + '">' + (ds == null ? '\u2014' : ds + '\u65e5') + '</div>' +
        '<div class="met-s">' + fSub + '</div></div>';
    }

    if (t.monthly) {
      h += '<div class="met"><div class="met-k">D. 月升跌</div>' +
        '<div class="met-v" style="color:' + (t.mchg == null ? 'var(--faint)' : t.mchg >= 0 ? '#4ade80' : '#f87171') + '">' +
        (t.mchg == null ? '\u2014' : pctTxt(t.mchg)) + '</div>' +
        '<div class="met-s">較上月 NAV</div></div>';
    } else {
      var stop = t.stop, navv = f.nav;
      h += '<div class="met"><div class="met-k">D. \u6b62\u8755</div>' +
        '<div class="met-v" style="color:#f87171">' + (stop == null ? '\u2014' : navFmt(stop)) + '</div>' +
        '<div class="met-s">' + (stop && navv ? '\u8755 ' + pctTxt((stop / navv - 1) * 100) : '\u2014') + '</div></div>';
    }
    h += '</div>';
    return h;
  }

  /* ── 止蝕 → 目標 bar ──────────────────────────────────────── */
  function tgtBar(t, f) {
    var nav = f.nav, stop = t.stop, t1 = t.t1, t2 = t.t2;
    if (!(stop && t1 && t2 && stop < nav && t2 > nav)) return '';
    var lo = stop, hi = t2, sp = hi - lo;
    if (!(sp > 0)) return '';
    var pP = (nav - lo) / sp * 100, p1 = (t1 - lo) / sp * 100;
    return '<div class="tgt"><div class="tgt-tr">' +
      '<span style="color:#f87171"><svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" style="vertical-align:-1px"><circle cx="12" cy="12" r="9"/><path d="M6 6l12 12"/></svg> \u6b62\u8755 ' + navFmt(stop) +
        ' <span style="opacity:.8">(' + pctTxt((stop / nav - 1) * 100) + ')</span></span>' +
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

  /* ── NAV 分布 ─────────────────────────────────────────────── */
  function profPanel(t, f) {
    if (t.cash_like) return '';
    var pf = t.prof;
    if (t.monthly) {
      /* 月度版：將 12 個月 NAV 分成 5 個區間做分布 */
      var c = t.c;
      if (!c || c.length < 3) return '';
      var lo = Math.min.apply(null, c), hi = Math.max.apply(null, c);
      var span = (hi - lo) || 1, B = 5, cnt = [], i;
      for (i = 0; i < B; i++) cnt.push(0);
      for (i = 0; i < c.length; i++) {
        var b = Math.min(B - 1, Math.floor((c[i] - lo) / span * B));
        cnt[b]++;
      }
      var vp = [];
      for (i = 0; i < B; i++) vp.push([lo + span * i / B, lo + span * (i + 1) / B, cnt[i] / c.length * 100]);
      var nav = f.nav;
      var mx = Math.max.apply(null, cnt) || 1;
      var above = 0;
      for (i = 0; i < B; i++) if (vp[i][0] > nav) above += cnt[i];
      var trapped = above / c.length * 100;
      var bcls = trapped >= 60 ? 'bad' : trapped >= 35 ? 'mid' : 'good';
      var h = '<div class="vp"><div class="vp-hd">' +
        '<span class="vp-t">NAV \u5206\u5e03 \u00b7 \u6700\u5f8c 12 \u6708</span>' +
        '<span class="vp-badge ' + bcls + '">' + num(trapped, 0) + '% 高位蟹貨</span></div>';
      h += '<div class="vp-rows">';
      for (i = B - 1; i >= 0; i--) {
        var w = (cnt[i] / mx * 100).toFixed(1);
        var mid = (vp[i][0] + vp[i][1]) / 2;
        var cls = mid > nav ? 'trap' : mid < nav ? 'prof' : 'thin';
        h += '<div class="vp-r" title="' + navFmt(vp[i][0]) + '\u2013' + navFmt(vp[i][1]) + ' \u00b7 ' + num(cnt[i] / c.length * 100, 1) + '%">' +
          '<span class="vp-p">' + navFmt(mid) + '</span>' +
          '<span class="vp-bw"><span class="vp-b ' + cls + '" style="width:' + w + '%"></span></span></div>';
      }
      h += '</div><div class="vp-ft">' +
        '<span>\u5e73\u5747 NAV <b>' + navFmt(c.reduce(function (s, x) { return s + x; }, 0) / c.length) + '</b></span>' +
        '<span>\u6700\u9ad8 <b>' + navFmt(hi) + '</b></span>' +
        '<span>\u6700\u4f4e <b>' + navFmt(lo) + '</b></span></div>';
      h += '<div class="vp-sum">' + (trapped >= 50 ? '多數月份 NAV 高過現價 — 現價喺近一年偏低位' : '現價高過大部分月份 — 喺近一年偏高位') + '</div>';
      h += '</div>';
      return h;
    }
    if (!pf || !pf.vp || !pf.vp.length) return '';
    var vp2 = pf.vp, price = f.nav;
    var MOB = window.innerWidth <= 560;
    if (MOB && vp2.length > 12) {
      var m12 = [];
      for (var b = 0; b < vp2.length; b += 2) {
        var a2 = vp2[b], z2 = vp2[b + 1] || vp2[b];
        m12.push([a2[0], z2[1], a2[2] + (z2[2] || 0)]);
      }
      vp2 = m12;
    }
    var mx2 = 0, i2;
    for (i2 = 0; i2 < vp2.length; i2++) if (vp2[i2][2] > mx2) mx2 = vp2[i2][2];
    if (mx2 <= 0) return '';
    var ci = -1;
    for (i2 = 0; i2 < vp2.length; i2++) { if (price >= vp2[i2][0] && price <= vp2[i2][1]) { ci = i2; break; } }
    if (ci < 0) ci = price < vp2[0][0] ? 0 : vp2.length - 1;

    var bcls2, blbl;
    if (pf.trapped >= 60) { bcls2 = 'bad'; blbl = num(pf.trapped, 0) + '% 高位蟹貨'; }
    else if (pf.trapped >= 35) { bcls2 = 'mid'; blbl = num(pf.trapped, 0) + '% 高位蟹貨'; }
    else { bcls2 = 'good'; blbl = num(pf.trapped, 0) + '% 高位蟹貨'; }

    var h2 = '<div class="vp"><div class="vp-hd">' +
      '<span class="vp-t">NAV \u5206\u5e03 \u00b7 250 \u65e5</span>' +
      '<span class="vp-badge ' + bcls2 + '">' + blbl + '</span></div>';
    h2 += '<div class="vp-rows">';
    for (i2 = vp2.length - 1; i2 >= 0; i2--) {
      var lo2 = vp2[i2][0], hi2 = vp2[i2][1], v = vp2[i2][2];
      var w2 = (v / mx2 * 100).toFixed(1);
      var isPoc = Math.abs(lo2 - pf.poc) < 1e-6 || (pf.poc >= lo2 && pf.poc <= hi2);
      var mid2 = (lo2 + hi2) / 2;
      var cls2 = isPoc ? 'poc' : (mid2 > price ? 'trap' : (mid2 < price ? 'prof' : 'thin'));
      h2 += '<div class="vp-r' + (i2 === ci ? ' cur' : '') + '" title="' + navFmt(lo2) + '\u2013' + navFmt(hi2) + ' \u00b7 ' + num(v, 1) + '%">' +
        '<span class="vp-p">' + navFmt(mid2) + '</span>' +
        '<span class="vp-bw"><span class="vp-b ' + cls2 + '" style="width:' + w2 + '%"></span>' +
        (i2 === ci ? '<span class="vp-now" style="left:' + Math.min(98, Math.max(0, (price - lo2) / (hi2 - lo2 || 1) * 100)).toFixed(0) + '%"></span>' : '') +
        '</span></div>';
    }
    h2 += '</div>';
    h2 += '<div class="vp-ft">' +
      '<span>\u5e73\u5747 NAV <b>' + navFmt(pf.ac) + '</b> (' + (pf.ac_dist == null ? '\u2014' : pctTxt(pf.ac_dist)) + ')</span>' +
      '<span>POC <b>' + navFmt(pf.poc) + '</b></span>' +
      '<span>\u96c6\u4e2d\u5ea6 <b>' + num(pf.conc * 100, 0) + '</b></span></div>';
    h2 += '<div class="vp-sum">' + esc(pf.label) + '</div>';
    h2 += '</div>';
    return h2;
  }

  /* ── 訊號清單 ─────────────────────────────────────────────── */
  function sigList(t) {
    var ss = t.cash_like ? [] : (t.sigs || []);
    if (!ss.length) return '';
    var h = '<div class="patl" data-pc="' + ss.length + '">' +
      '<div class="patl-hd"><span class="patl-arw">\u25b6</span>' +
      '\u8a0a\u865f\u6e05\u55ae (' + ss.length + ')</div><div class="patl-body">';
    for (var i = 0; i < ss.length; i++) {
      h += '<span class="ptag g-' + esc(ss[i][1] || 'ma') + '">' + esc(ss[i][0]) + '</span>';
    }
    return h + '</div></div>';
  }

  /* ── 警告旗 ───────────────────────────────────────────────── */
  function flagsRow(t) {
    var h = '<div class="flags">';
    var v = t.vol;
    var vc = v == null ? 'var(--faint)' : v >= 24 ? 'var(--c-hot)' : v >= 16 ? 'var(--c-orange)' : v >= 6 ? 'var(--c-lime)' : 'var(--c-good)';
    h += '<span class="fl" style="background:rgba(255,255,255,.06);color:' + vc + '">\u5e74\u6ce2\u5e45 ' +
         (v == null ? '\u2014' : num(v, 1) + '%') + '</span>';
    if (t.rsi != null && !t.cash_like) {
      h += '<span class="fl" style="background:rgba(255,255,255,.06);color:' +
           (t.rsi >= 85 ? 'var(--c-bad2)' : t.rsi >= 72 ? 'var(--c-warn2)' : t.rsi <= 30 ? 'var(--c-info)' : 'var(--faint)') +
           '">RSI ' + num(t.rsi, 0) + '</span>';
    }
    if (t.atr_wk_pct != null) {
      h += '<span class="fl" style="background:rgba(255,255,255,.06);color:var(--faint)">\u9031ATR ' +
           num(t.atr_wk_pct, 2) + '%</span>';
    }
    if (t.monthly && t.mchg != null) {
      h += '<span class="fl" style="background:rgba(255,255,255,.06);color:' +
           (t.mchg >= 0 ? 'var(--c-good)' : 'var(--c-bad)') + '">月升跌 ' + pctTxt(t.mchg) + '</span>';
    }
    var flg = t.flags || [];
    for (var i = 0; i < flg.length; i++) {
      h += '<span class="fl ' + (flg[i][0] === 'extreme' ? 'fl-ex' : 'fl-wr') + '">' +
           (flg[i][0] === 'extreme' ? '\u2717 ' : '! ') + esc(flg[i][1]) + '</span>';
    }
    if (!flg.length) h += '<span class="fl fl-ok">\u2713 \u5187\u8b66\u544a</span>';
    return h + '</div>';
  }


  
  /* ── AI 分析 v2：結論＋評分拆解＋利好利淡＋入場距離＋同類排名＋警示燈＋規模 ── */
  var _mfRank = null;
  function mfRankOf(f) {
    if (!_mfRank) {
      _mfRank = {};
      var gs = {};
      ((MD && MD.funds) || []).forEach(function (x) {
        var g = x.asset || '其他';
        (gs[g] = gs[g] || []).push(x);
      });
      Object.keys(gs).forEach(function (g) {
        function metric(x) {
          var crx = x.cum_return || {};
          if (crx['1Y'] != null) return crx['1Y'];
          var tt = techOf(x);
          if (tt && tt.r12 != null) return tt.r12;
          if (tt && tt.score != null) return tt.score;
          return -9999;
        }
        var arr = gs[g].slice().sort(function (a, b) { return metric(b) - metric(a); });
        var bySize = gs[g].slice().sort(function (a, b) { return (b.size_mhkd || 0) - (a.size_mhkd || 0); });
        var sizeRank = {};
        bySize.forEach(function (x, i) { sizeRank[x._i] = i + 1; });
        arr.forEach(function (x, i) {
          _mfRank[x._i] = { rank: i + 1, total: arr.length, group: g, sizeRank: sizeRank[x._i] };
        });
      });
    }
    return _mfRank[f._i] || null;
  }
  function mfSubScores(t, f) {
    function cl(v) { return Math.max(5, Math.min(98, Math.round(v))); }
    var cr = (f && f.cum_return) || {};
    var tr = 50, mo = 50, rk = 72;
    if (t && !t.monthly) {
      if (t.dma50 != null) tr += Math.max(-25, Math.min(25, t.dma50 * 1.1));
      if (t.ds != null) { if (t.ds === 0) tr += 10; else if (t.ds <= 2) tr += 8; else if (t.ds <= 5) tr += 6; else if (t.ds <= 10) tr += 4; else if (t.ds >= 40) tr -= 8; }
      if (t.r12 != null) tr += Math.max(-10, Math.min(10, t.r12 * 0.15));
      if (t.rsi != null) { var x = +t.rsi; if (x >= 55 && x <= 70) mo += 12; else if (x >= 45 && x < 55) mo += 5; else if (x > 70 && x <= 75) mo += 6; else if (x > 75) mo -= 10; else if (x >= 30) mo -= 8; else mo -= 4; }
      if (t.mh && t.mh.length) { var last = t.mh[t.mh.length - 1]; if (last > 0) mo += 8; else if (last < 0) mo -= 8; }
      if (t.r3 != null) mo += Math.max(-12, Math.min(12, t.r3 * 0.3));
      if (t.atr_wk_pct != null) { var a = +t.atr_wk_pct; if (a <= 3) rk += 10; else if (a <= 5) rk += 4; else if (a > 8 && a <= 12) rk -= 12; else if (a > 12) rk -= 20; }
      rk += 4;
    } else if (t && t.monthly) {
      if (t.dma50 != null) tr += Math.max(-25, Math.min(25, t.dma50 * 1.1));
      if (t.r12 != null) tr += Math.max(-12, Math.min(12, t.r12 * 0.2));
      if (t.r6 != null) tr += Math.max(-8, Math.min(8, t.r6 * 0.3));
      if (t.from_hi != null) tr += Math.max(-8, Math.min(8, t.from_hi * 0.2));
      if (t.mchg != null) mo += Math.max(-12, Math.min(12, t.mchg * 0.8));
      if (t.r3 != null) mo += Math.max(-10, Math.min(10, t.r3 * 0.4));
      if (t.vol != null) { var v = +t.vol; if (v <= 10) rk += 15; else if (v <= 18) rk += 8; else if (v <= 25) rk += 0; else if (v <= 35) rk -= 12; else rk -= 20; }
    } else {
      if (cr['1Y'] != null) tr += Math.max(-15, Math.min(15, cr['1Y'] * 0.4));
      if (cr['3Y'] != null) tr += Math.max(-8, Math.min(8, cr['3Y'] * 0.15));
      if (cr.YTD != null) mo += Math.max(-12, Math.min(12, cr.YTD * 0.5));
      if (cr['3M'] != null) mo += Math.max(-8, Math.min(8, cr['3M'] * 0.6));
    }
    if (f && f.fer != null) { if (f.fer >= 2) rk -= 8; else if (f.fer <= 1) rk += 5; }
    if (f && f.risk_level != null) { if (f.risk_level >= 6) rk -= 4; else if (f.risk_level <= 2) rk += 6; }
    return { tr: cl(tr), mo: cl(mo), rk: cl(rk) };
  }


  var _mfSigStats = null;
  function mfSigStats() {
    if (_mfSigStats === null) { try { _mfSigStats = (window.__SIGSTATS__ && window.__SIGSTATS__.mpf) || null; } catch (e) { _mfSigStats = null; } }
    return _mfSigStats;
  }
  // 按實際 10 日勝率同平均比較決定「利好 / 利淡」（同美股版一致）
  function mfStItem(side, text, st, base, w) {
    var b = base && base.win10;
    if (!st || st.win10 == null || !st.n10 || st.n10 < 80 || b == null) return [side, text, w];
    var lift = st.win10 - b, win = Math.round(st.win10), avg = Math.round(b);
    if (Math.abs(lift) < 2) return [side, text + ' · 歷史同平均差唔多（' + win + '% vs ' + avg + '%）', w];
    return [lift > 0 ? 'P' : 'N', text + ' · 歷史10日升 ' + win + '%（平均 ' + avg + '%）', Math.min(9, w + (Math.abs(lift) >= 5 ? 2 : 1))];
  }
  function mfMacdCross(t) {
    if (!t || !t.m || !t.sg || !t.m.length) return null;
    var n = t.m.length, prev = null;
    for (var i = 1; i < n; i++) {
      if (t.m[i] == null || t.sg[i] == null || t.m[i - 1] == null || t.sg[i - 1] == null) continue;
      var cur = t.m[i] >= t.sg[i] ? 'up' : 'dn', prv = t.m[i - 1] >= t.sg[i - 1] ? 'up' : 'dn';
      if (cur !== prv) prev = { dir: cur, ago: n - 1 - i };
    }
    return prev;
  }
  function mfSigDir(nm) {
    var n = String(nm || '');
    var bear = ['跌穿', '空頭', '偏空', '負回報', '高波幅', '深度回撤', '破位', '死叉'];
    for (var i = 0; i < bear.length; i++) if (n.indexOf(bear[i]) >= 0) return -1;
    var bull = ['站上', '多頭', '偏多', '正回報', '近 250 日高位', '低波幅', '金叉', '走強'];
    for (var j = 0; j < bull.length; j++) if (n.indexOf(bull[j]) >= 0) return 1;
    return 0;
  }
  function cashPanel(t, f) {
    var info = mfRankOf(f), metas = [];
    if (f && f.fer != null) metas.push('開支比率 <b>' + num(f.fer, 2) + '%</b>');
    if (info && info.total >= 5)
      metas.push('同類排名 <b>第 ' + info.rank + ' / ' + info.total + '</b>（' + esc(info.group) + ' · 按近 1 年回報）');
    return '<div class="ai"><div class="ai-hd"><span class="ai-t">🤖 AI 分析</span>' +
      '<span class="ai-v" style="color:var(--muted)">現金類</span>' +
      '<span class="ai-sc">年波幅 ' + num(t.vol, 1) + '%</span></div>' +
      '<div class="ai-mt">NAV 幾乎只跟利率慢慢升，RSI、趨勢評分同止蝕目標都唔適用，所以唔評分。比較同類基金睇開支比率同回報。</div>' +
      (metas.length ? '<div class="ai-mt">' + metas.join('<br>') + '</div>' : '') +
      '<div class="ai-d">按公開資料整理，僅供參考 · 不是投資建議</div></div>';
  }
  function aiPanel(t, f) {
    if (t && t.cash_like) return cashPanel(t, f);
    var pos = [], neg = [], lbl = '', col = 'var(--muted)', scTxt = '';
    var cr = (f && f.cum_return) || {};
    function P(txt, w) { if (txt) pos.push([txt, w]); }
    function N(txt, w) { if (txt) neg.push([txt, w]); }
    var info = mfRankOf(f);
    var hot = false;
    if (t && !t.monthly) {
      var s = t.score;
      hot = (t.rsi != null && t.rsi >= 75) || (t.dma50 != null && t.dma50 >= 20);
      if (s != null) {
        if (s >= 70) {
          if (hot) { lbl = '強勢但偏追高'; col = 'var(--c-warn)'; }
          else if (mpfPremium(f)) { lbl = '值得現價買入 · 優質'; col = 'var(--c-good)'; }
          else { lbl = '值得現價買入 · 偏高'; col = 'var(--c-warn)'; }
        }
        else if (s >= 55) { lbl = '可分批買入'; col = 'var(--c-warn)'; }
        else if (s >= 40) { lbl = '先觀望'; col = 'var(--c-orange)'; }
        else { lbl = '暫避'; col = 'var(--c-bad)'; }
        scTxt = '技術分 ' + s + (t.grade ? ' / ' + t.grade : '');
      }
      if (t.dma50 != null) {
        if (t.dma50 >= 20) N('企喺 MA50 之上 ' + pctTxt(t.dma50, 1) + '，升得急', 8);
        else if (t.dma50 > 0) P('企喺 MA50 之上 ' + pctTxt(t.dma50, 1) + '，趨勢向好', 6);
        else if (t.dma50 > -10) N('跌穿 MA50 ' + pctTxt(t.dma50, 1) + '，趨勢偏弱', 7);
        else N('跌穿 MA50 ' + pctTxt(t.dma50, 1) + '，明顯弱勢', 9);
      }
      if (t.rsi != null) {
        if (t.rsi >= 75) N('RSI ' + Math.round(t.rsi) + ' 過熱', 8);
        else if (t.rsi >= 55) P('RSI ' + Math.round(t.rsi) + ' 偏強', 5);
        else if (t.rsi < 40) N('RSI ' + Math.round(t.rsi) + ' 偏弱', 6);
      }
      if (t.from_hi != null && t.from_hi <= -15) N('距高位 ' + pctTxt(t.from_hi, 1) + '，仲係調整緊', 6);
      if (cr['1Y'] != null) {
        if (cr['1Y'] >= 15) P('近 1 年回報 ' + pctTxt(cr['1Y'], 1), 6);
        else if (cr['1Y'] < 0) N('近 1 年回報 ' + pctTxt(cr['1Y'], 1) + '，仲係跌勢', 6);
      }
    } else if (t && t.monthly) {
      var base = t.r12 != null ? t.r12 : (cr['1Y'] != null ? cr['1Y'] : null);
      if (base != null) {
        if (base >= 20) { lbl = '值得現價買入'; col = 'var(--c-good)'; }
        else if (base >= 8) { lbl = '可分批買入'; col = 'var(--c-warn)'; }
        else if (base >= -5) { lbl = '先觀望'; col = 'var(--c-orange)'; }
        else { lbl = '暫避'; col = 'var(--c-bad)'; }
        scTxt = '近 1 年 ' + pctTxt(base, 1);
      }
      if (t.r12 != null) {
        if (t.r12 >= 20) P('近 1 年 ' + pctTxt(t.r12, 1) + '，長線好勁', 8);
        else if (t.r12 < 0) N('近 1 年 ' + pctTxt(t.r12, 1) + '，仲係跌勢', 8);
        else P('近 1 年 ' + pctTxt(t.r12, 1), 3);
      }
      if (t.r6 != null) (t.r6 > 0 ? P : N)('近 6 個月 ' + pctTxt(t.r6, 1), Math.abs(t.r6) >= 10 ? 6 : 3);
      if (t.r3 != null) (t.r3 > 0 ? P : N)('近 3 個月 ' + pctTxt(t.r3, 1), Math.abs(t.r3) >= 8 ? 6 : 3);
      if (t.mchg != null && Math.abs(t.mchg) >= 5) (t.mchg > 0 ? P : N)('今個月 ' + pctTxt(t.mchg, 1), 4);
      if (t.from_hi != null && t.from_hi <= -15) N('距最接近高位 ' + pctTxt(t.from_hi, 1), 5);
      if (t.vol != null && t.vol >= 25) N('年波幅 ' + Math.round(t.vol) + '%，上落好大', 6);
      if (t.r12 != null && t.vol != null && t.vol > 2 && t.r12 / t.vol >= 0.7) P('回報/波幅比 ' + (t.r12 / t.vol).toFixed(1) + '，算抵值博', 4);
    } else {
      var b1 = cr['1Y'], b3 = cr['3Y'];
      if (b1 != null) {
        if (b1 >= 20) { lbl = '值得現價買入'; col = 'var(--c-good)'; }
        else if (b1 >= 8) { lbl = '可分批買入'; col = 'var(--c-warn)'; }
        else if (b1 >= -5) { lbl = '先觀望'; col = 'var(--c-orange)'; }
        else { lbl = '暫避'; col = 'var(--c-bad)'; }
        scTxt = '近 1 年 ' + pctTxt(b1, 1);
      }
      if (b1 != null) (b1 >= 0 ? P : N)('近 1 年回報 ' + pctTxt(b1, 1), b1 >= 20 || b1 < 0 ? 8 : 5);
      if (b3 != null) (b3 >= 0 ? P : N)('近 3 年回報 ' + pctTxt(b3, 1), b3 >= 0 ? 5 : 6);
    }
    if (t && t.from_hi != null && t.from_hi >= -2) P('貼近最高位 ' + pctTxt(t.from_hi, 1), 4);
    if (t && !t.monthly) {
      var _mcx = mfMacdCross(t);
      if (_mcx && _mcx.ago <= 10) {
        var _mss = mfSigStats(), _msg = _mss && _mss.signals, _mbs = _mss && _mss.baseline;
        var _up = _mcx.dir === 'up';
        var _it = mfStItem(_up ? 'P' : 'N', 'MACD 剛' + (_up ? '金叉' : '死叉') + '（' + _mcx.ago + ' 日前）', _msg && (_up ? _msg.macd_up : _msg.macd_dn), _mbs, 6);
        (_it[0] === 'P' ? P : N)(_it[1], _it[2]);
      }
    }
    var _cal = (f && f.calendar_returns) || {}, _yrs = [], _posY = 0;
    Object.keys(_cal).forEach(function (k) { if (/^\d{4}$/.test(k) && _cal[k] != null && isFinite(_cal[k])) { _yrs.push(k); if (_cal[k] > 0) _posY++; } });
    if (_yrs.length >= 4) {
      if (_posY >= 4) P('過去 ' + _yrs.length + ' 年有 ' + _posY + ' 年正回報，幾穩定', 5);
      else if (_posY <= 1) N('過去 ' + _yrs.length + ' 年僅 ' + _posY + ' 年正回報，好飄忽', 5);
    }
    if (f && f.fer != null) {
      if (f.fer >= 2) N('開支比 ' + num(f.fer, 2) + '% 偏貴，長期蝕回報', 6);
      else if (f.fer <= 1) P('開支比 ' + num(f.fer, 2) + '%，算平', 2);
    }
    if (f && f.risk_level != null && f.risk_level >= 6) N('風險級別 ' + num(f.risk_level, 0) + '，波動大', 4);
    if (info && f.size_mhkd != null && info.total >= 5) {
      var share = info.sizeRank / info.total;
      if (share <= 0.25) P('規模同類頭段（' + num(f.size_mhkd, 0) + 'M）', 3);
      else if (share >= 0.75) N('規模同類尾段（' + num(f.size_mhkd, 0) + 'M）', 3);
    }
    if (!lbl) return '';
    var subs = mfSubScores(t, f);
    var warn = null, flg = (t && t.flags) || [], i;
    for (i = 0; i < flg.length; i++) { if (flg[i][0] === 'extreme') { warn = { t: '極端警示', lvl: 'r' }; break; } }
    if (!warn && hot) warn = { t: '過熱', lvl: 'o' };
    if (!warn && t && t.monthly && t.vol != null && t.vol >= 30) warn = { t: '高波動', lvl: 'r' };
    if (!warn && t && t.monthly && t.vol != null && t.vol >= 25) warn = { t: '高波動', lvl: 'o' };
    if (!warn && subs.rk < 35) warn = { t: '高波動', lvl: 'o' };
    if (!warn && f && f.risk_level != null && f.risk_level >= 7) warn = { t: '高風險級別', lvl: 'o' };
    function top2(a) { a.sort(function (x, y) { return y[1] - x[1]; }); return a.slice(0, 2).map(function (c) { return esc(c[0]); }); }
    var pos2 = top2(pos), neg2 = top2(neg);
    function subCol(x) { return x >= 65 ? 'var(--c-good)' : x >= 45 ? 'var(--c-orange)' : 'var(--c-hot)'; }
    function subItem(k, x) {
      return '<div class="ai-sub-i"><div class="ai-sub-k"><span>' + k + '</span><b style="color:' + subCol(x) + '">' + x + '</b></div>' +
             '<div class="ai-sub-bar"><i class="ai-sub-f" style="width:' + x + '%;background:' + subCol(x) + '"></i></div></div>';
    }
    var warnHtml = warn ? '<span class="ai-w ai-w-' + warn.lvl + '"><i class="ai-dot" style="background:' + (warn.lvl === 'r' ? '#ef4444' : '#f59e0b') + '"></i>' + warn.t + '</span>' : '';
    var h = '<div class="ai" style="border-left-color:' + col + '">';
    h += '<div class="ai-hd"><span class="ai-t">🤖 AI 分析' + warnHtml + '</span>' +
         '<span class="ai-v" style="color:' + col + '">' + esc(lbl) + '</span>' +
         '<span class="ai-sc">' + esc(scTxt) + '</span></div>';
    h += '<div class="ai-sub">' + subItem('趨勢', subs.tr) + subItem('動能', subs.mo) + subItem('抗風險', subs.rk) + '</div>';
    var _sigs = (t && !t.monthly && t.sigs) || [], _sp = [], _sn = [];
    _sigs.forEach(function (sg) {
      var _d = mfSigDir(sg[0]);
      if (_d > 0 && _sp.length < 2) _sp.push(sg[0]);
      else if (_d < 0 && _sn.length < 2) _sn.push(sg[0]);
    });
    if (_sp.length || _sn.length) {
      h += '<div class="ai-pat"><b>技術訊號</b>';
      _sp.forEach(function (x) { h += '<span class="pchip">▲ ' + esc(x) + '</span>'; });
      _sn.forEach(function (x) { h += '<span class="pchip dn">▼ ' + esc(x) + '</span>'; });
      h += '</div>';
    }

    h += '<div class="ai-cols"><div class="ai-col"><div class="ai-col-h ai-col-p">▲ 利好</div>';
    h += pos2.length ? pos2.map(function (x) { return '<div>· ' + x + '</div>'; }).join('') : '<div>—</div>';
    h += '</div><div class="ai-col"><div class="ai-col-h ai-col-n">▼ 利淡</div>';
    h += neg2.length ? neg2.map(function (x) { return '<div>· ' + x + '</div>'; }).join('') : '<div>—</div>';
    h += '</div></div>';
    var metas = [];
    if (t && !t.monthly && t.stop && t.t1 && f.nav && t.stop < f.nav) {
      var _sdmp = (1 - t.stop / f.nav) * 100;
      metas.push('入場距離：止蝕 <b>' + pctTxt((t.stop / f.nav - 1) * 100, 1) + '</b> · 目標1 <b>' + pctTxt((t.t1 / f.nav - 1) * 100, 1) + '</b>' + (_sdmp > 0 ? ' · 每 1% 風險倉位 ≤' + Math.min(100, Math.round(100 / _sdmp)) + '%' : ''));
    }
    if (info && info.total >= 5)
      metas.push('同類排名 <b>第 ' + info.rank + ' / ' + info.total + '</b>（' + esc(info.group) + ' · 按近 1 年回報）');
    if (f && f.size_mhkd != null)
      metas.push('規模 <b>' + num(f.size_mhkd, 0) + 'M</b>' + (info ? ' · 同類第 ' + info.sizeRank + ' 大' : ''));
    if (metas.length) h += '<div class="ai-mt">' + metas.join('<br>') + '</div>';
    h += '<div class="ai-d">AI 按技術指標／回報整理，僅供參考 · 不是投資建議</div></div>';
    return h;
  }

  /* ── 一張卡 ───────────────────────────────────────────────── */
  function card(f) {
    var t = techOf(f);
    var nm = f && f.nav_months ? f.nav_months.length : 0;
    var weak = !t && !f.interest_rate && nm < 2;
    var lvl = '', flg = (t && t.flags) || [];
    for (var i = 0; i < flg.length; i++) if (flg[i][0] === 'extreme') { lvl = ' danger'; break; }
    if (!lvl) for (var j = 0; j < flg.length; j++) if (flg[j][0] === 'warn') { lvl = ' warn'; break; }

    var code = String(f.code || '') || (String(f.provider || '').slice(0, 4) + ' · ' + String(f.scheme || '').slice(0, 6));
    var pc = provColor(f.provider);
    var _na = navAge(f.as_of);
    var h = '<div class="fvcard' + lvl + (t ? '' : ' mf-plain') + '" data-i="' + f._i + '" data-code="' + esc(code) + '"><div class="fvhd">' +
      '<span class="fvtk' + (code.length > 8 ? ' mf-long' : '') + '">' + esc(code) + '</span>' +
      (t && t.grade ? '<span class="g g-' + esc(t.grade) + '">' + esc(t.grade) + '</span>' : '') +
      (t && t.cash_like ? '' : '<span class="fvpcx">' + (t && !t.monthly ? (t.sigs || []).length + ' 訊號' : '月線') + '</span>') +
      '<span class="fvnm" title="' + esc(String(f.name || '')) +
        (f.scheme ? ' · ' + esc(String(f.scheme)) : '') + '">' +
        '<span class="mf-prov" style="background:' + pc[0] + ';color:' + pc[1] +
        ';border:1px solid ' + pc[2] + '">' + esc(provShort(f.provider)) + '</span>' +
        esc(shortName(f)) +
        (f.unit_class && f.unit_class !== '--' ? '<span class="mf-unit">' + esc(f.unit_class) + '</span>' : '') +
      '</span>' +
      '<span class="fvpx">' + (f.interest_rate ? num(f.interest_rate, 3) + '%' : navFmt(f.nav)) + '</span>' +
      '<span class="fvliv ' + navCls(_na) + '" title="NAV \u622a\u81f3 ' + esc(f.as_of || '\u2014') + (_na == null ? '' : ' \u00b7 ' + _na + ' \u65e5\u524d') + '">' + navTxt(f.as_of, _na) + '</span>' +
      (f.change_pct == null ? '' : '<span class="fvch ' + (f.change_pct > 0 ? 'up' : f.change_pct < 0 ? 'dn' : '') + '">' + pctTxt(f.change_pct, 2) + '</span>') +
      (t && t.cash_like ? '<span class="fvsc" style="color:var(--faint)">現金類</span>'
        : t && !t.monthly ? '<span class="fvsc" style="color:' + sc(t.score) + '">' + t.score + '</span>'
                      : '<span class="fvsc" style="color:var(--faint)">' + navFmt(f.risk_level == null ? null : f.risk_level, 1) + '</span>') +
      '</div>';

    if (t) {
      h += '<div class="fvwrap" role="button" tabindex="0" aria-label="\u653e\u5927 ' + esc(code) + ' \u5716\u8868">' +
        '<div class="mfchart">' + navPanel(t, f) + '</div>' +
        '<span class="fvzoom" aria-hidden="true">' +
          '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5L21 21M10.5 7.5v6M7.5 10.5h6"/></svg>' +
        '</span></div>';
      h += macdBlock(t, 88);
      h += tdxBlock(t, 96);
      h += aiPanel(t, f);
      h += dragonBlock(t, f, true);
      h += metrics(t, f);
      h += tgtBar(t, f);
      h += profPanel(t, f);
      h += sigList(t);
      h += flagsRow(t);
    } else if (weak) {
      h += '<div class="mfchart mfno"><div class="mfno-t">\u6c92\u6709\u8db3\u5920 NAV \u6b77\u53f2</div>' +
        '<div class="mfno-s">' + (nm === 0
          ? '\u7a4d\u91d1\u5c40\u672a\u63d0\u4f9b\u6b64\u57fa\u91d1\u7684\u6bcf\u6708\u55ae\u4f4d\u50f9\u683c'
          : '\u53ea\u5f97 ' + nm + ' \u6708\u50f9\u683c\uff0c\u4e0d\u8db3\u4ee5\u7576\u8d70\u52e2\u5716') + '</div></div>';
    } else {
      h += '<div class="mfchart mfno"><div class="mfno-t">\u6c92\u6709 NAV \u6b77\u53f2\u8d70\u52e2</div>' +
        '<div class="mfno-s">' + (f.interest_rate
          ? '\u5b98\u65b9\u50c5\u516c\u4f48\u5e74\u5229\u7387 ' + num(f.interest_rate, 3) + '%\uff08\u4fdd\u8b49\u5229\u7387\u578b\u8ca8\u5e63\u57fa\u91d1\uff09'
          : '\u7a4d\u91d1\u5c40\u672a\u63d0\u4f9b\u6b64\u57fa\u91d1\u7684\u6bcf\u6708\u4f30\u503c') + '</div></div>';
    }
    if (!t) h += aiPanel(t, f);
    h += '</div>';
    return h;
  }

  /* ── 大圖 modal ───────────────────────────────────────────── */
  function openMpf(key) {
    var f = null, list = (MD && MD.funds) || [];
    var ki = parseInt(key, 10);
    if (isFinite(ki) && list[ki]) f = list[ki];
    if (!f) return;
    var panel = document.getElementById('chart-panel');
    if (!panel) return;
    var t = techOf(f);
    document.getElementById('ctk').textContent = f.code || (f.provider + ' \u00b7 ' + f.scheme + ' \u00b7 ' + f.name);
    document.getElementById('cnm').textContent = f.name + ' \u00b7 ' + (f.scheme || '') + ' \u00b7 ' + provShort(f.provider) +
      (f.asset_class_full ? ' \u00b7 ' + f.asset_class_full : '');
    var meta = '<span style="font-size:15px;font-weight:800">' +
      (f.interest_rate ? num(f.interest_rate, 3) + '%' : navFmt(f.nav)) + '</span>' +
      (f.change_pct == null ? '' : '<span class="' + (f.change_pct > 0 ? 'up' : f.change_pct < 0 ? 'dn' : '') + '" style="font-size:13px;font-weight:700">' + pctTxt(f.change_pct, 2) + '</span>') +
      (t && t.cash_like ? '<span style="font-size:13px;color:var(--faint);font-weight:700">現金類</span>'
        : t && !t.monthly ? '<span class="g g-' + esc(t.grade) + '" style="width:26px;height:26px;font-size:12px">' + esc(t.grade) + '</span>' +
           '<span style="font-size:13px;color:' + sc(t.score) + ';font-weight:700">' + t.score + ' \u5206</span>' : '') +
      (f.risk_level != null ? '<span class="mf-risk ' + riskCls(f.risk_level) + '" title="\u98a8\u96aa\u7d1a\u5225">' + num(f.risk_level, 1) + '</span>' : '');
    document.getElementById('cmeta').innerHTML = meta;
    var note = document.getElementById('cnote2');
    if (note) {
      note.innerHTML = t && t.monthly
        ? 'NAV \u6708\u7dda \u00b7 SMA 3/6/12 \u00b7 MACD(6,12,3)' +
          '<span style="opacity:.6"> \u2014 \u7a4d\u91d1\u5c40\u5b98\u65b9\u6bcf\u6708\u55ae\u4f4d\u50f9\u683c\uff08\u6700\u5f8c 12 \u6708\uff09</span>'
        : 'NAV \u65e5\u7dda \u00b7 SMA 20/50/200 \u00b7 MACD(12,26,9) \u00b7 \u9802\u5e95 (\u901a\u9054\u4fe1)' +
          '<span style="opacity:.6"> \u2014 \u5716\u8868\u986f\u793a\u6700\u5f8c 80 \u500b NAV\uff0c\u8cc7\u6599\u70ba\u5b98\u65b9\u6bcf\u65e5\u6de8\u503c</span>';
    }

    var html = '';
    if (t) {
      html += '<div class="mfchart" style="border-radius:7px 7px 0 0">' + navPanel(t, f, 250) + '</div>';
      html += macdBlock(t, 100).replace('class="fvmw"', 'class="fvmw" style="border-radius:0 0 7px 7px;padding:5px 0 7px"');
      html += tdxBlock(t, 108).replace('class="fvmw tbmw"', 'class="fvmw tbmw" style="border-radius:7px;margin-top:6px"');
      html += aiPanel(t, f);
      html += dragonBlock(t, f);
      html += metrics(t, f);
      html += tgtBar(t, f);
      html += mpfDetail(f, t);
      html += profPanel(t, f);
      html += sigList(t);
      html += flagsRow(t);
    } else {
      var nm2 = f.nav_months ? f.nav_months.length : 0;
      html += '<div class="mfchart mfno"><div class="mfno-t">' +
        (nm2 < 2 ? '\u6c92\u6709\u8db3\u5920 NAV \u6b77\u53f2' : '\u6c92\u6709 NAV \u6b77\u53f2\u8d70\u52e2') + '</div></div>';
      html += mpfDetail(f, t);
      html += aiPanel(t, f);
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
    add('\u53d7\u8a17\u4eba', esc(f.provider || '\u2014'));
    add('\u8a08\u5283', esc(f.scheme || '\u2014'));
    add('\u6210\u7acb', esc(f.launch || '\u2014'));
    add('\u98a8\u96aa\u7d1a\u5225', f.risk_level == null ? '\u2014' : num(f.risk_level, 1));
    add('\u8cc7\u7522\u985e\u5225', esc(f.asset_class_full || f.asset || '\u2014'));
    add('\u958b\u652f\u6bd4\u7387', f.fer == null ? '\u2014' : num(f.fer, 3) + '%');
    add('\u57fa\u91d1\u898f\u6a21', f.size_mhkd == null ? '\u2014' : num(f.size_mhkd, 0) + 'M');
    add('\u6700\u65b0 NAV', f.nav == null ? '\u2014' : navFmt(f.nav));
    var _na = navAge(f.as_of), _stale = '';
    if (_na != null && _na > 7) _stale = ' \uff08' + _na + ' \u65e5\u524d\u672a\u66f4\u65b0\uff09';
    add('NAV \u622a\u81f3', esc(f.as_of || '\u2014') + (_na == null ? '' : ' \u00b7 ' + _na + ' \u65e5\u524d') + _stale);
    add('3M', pct(cv['3M'], 2)); add('YTD', pct(cv.YTD, 2));
    add('1Y', pct(cv['1Y'], 2)); add('3Y', pct(cv['3Y'], 2));
    add('5Y', pct(cv['5Y'], 2)); add('10Y', pct(cv['10Y'], 2));
    if (cv.SIP != null) add('\u6210\u7acb\u81f3\u4eca', pct(cv.SIP, 2));
    if (f.interest_rate != null && f.interest_rate > 0) add('\u5e74\u5229\u7387', num(f.interest_rate, 3) + '%');
    if (t && !t.monthly) {
      add('1\u5e74\u56de\u5831(\u8a08\u7b97)', pct(t.r12, 2));
      add('\u6b77\u53f2\u9ad8\u4f4d', navFmt(t.hi250));
      add('\u8ddd\u9ad8\u4f4d', pct(t.from_hi, 1));
    }
    if (t && t.monthly) {
      add('月升跌', pct(t.mchg, 2));
      add('12個月回報', pct(t.r12, 2));
      add('\u8ddd\u6700\u9ad8', pct(t.from_hi, 1));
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

  /* ── 繪製 ─────────────────────────────────────────────────── */
  /* ── 年度回報表（逐受託人）────────────────────────────────── */
  function drawAnnual(host) {
    var funds = (MD && MD.funds) || [];
    var CY = parseInt(String((MD && MD.generated) || '').slice(0, 4), 10) || new Date().getFullYear();
    var ys = [];
    for (var i = 0; i < 6; i++) ys.push(String(CY - i));   /* 今年 + 前 5 年 */
    var cur = ys[0];
    function val(f, y) {
      if (y === cur) return f.ytd_return;
      var c = f.calendar_returns || {};
      return c[y];
    }
    function hasVal(f) {
      for (var k = 0; k < ys.length; k++) {
        var v = val(f, ys[k]);
        if (v != null && isFinite(v)) return true;
      }
      return false;
    }
    var h = '';
    var provs = (MD.providers || []).filter(function (p) { return inScope(p); });
    if (S.prov !== 'all') provs = provs.filter(function (p) { return p === S.prov; });
    if (!provs.length) provs = ['\u5168\u90e8'];
    h += '<div class="ann-wrap"><table><thead><tr><th>\u57fa\u91d1</th><th>\u6210\u7acb</th>' +
         ys.map(function (y) { return '<th>' + y + (y === cur ? ' \u81f3\u4eca' : '') + '</th>'; }).join('') +
         '<th>\u5e73\u5747</th></tr></thead><tbody>';
    provs.forEach(function (p) {
      var list = funds.filter(function (f) { return f.provider === p; });
      if (!list.length) return;
      h += '<tr class="ann-prov"><td colspan="' + (ys.length + 3) + '">' + esc(p) + '</td></tr>';
      var wc = list.filter(hasVal);
      if (!wc.length) {
        h += '<tr><td colspan="' + (ys.length + 3) + '" class="ann-none">\u6c92\u6709\u5e74\u5ea6\u56de\u5831\u8cc7\u6599</td></tr>';
        return;
      }
      wc.forEach(function (f) {
        var sm = 0, nn = 0;
        ys.forEach(function (y) { var v = val(f, y); if (v != null && isFinite(v)) { sm += v; nn++; } });
        var av = nn ? sm / nn : null;
        h += '<tr><td><div class="tk">' + esc(shortName(f)) + '</div><div class="nm">' + esc(f.code || '') + '</div></td>' +
             '<td style="color:var(--faint)">' + (f.launch || '\u2014') + '</td>' +
             ys.map(function (y) {
               var v = val(f, y);
               if (v == null || !isFinite(v)) return '<td style="color:var(--faint)">\u2014</td>';
               return '<td><span style="color:' + (v >= 0 ? 'var(--green)' : 'var(--red)') + '">' +
                      v.toFixed(2) + '%</span></td>';
             }).join('') +
             '<td>' + (av == null ? '<span style="color:var(--faint)">\u2014</span>'
               : '<b style="color:' + (av >= 0 ? 'var(--green)' : 'var(--red)') + '">' + av.toFixed(2) + '%</b>') + '</td></tr>';
      });
    });
    h += '</tbody></table></div>';
    h += '<div class="fvperf">\u986f\u793a ' + funds.filter(function (f) { return inScope(f.provider); }).length +
         ' \u96bb\u57fa\u91d1 \u00b7 ' + cur + ' \u70ba\u5e74\u521d\u81f3\u4eca\uff08YTD\uff0c\u6309\u6700\u65b0 NAV \u8a08\u7b97\uff09\u00b7 ' +
         (MD ? esc(MD.generated) : '') + '</div>';
    host.innerHTML = h;
    host.classList.remove('cards');
  }

  function draw() {
    var host = document.getElementById('mpfbody');
    if (!host) return;
    if (VMODE === 'annual') { drawAnnual(host); return; }
    var list = rows();
    var h = '';
    if (!list.length) {
      h = '<div style="padding:40px;text-align:center;color:var(--faint)">\u6c92\u7b26\u5408\u689d\u4ef6\u5605\u57fa\u91d1</div>';
    } else {
      h = '<div class="fvgrid">' + list.map(card).join('') + '</div>';
    }
    var total = ((MD && MD.funds) || []).filter(function (f) { return inScope(f.provider); }).length;
    h += '<div class="fvperf">\u986f\u793a ' + list.length + ' / ' + total + ' \u96bb\u57fa\u91d1 \u00b7 ' +
      (MD ? esc(MD.generated) : '') + ' \u00b7 \u64b3\u4e00\u4e0b\u5361\u7247\u653e\u5927\u5716\u8868</div>';
    host.innerHTML = h;
    host.classList.add('cards');

    host.querySelectorAll('.fvcard').forEach(function (c) {
      c.onclick = function () { openMpf(c.dataset.i); };
      c.querySelectorAll('.patl-hd').forEach(function (hd) {
        hd.onclick = function (ev) { ev.stopPropagation(); hd.parentElement.classList.toggle('open'); };
      });
      var w = c.querySelector('.fvwrap');
      if (w) {
        w.onclick = function (ev) { ev.stopPropagation(); openMpf(c.dataset.i); };
        w.onkeydown = function (ev) {
          if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); openMpf(c.dataset.i); }
        };
      }
    });
  }

  function stats() {
    var host = document.getElementById('mpfstats');
    if (!host || !MD) return;
    var f = (MD.funds || []).filter(function (x) { return inScope(x.provider); });
    var provs = (MD.providers || []).filter(function (p) { return inScope(p); });
    var dates = f.map(function (x) { return x.as_of; }).filter(Boolean).sort();
    var latest = dates.length ? dates[dates.length - 1] : '\u2014';
    var scored = f.filter(function (x) { return T(x) && x.tech.score != null; });
    var ab = scored.filter(function (x) { return x.tech.grade === 'A' || x.tech.grade === 'B'; }).length;
    var avg = scored.length ? scored.reduce(function (s, x) { return s + (x.tech.score || 0); }, 0) / scored.length : 0;
    var top = scored.slice().sort(function (a, b) { return (b.tech.score || 0) - (a.tech.score || 0); })[0];
    var withNav = f.filter(function (x) { return x.nav != null && x.nav > 0; }).length;
    var same = dates.filter(function (d) { return d === latest; }).length;
    var stale = f.filter(function (x) { var a = navAge(x.as_of); return a != null && a > 7; }).length;
    host.innerHTML =
      '<div class="stat"><div class="stat-k">\u57fa\u91d1\u7e3d\u6578</div><div class="stat-v">' + f.length +
        '</div><div class="stat-s">' + provs.length + ' \u9593\u53d7\u8a17\u4eba \u00b7 ' + (MD.schemes ? MD.schemes.length : 0) + ' \u500b\u8a08\u5283</div></div>' +
      '<div class="stat"><div class="stat-k">\u6709 NAV</div><div class="stat-v">' + withNav +
        '<small>/' + f.length + '</small></div><div class="stat-s">3 \u9593\u53d7\u8a17\u4eba\u6bcf\u65e5</div></div>' +
      '<div class="stat"><div class="stat-k">\u6700\u65b0 NAV \u65e5</div><div class="stat-v" ' +
        'style="font-size:15px">' + esc(latest) + '</div><div class="stat-s">' + same + '/' + f.length +
        ' \u96bb\u540c\u6b65' + (stale ? ' \u00b7 ' + stale + ' \u96bb >7\u65e5' : '') + '</div></div>' +
      '<div class="stat"><div class="stat-k">A / B \u7d1a</div><div class="stat-v" style="color:var(--green)">' + ab +
        '<small>/' + scored.length + '</small></div><div class="stat-s">趨勢評分 68+</div></div>' +
      '<div class="stat"><div class="stat-k">\u6700\u9ad8\u5206</div><div class="stat-v" style="font-size:15px;color:var(--cyan)">' +
        esc(top ? top.code : '\u2014') + '</div><div class="stat-s">' + (top ? top.tech.score + ' \u00b7 ' + esc(shortName(top)) : '') + '</div></div>';
  }

  /* ── 篩選器 ───────────────────────────────────────────────── */
  function buildControls() {
    var host = document.getElementById('mpfprov');
    if (host) {
      var seen = {}, all = [];
      (MD.funds || []).forEach(function (f) {
        var p = String(f.provider || '');
        if (!seen[p]) { seen[p] = 1; all.push(p); }
      });
      /* 順序固定：宏利 → 永明 → BCT（只包範圍內有數據嘅） */
      var list = [];
      PROV_ALLOW.forEach(function (k) {
        all.forEach(function (p) {
          if (p.indexOf(k) >= 0 && list.indexOf(p) < 0) list.push(p);
        });
      });
      var chips = '<button class="chip on" data-p="all">\u5168\u90e8</button>' + list.map(function (p) {
        var pc = provColor(p);
        return '<button class="chip" data-p="' + esc(p) + '" style="--pc0:' + pc[0] + ';--pc1:' + pc[1] + ';--pc2:' + pc[2] + '">' +
               esc(p) + '</button>';
      }).join('');
      host.innerHTML = chips;
      if (S.prov !== 'all' && seen[S.prov] !== 1) S.prov = 'all';
      host.querySelectorAll('.chip').forEach(function (b) {
        b.classList.toggle('on', b.dataset.p === S.prov);
        b.onclick = function () {
          host.querySelectorAll('.chip').forEach(function (x) { x.classList.remove('on'); });
          b.classList.add('on'); S.prov = b.dataset.p; save(); draw();
        };
      });
    }
    /* 評級 chips：全部 / 值得現價買入 · 優質 / 精選 15 */
    var tierHost = document.getElementById('mpftier');
    if (tierHost) {
      var nPrem = (tierPool('premium') || []).length, nTop = (tierPool('top15') || []).length;
      var TIERS = [['all', '\u5168\u90e8'], ['premium', '\u503c\u5f97\u73fe\u50f9\u8cb7\u5165 \u00b7 \u512a\u8cea ' + nPrem],
                   ['top15', '\u7cbe\u9078 15']];
      tierHost.innerHTML = TIERS.map(function (t) {
        return '<button class="chip' + (S.tier === t[0] ? ' on' : '') + '" data-tier="' + t[0] + '"' +
          (t[0] === 'premium' ? ' title="\u8a55\u5206 \u226570\u3001\u672a\u904e\u71b1\uff0c\u800c\u4e14\u8ddd MA50 \u22648%\u3001\u5e74\u6ce2\u5e45 <25%"' : '') +
          (t[0] === 'top15' ? ' title="\u300c\u512a\u8cea\u300d\u4e4b\u4e2d\u8a55\u5206\u6700\u9ad8 15 \u96bb"' : '') +
          '>' + t[1] + '</button>';
      }).join('');
      tierHost.querySelectorAll('.chip').forEach(function (b) {
        b.onclick = function () {
          S.tier = b.dataset.tier || 'all'; save();
          tierHost.querySelectorAll('.chip').forEach(function (x) { x.classList.toggle('on', x === b); });
          draw();
        };
      });
    }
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
      ((MD && MD.funds) || []).forEach(function (f) {
        if (inScope(f.provider)) clsSet[normCls(f.asset)] = 1;
      });
      var order = ['\u80a1\u7968', '\u6df7\u5408\u8cc7\u7522', '\u50b5\u5238', '\u8ca8\u5e63\u5e02\u5834', '\u4fdd\u8b49',
               '\u5f37\u7a4d\u91d1\u4fdd\u5b88', '\u9810\u8a2d\u6295\u8cc7\u7b56\u7565', '\u5176\u4ed6'];
      var keys = Object.keys(clsSet).filter(function (k) { return k; }).sort(function (a, b) {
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
      if (!SORTS[S.sort]) S.sort = 'y25';
      ss.value = S.sort;
      ss.onchange = function () { S.sort = ss.value; save(); draw(); };
    }
    var tog = document.querySelectorAll('.mpf-tog button');
    tog.forEach(function (b) {
      b.classList.toggle('on', b.dataset.mv === VMODE);
      b.onclick = function () {
        tog.forEach(function (x) { x.classList.remove('on'); });
        b.classList.add('on'); VMODE = b.dataset.mv;
        try { localStorage.setItem('ss_mpf_v', VMODE); } catch (e) { /* ignore */ }
        draw();
      };
    });
  }

  var inited = false;
  var NOTE0 = null;
  function init() {
    var cm = document.getElementById('chart-modal');
    if (cm && cm.parentNode !== document.body) document.body.appendChild(cm);

    if (!MD) {
      var b = document.getElementById('mpfbody');
      if (b) b.innerHTML = '<div class="note">\u5c1a\u672a\u6709 MPF \u8cc7\u6599 \u2014 \u8acb\u5148\u57f7\u884c <code>python3 mpf/fetch_mpf_all.py --months 12</code></div>';
      return;
    }
    var ne0 = document.getElementById('cnote2');
    if (ne0 && NOTE0 == null) NOTE0 = ne0.innerHTML;
    buildControls();
    stats();
    draw();
    inited = true;
  }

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
      if (ne) ne.innerHTML = NOTE0;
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
