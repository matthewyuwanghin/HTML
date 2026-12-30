/* ============================================================
   MACD 正訊號 篩選器 — DEMO overlay
   只會由 preview/macd-demo/serve.py 注入，production 完全冇呢個檔
   ------------------------------------------------------------
   注入點（serve.py 會改 HTML）：
     1) filtered() 開頭 → o = o.filter(__macdOk)
     2) draw()     開頭 → window.__SHOWN__ = rows.length
     3) </body> 前   → <script src="/_demo/macd.js">
   ============================================================ */
(function () {
  if (window.__MACDDEMO__) return;
  window.__MACDDEMO__ = 1;

  var MKEY = 'ss_macd_mode';    // off | strict | loose
  var PKEY = 'ss_macd_panel';   // '1' = 收起

  /* ---------- 1. 狀態 + 判斷邏輯 ---------- */
  var MODES = ['off', 'strict', 'loose'];
  var mode = 'strict';
  try { mode = localStorage.getItem(MKEY) || 'strict'; } catch (e) {}
  if (MODES.indexOf(mode) < 0) mode = 'strict';
  var lastOn = mode === 'off' ? 'strict' : mode;
  window.__MACDF__ = mode;

  function mhOf(r) {
    var mh = r && r.ohlc && r.ohlc.mh;
    return mh && mh.length ? mh : null;
  }
  /* MACD 柱狀（histogram）四態 */
  function macdState(r) {
    var mh = mhOf(r);
    if (!mh) return 'na';
    var cur = mh[mh.length - 1];
    if (cur == null || !isFinite(cur)) return 'na';
    var prev = mh.length > 1 ? mh[mh.length - 2] : null;
    if (cur > 0) return (prev == null || cur >= prev) ? 'bull' : 'cool';
    return (prev != null && cur > prev) ? 'impr' : 'bear';
  }
  window.__macdState = macdState;

  /* 回傳 true = 保留 */
  window.__macdOk = function (r, m) {
    var s = macdState(r);
    if (s === 'na') return true;                       // 冇 MACD 數據 → 唔好靜靜雞消失
    if (m === 'strict') return s === 'bull' || s === 'cool';  // 只留柱狀 > 0
    if (m === 'loose') return s !== 'bear';                    // 只剔「<0 且惡化」
    return true;
  };

  /* ---------- 2. 統計 ---------- */
  function allRows() {
    var d = window.__DATA__;
    if (!d || !d.rows) return [];
    return d.rows.filter(function (r) { return r.type !== 'index'; });
  }
  function stats() {
    var rs = allRows(), c = { bull: 0, cool: 0, impr: 0, bear: 0, na: 0 };
    for (var i = 0; i < rs.length; i++) { var s = macdState(rs[i]); if (c[s] == null) c[s] = 0; c[s]++; }
    var neg = c.impr + c.bear;
    return {
      n: rs.length, c: c, neg: neg,
      strictLeft: rs.length - neg,
      looseLeft: rs.length - c.bear
    };
  }

  /* ---------- 3. 版面 ---------- */
  var CSS = [
    '#macdChip.macd-on{background:rgba(91,141,239,.16);border-color:#5b8def;color:#9dbcfb}',
    '#macdChip .mcn{font-weight:800;margin-left:4px;opacity:.75}',
    '#macdPanel{position:fixed;left:12px;bottom:12px;z-index:150;width:266px;',
    ' background:var(--card,#fff);border:1px solid var(--line,#e2e8f0);border-radius:12px;',
    ' box-shadow:0 10px 30px rgba(15,23,42,.16);padding:10px 11px 11px;',
    ' font-family:inherit;color:var(--text,#0f172a);font-size:11.5px;line-height:1.5}',
    '#macdPanel .mp-hd{display:flex;align-items:center;gap:6px;font-weight:800;font-size:12px;margin-bottom:7px}',
    '#macdPanel .mp-hd b{font-size:9px;letter-spacing:.6px;padding:1px 5px;border-radius:5px;',
    ' background:rgba(91,141,239,.16);color:#3b6fd4;font-weight:800}',
    '#macdPanel .mp-hd .mp-min{all:unset;cursor:pointer;margin-left:auto;padding:0 5px;',
    ' color:var(--faint,#64748b);font-size:15px;line-height:1}',
    '#macdPanel .mp-modes{display:flex;gap:4px;margin-bottom:6px}',
    '#macdPanel .mp-modes button{flex:1;cursor:pointer;font-family:inherit;font-size:11px;font-weight:700;',
    ' padding:5px 2px;border-radius:7px;border:1px solid var(--line,#e2e8f0);',
    ' background:transparent;color:var(--muted,#475569);white-space:nowrap}',
    '#macdPanel .mp-modes button.on{background:rgba(91,141,239,.16);border-color:#5b8def;color:#3b6fd4}',
    '#macdPanel .mp-desc{color:var(--muted,#475569);font-size:10.5px;margin-bottom:6px}',
    '#macdPanel .mp-stat{background:var(--card2,#f8fafc);border:1px solid var(--line,#e2e8f0);',
    ' border-radius:8px;padding:5px 8px;font-size:11px;font-weight:650;margin-bottom:5px}',
    '#macdPanel .mp-stat em{font-style:normal;color:#dc2626;font-weight:800}',
    '#macdPanel .mp-note{color:var(--faint,#64748b);font-size:9.5px}',
    '#macdPanel.mp-mini{width:auto;padding:6px 10px;cursor:pointer}',
    '#macdPanel.mp-mini .mp-modes,#macdPanel.mp-mini .mp-desc,',
    '#macdPanel.mp-mini .mp-stat,#macdPanel.mp-mini .mp-note{display:none}',
    '#macdPanel.mp-mini .mp-hd{margin:0}',
    '@media (max-width:640px){#macdPanel{left:8px;right:8px;width:auto;bottom:8px;font-size:12px}}'
  ].join('\n');

  var DESC = {
    off: '唔過濾，同 production 一模一樣。',
    strict: '<b>嚴格</b>：只留柱狀 &gt; 0（強＋轉弱），柱狀 &lt; 0 全部濾走。',
    loose: '<b>寬鬆</b>：只剔「柱狀 &lt; 0 且繼續惡化」，保留「跌緊但回升」。'
  };

  function el(tag, cls, html) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (html != null) e.innerHTML = html;
    return e;
  }

  var style, chip, panel, statEl, descEl, minBtn;

  function injectCSS() {
    if (document.getElementById('macdDemoCSS')) return;
    style = el('style', null, CSS);
    style.id = 'macdDemoCSS';
    document.head.appendChild(style);
  }

  function buildChip() {
    var ref = document.querySelector('.chip[data-f="top15"]') ||
              document.querySelector('.chip[data-f]');
    if (!ref) return;
    chip = el('button', 'chip');
    chip.id = 'macdChip';
    chip.type = 'button';
    chip.title = 'MACD 柱狀（histogram）篩選：嚴格＝只留柱狀>0；寬鬆＝只剔<0且惡化';
    chip.innerHTML = 'MACD 篩選';
    chip.onclick = function () {
      apply(mode === 'off' ? lastOn : 'off');
    };
    ref.parentNode.insertBefore(chip, ref.nextSibling);
  }

  function buildPanel() {
    panel = el('div', '');
    panel.id = 'macdPanel';
    panel.innerHTML =
      '<div class="mp-hd"><span>MACD 篩選</span><b>DEMO</b>' +
        '<button class="mp-min" type="button" title="收起／展開">–</button></div>' +
      '<div class="mp-modes">' +
        '<button type="button" data-m="off">關閉</button>' +
        '<button type="button" data-m="strict">嚴格</button>' +
        '<button type="button" data-m="loose">寬鬆</button>' +
      '</div>' +
      '<div class="mp-desc"></div>' +
      '<div class="mp-stat"></div>' +
      '<div class="mp-note">※ 只係 demo，production 未改</div>';
    document.body.appendChild(panel);

    descEl = panel.querySelector('.mp-desc');
    statEl = panel.querySelector('.mp-stat');
    minBtn = panel.querySelector('.mp-min');

    panel.querySelectorAll('.mp-modes button').forEach(function (b) {
      b.onclick = function () { apply(b.dataset.m); };
    });
    minBtn.onclick = function (e) { e.stopPropagation(); toggleMini(); };
    panel.onclick = function () { if (panel.classList.contains('mp-mini')) toggleMini(); };

    var mini = false;
    try { mini = localStorage.getItem(PKEY) === '1'; } catch (e) {}
    if (mini) panel.classList.add('mp-mini');
    syncBtt();
  }

  function toggleMini() {
    var mini = !panel.classList.contains('mp-mini');
    panel.classList.toggle('mp-mini', mini);
    try { localStorage.setItem(PKEY, mini ? '1' : '0'); } catch (e) {}
    syncBtt();
  }

  /* 手機：panel 展開時，back-to-top 要升上去避開 */
  function syncBtt() {
    var btt = document.getElementById('btt');
    if (!btt || !panel) return;
    var openOnMobile = window.innerWidth <= 640 && !panel.classList.contains('mp-mini');
    btt.style.bottom = openOnMobile ? '150px' : '';
  }
  window.addEventListener('resize', syncBtt);

  /* ---------- 4. 更新畫面 ---------- */
  function paint() {
    if (chip) {
      chip.classList.toggle('macd-on', mode !== 'off');
      var t = mode === 'off' ? 'MACD 篩選' : (mode === 'strict' ? 'MACD 正訊號 ✓' : 'MACD 寬鬆 ✓');
      chip.innerHTML = t;
    }
    if (!panel) return;
    panel.querySelectorAll('.mp-modes button').forEach(function (b) {
      b.classList.toggle('on', b.dataset.m === mode);
    });
    descEl.innerHTML = DESC[mode];

    var s = stats();
    var shown = window.__SHOWN__;
    var head = (shown != null && isFinite(shown))
      ? '現時顯示 <b>' + shown + '</b> 隻'
      : '—';
    var tun = '';
    if (mode === 'strict' && shown != null && isFinite(shown)) {
      tun = '（全站嚴格後 ' + s.strictLeft + ' 隻）';
    } else if (mode === 'loose' && shown != null && isFinite(shown)) {
      tun = '（全站寬鬆後 ' + s.looseLeft + ' 隻）';
    }
    statEl.innerHTML = head + tun +
      '<br><span style="color:var(--faint,#64748b);font-weight:500">' +
      '全站 ' + s.n + ' 隻：嚴格剩 ' + s.strictLeft + '、寬鬆剩 ' + s.looseLeft + ' ｜' +
      '強 ' + s.c.bull + '／轉弱 ' + s.c.cool + '／<em>改善 ' + s.c.impr + '／惡化 ' + s.c.bear + '</em></span>';
  }
  window.__macdPaint = function () { paint(); };

  /* ---------- 5. 套用 ---------- */
  function rerender() {
    var b = document.querySelector('.chip.on[data-f]') || document.querySelector('.chip[data-f]');
    if (b) { b.click(); }          // 借 chip 嘅 click → 重新 draw()
    else { paint(); }
  }

  function apply(m) {
    if (MODES.indexOf(m) < 0) m = 'strict';
    mode = m;
    window.__MACDF__ = m;
    if (m !== 'off') lastOn = m;
    try { localStorage.setItem(MKEY, m); } catch (e) {}
    window.__SHOWN__ = null;
    paint();
    rerender();
  }

  /* ---------- 6. 開機 ---------- */
  function boot() {
    injectCSS();
    buildChip();
    buildPanel();
    /* 首次 draw 可能仍未計 filter，等 DOM 完成後再行一次 */
    setTimeout(function () {
      paint();
      if (mode !== 'off') { window.__SHOWN__ = null; rerender(); } else { paint(); }
    }, 60);
    setTimeout(paint, 1200);   // live 報價後再刷新統計
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
