// 喺 jsdom 實際執行生成頁面嘅 JavaScript：有任何錯誤或者清單空白就 fail，
// 唔好再出現「成頁空白但 workflow 照過」。
// 用法：node stockscope-jp-smoke.js stockscope-jp/index.html
const fs = require('fs');
const { JSDOM, VirtualConsole } = require('jsdom');

const errors = [];
const vc = new VirtualConsole();
vc.on('jsdomError', e => errors.push(String((e.detail && e.detail.stack) || e.message)));
vc.on('error', (...a) => errors.push(a.join(' ')));

const dom = new JSDOM(fs.readFileSync(process.argv[2], 'utf8'), {
  runScripts: 'dangerously',
  pretendToBeVisual: true,
  virtualConsole: vc,
  url: 'https://example.test/stockscope-jp/index.html',
});

setTimeout(() => {
  const w = dom.window;
  const d = w.document;
  const count = sel => d.querySelectorAll(sel).length;
  const check = (ok, msg) => { if (!ok) errors.push(msg); };
  try {
    const rows = w.__DATA__.rows;
    check(count('.fvcard') > 0, '預設版面冇任何股票卡');
    d.querySelector('.chip[data-f="all"]').click();
    check(count('.fvcard') === rows.length, `「全部」應該有 ${rows.length} 張卡`);
    check(count('#body .ai') === rows.length, 'AI 分析 panel 數目唔啱');
    d.querySelector('.viewtog button[data-v="table"]').click();
    check(count('#body tbody tr') === rows.length, '表格行數唔啱');
    w.openChart(rows[0].ticker);
    check(d.querySelector('#chart-modal .ai'), '彈出圖冇 AI 分析');
  } catch (e) {
    errors.push(String((e && e.stack) || e));
  }
  if (errors.length) {
    console.error(errors.slice(0, 5).join('\n'));
    process.exit(1);
  }
  console.log(`✅ 頁面 JavaScript 正常：${w.__DATA__.rows.length} 隻全部顯示`);
  w.close();
}, 500);
