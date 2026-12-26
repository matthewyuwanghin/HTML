/* ============================================================
   DEMO overlay — 六個改動方案嘅前端試玩版
   只喺 demo server 注入，唔會改動 stockscope/build_page.py 或 index.html
   每一項都可以開／關，方便對照
   ============================================================ */
(function () {
  'use strict';

  var DEMO = window.__DEMOCALIB__ || {
    window: '2026-08-05 → 12-05', samples: 35109,
    bands: {
      premium: { n: 136, win5: 54.0, win20: 45.0, ex20: 4.84, dip5: 69 },
      worth:   { n: 244, win5: 50.0, win20: 37.3, ex20: 1.91, dip5: 69 },
      batch:   { n: 5005, win5: 44.4, win20: 36.1, ex20: 0.51, dip5: 71 },
      hot:     { n: 315, win5: 37.8, win20: 30.2, ex20: -8.23, dip5: 82 }
    }
  };

  var ON = { tier: true, plan: true, stats: true, breadth: true, grade: false, chips: true };

  /* ---------- 共用判斷 ---------- */
  function isHot(r) {
    return (r.rsi != null && r.rsi >= 75) ||
           (r.d_ma50 != null && r.d_ma50 >= 25) ||
           (r.atr_pct != null && r.atr_pct >= 6);
  }
  function isPremium(r) {
    return r.atr_pct != null && r.atr_pct <= 4 &&
           r.d_ma50 != null && r.d_ma50 <= 8;
  }
  function isWorth(r) {
    return r && r.type !== 'index' && r.score != null && +r.score >= 70 && !isHot(r);
  }
  function rows() { return (window.__DATA__ && window.__DATA__.rows) || []; }

  /* ---------- 方案 2：兩級標籤（包裝 usAnalyze）---------- */
  var _ua = window.usAnalyze;
  if (typeof _ua === 'function') {
    window.usAnalyze = function (r) {
      var v = _ua.apply(this, arguments);
      if (!v || !ON.tier) return v;
      if (v.lbl === '值得入手') {
        if (isPremium(r)) { v.lbl = '值得入手 · 優質'; v.col = 'var(--c-good)'; v.demoTier = 1; }
        else { v.lbl = '值得入手 · 偏高'; v.col = 'var(--c-warn)'; v.demoTier = 2; }
      }
      return v;
    };
  }

  /* ---------- 方案 1 + 3：分批價／止蝕 + 歷史統計（包裝 usPanelHtml）---------- */
  function planHtml(r) {
    if (r.price == null || !isFinite(r.price)) return '';
    var atr = (r.atr_pct != null ? r.price * r.atr_pct / 100 : 0);
    var sl = Math.min(r.price * 0.92, atr > 0 ? r.price - 2 * atr : r.price * 0.92);
    function m(x) { return '$' + x.toFixed(2); }
    return '<div class="demo-plan"><b>分批</b> ' + m(r.price) + ' / ' + m(r.price * 0.97) +
      ' / ' + m(r.price * 0.94) + '　<b>止蝕</b> ' + m(sl) +
      '　<span class="demo-dim">(−8% 或 −2×ATR，取較闊)</span></div>';
  }
  function statsHtml(r) {
    if (!isWorth(r)) return '';
    var b = isPremium(r) ? DEMO.bands.premium : DEMO.bands.worth;
    if (!b) return '';
    return '<div class="demo-stats">同級歷史（' + DEMO.window + '，n=' + b.n + '）：' +
      '20 日跑贏大市 <b>' + b.win20.toFixed(0) + '%</b>' +
      '（超額 ' + (b.ex20 >= 0 ? '+' : '') + b.ex20.toFixed(2) + '%）' +
      '　·　5 日勝率 <b>' + b.win5.toFixed(0) + '%</b>' +
      '　·　曾跌 ≥5% 機會 <b>' + b.dip5 + '%</b></div>';
  }
  var _uph = window.usPanelHtml;
  if (typeof _uph === 'function') {
    window.usPanelHtml = function (r) {
      var html = _uph.apply(this, arguments);
      if (!html || !r || r.cash_like) return html;
      var extra = '';
      if (ON.plan) extra += planHtml(r);
      if (ON.stats) extra += statsHtml(r);
      if (!extra) return html;
      if (html.indexOf('<div class="ai-sub">') >= 0)
        return html.replace('<div class="ai-sub">', extra + '<div class="ai-sub">');
      if (html.indexOf('<div class="ai-d">') >= 0)
        return html.replace('<div class="ai-d">', extra + '<div class="ai-d">');
      return html;
    };
  }

  /* ---------- 方案 5：統一門檻（示範重算 grade 字母）---------- */
  function gradeUnified(score) {
    return score >= 70 ? 'A' : score >= 55 ? 'B' : score >= 40 ? 'C' : score >= 28 ? 'D' : 'F';
  }
  function applyGrade() {
    if (!ON.grade) return;
    var cards = document.querySelectorAll('#body .fvcard');
    for (var i = 0; i < cards.length; i++) {
      var c = cards[i];
      if (c.dataset.demoGrade === '1') continue;
      var scEl = c.querySelector('.fvsc');
      var gEl = c.querySelector('.g');
      if (!scEl || !gEl) continue;
      var v = parseFloat(scEl.textContent);
      if (!isFinite(v)) continue;
      var g = gradeUnified(v);
      gEl.textContent = g;
      gEl.className = 'g g-' + g;
      c.dataset.demoGrade = '1';
    }
  }

  /* ---------- 方案 4：大市廣度徽章 ---------- */
  function breadth() {
    var rs = rows(); if (!rs.length) return null;
    var up = 0, tot = 0;
    for (var i = 0; i < rs.length; i++) {
      var r = rs[i];
      if (r.type === 'index' || r.d_ma50 == null) continue;
      tot++; if (r.d_ma50 > 0) up++;
    }
    return tot ? { pct: Math.round(up / tot * 100), up: up, tot: tot } : null;
  }
  function paintBreadth() {
    var el = document.getElementById('demo-breadth');
    if (!el) return;
    var b = breadth();
    if (!b) { el.style.display = 'none'; return; }
    el.style.display = ON.breadth ? 'block' : 'none';
    var tag = b.pct < 20 ? '弱市' : b.pct < 55 ? '中性' : '強市';
    var col = b.pct < 20 ? '#f59e0b' : b.pct < 55 ? '#5b8def' : '#10b981';
    el.innerHTML = '<span style="color:' + col + ';font-weight:700">● ' + tag + '</span>' +
      '　大市廣度 <b>' + b.pct + '%</b>（' + b.up + '/' + b.tot +
      ' 隻企喺 MA50 上）<br><span class="demo-dim">廣度低 = 減半倉，唔係停手</span>';
  }

  /* ---------- 方案 6：新 chips ---------- */
  var _filtered = window.filtered;
  if (typeof _filtered === 'function') {
    window.filtered = function () {
      var cur = FILTER;
      if (cur !== 'worthA' && cur !== 'top15') return _filtered.apply(this, arguments);
      FILTER = 'worth';
      var out = _filtered.apply(this, arguments);
      FILTER = cur;
      out = out.filter(isPremium);
      if (cur === 'top15') {
        out = out.slice().sort(function (a, b) { return (a.rank || 999) - (b.rank || 999); })
                 .slice(0, 15);
      }
      return out;
    };
  }
  function addChips() {
    var host = document.querySelector('.chip[data-f]');
    if (!host || document.getElementById('chip-worthA')) return;
    var parent = host.parentNode;
    function mk(id, f, label, title) {
      var b = document.createElement('button');
      b.className = 'chip demo-chip'; b.id = id; b.dataset.f = f;
      b.textContent = label; b.title = title;
      b.onclick = function () {
        document.querySelectorAll('.chip[data-f]').forEach(function (x) { x.classList.remove('on'); });
        b.classList.add('on');
        FILTER = f;
        try { localStorage.setItem('ss_filter', f); } catch (e) {}
        if (typeof draw === 'function') draw();
        paintConsole();
      };
      return b;
    }
    var a = mk('chip-worthA', 'worthA', '值得入手 · 優質',
      '評分 ≥70、未過熱，而且 ATR% ≤4、距 MA50 ≤8%（回測：20 日超額 +4.84%、回撤 −8.1%）');
    var t = mk('chip-top15', 'top15', '精選 15',
      '通過「優質」過濾，再取全體排名前 15');
    parent.insertBefore(a, host);
    parent.insertBefore(t, host);
  }

  /* ---------- 控制台 ---------- */
  function counts() {
    var rs = rows(), w = 0, p = 0, b = 0;
    for (var i = 0; i < rs.length; i++) {
      var r = rs[i];
      if (r.type === 'index') continue;
      if (isWorth(r)) { w++; if (isPremium(r)) p++; }
      if (r.score != null && +r.score >= 55 && +r.score < 70) b++;
    }
    return { worth: w, premium: p, high: w - p, batch: b, total: rs.filter(function (r) { return r.type !== 'index'; }).length };
  }
  function paintConsole() {
    var el = document.getElementById('demo-console');
    if (!el) return;
    var c = counts();
    var mk = function (k, label, note) {
      return '<label class="demo-row"><input type="checkbox" data-k="' + k + '"' +
        (ON[k] ? ' checked' : '') + '><span>' + label + '</span>' +
        (note ? '<i class="demo-dim">' + note + '</i>' : '') + '</label>';
    };
    el.innerHTML =
      '<div class="demo-hd"><b>DEMO · 六個方案</b><span id="demo-fold">－</span></div>' +
      '<div class="demo-bd">' +
      mk('tier', '② 兩級標籤（優質／偏高）', '82 → 優質 50 · 偏高 32') +
      mk('plan', '① 分批價 + 止蝕價', '卡片 AI 面板') +
      mk('stats', '③ 歷史統計（校準）', '20 日勝率／超額') +
      mk('breadth', '④ 大市廣度徽章', '') +
      mk('grade', '⑤ 統一門檻（重算 grade）', 'A≥70 B≥55 C≥40') +
      mk('chips', '⑥ 新 chip（優質／精選 15）', '') +
      '<div class="demo-split"></div>' +
      '<div class="demo-kpi">現時分佈：值得入手 <b>' + c.worth + '</b>　→　' +
      '優質 <b style="color:#34d399">' + c.premium + '</b> ／ 偏高 <b style="color:#fbbf24">' + c.high + '</b>' +
      '　·　可分批 <b>' + c.batch + '</b>　·　總數 ' + c.total + '</div>' +
      '<div class="demo-note">呢個係 demo：全部改動只喺瀏覽器注入，' +
      '官方 index.html／build_page.py 一個字都冇改。</div>' +
      '</div>';
    el.querySelectorAll('input[data-k]').forEach(function (inp) {
      inp.onchange = function () {
        var k = inp.dataset.k; ON[k] = inp.checked;
        if (k === 'chips') {
          document.querySelectorAll('.demo-chip').forEach(function (b) { b.style.display = ON.chips ? '' : 'none'; });
          if (!ON.chips && (FILTER === 'worthA' || FILTER === 'top15')) {
            FILTER = '10p';
            var d = document.querySelector('.chip[data-f="10p"]');
            document.querySelectorAll('.chip[data-f]').forEach(function (x) { x.classList.remove('on'); });
            if (d) d.classList.add('on');
          }
        }
        if (k === 'grade' && !ON.grade)
          document.querySelectorAll('#body .fvcard').forEach(function (c) { delete c.dataset.demoGrade; });
        if (k === 'breadth') paintBreadth();
        if (typeof draw === 'function') draw();
        paintConsole();
      };
    });
    var fold = el.querySelector('#demo-fold');
    if (fold) fold.onclick = function () {
      el.classList.toggle('demo-collapsed');
      fold.textContent = el.classList.contains('demo-collapsed') ? '＋' : '－';
    };
  }

  /* ---------- 注入 DOM + 樣式 ---------- */
  var CSS = '' +
    '.demo-plan{margin:6px 0 2px;padding:5px 8px;border-radius:6px;background:rgba(16,185,129,.10);' +
    'border:1px solid rgba(16,185,129,.35);font-size:10.5px;color:#0f766e;line-height:1.5}' +
    '.demo-stats{margin:4px 0 6px;padding:5px 8px;border-radius:6px;background:rgba(91,141,239,.10);' +
    'border:1px solid rgba(91,141,239,.35);font-size:10.5px;color:#1e40af;line-height:1.5}' +
    '.demo-dim{color:#64748b;font-size:.92em;font-weight:400;font-family:inherit}' +
    '#demo-console{position:fixed;left:12px;bottom:12px;z-index:99999;width:322px;' +
    'background:rgba(15,23,42,.96);color:#e2e8f0;border:1px solid #334155;border-radius:10px;' +
    'font:12px/1.5 -apple-system,"PingFang HK","Noto Sans HK",sans-serif;box-shadow:0 8px 24px rgba(0,0,0,.35)}' +
    '#demo-console .demo-hd{display:flex;justify-content:space-between;align-items:center;' +
    'padding:8px 12px;border-bottom:1px solid #334155;cursor:default}' +
    '#demo-console #demo-fold{cursor:pointer;padding:0 6px;color:#94a3b8}' +
    '#demo-console .demo-bd{padding:8px 12px 10px}' +
    '#demo-console.demo-collapsed .demo-bd{display:none}' +
    '.demo-row{display:flex;align-items:flex-start;gap:7px;padding:3px 0;cursor:pointer}' +
    '.demo-row input{margin-top:2px;accent-color:#10b981}' +
    '.demo-row i{margin-left:auto;font-style:normal;text-align:right;max-width:44%}' +
    '.demo-split{height:1px;background:#334155;margin:7px 0}' +
    '.demo-kpi{font-size:11px;color:#cbd5e1}' +
    '.demo-note{margin-top:6px;font-size:10px;color:#94a3b8;line-height:1.45}' +
    '#demo-breadth{position:fixed;right:12px;bottom:12px;z-index:99999;padding:8px 12px;' +
    'border-radius:10px;background:rgba(255,255,255,.97);border:1px solid #cbd5e1;' +
    'color:#0f172a;font:12px/1.5 -apple-system,"PingFang HK","Noto Sans HK",sans-serif;' +
    'box-shadow:0 6px 18px rgba(0,0,0,.12)}' +
    '.chip.demo-chip{border:1px dashed #10b981 !important;color:#047857 !important}';

  function inject() {
    var st = document.createElement('style'); st.textContent = CSS;
    document.head.appendChild(st);

    var con = document.createElement('div'); con.id = 'demo-console';
    document.body.appendChild(con);

    var br = document.createElement('div'); br.id = 'demo-breadth';
    document.body.appendChild(br);

    addChips();
    if (!ON.chips) document.querySelectorAll('.demo-chip').forEach(function (b) { b.style.display = 'none'; });
    paintConsole();
    paintBreadth();
  }

  function rerender() {
    if (typeof draw === 'function') { try { draw(); } catch (e) {} }
    applyGrade();
    paintConsole(); paintBreadth();
  }

  if (document.readyState === 'loading')
    document.addEventListener('DOMContentLoaded', function () { inject(); setTimeout(rerender, 60); });
  else { inject(); setTimeout(rerender, 60); }

  // 每次重繪（換 chip／排序）後補 grade
  var body = document.getElementById('body');
  if (body && window.MutationObserver) {
    new MutationObserver(function () { applyGrade(); }).observe(body, { childList: true });
  }
  window.__DEMO__ = { ON: ON, rerender: rerender, counts: counts };
})();
