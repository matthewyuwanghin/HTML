# MACD 負訊號 filter — DEMO

> **狀態：已上 production（PR #39／#40／#41）。最終定義＝「柱狀 histogram < 0」（同本 demo 一致）。**

**未上 production。** 只加一個 chip，冇其他改動。

## 點跑

```bash
python3 preview/macd-demo/serve.py      # → http://localhost:8099
```

## 呢個 demo 做咗啲乜

`serve.py` 讀現成 build 好嘅 `stockscope/index.html`、`stockscope-jp/index.html`，
**只喺記憶體**改兩處（唔會寫入任何檔案）：

| # | 位置 | 改動 |
|---|---|---|
| 1 | 工具列（「精選 15」右邊） | 插入 `<button class="chip" data-f="macdneg">MACD 負訊號 <b>83</b></button>` |
| 2 | `filtered()` | 加 `else if(FILTER==='macdneg') o = o.filter(柱狀 < 0)` |

因為係原生 `data-f` chip，所以行為同其他 chip 完全一樣：

- 單選；撳「全部」「值得入手」等就轉走
- 選擇記入 `localStorage`（`ss_filter='macdneg'`），refresh 後仍然停喺呢個 chip
- 卡片／表格兩個 view 都生效，排序照用
- chip 上嘅數字 = 今日負訊號隻數（`serve.py` 每次由 `latest.json` 即時計）

## 定義

**MACD 負訊號 = MACD 線低於訊號線（柱狀 histogram < 0）**，包括：

- 「改善」：柱狀仍然負但回升
- 「惡化」：柱狀負而且繼續跌

如果你想用「MACD 線 < 0」而唔係「柱狀 < 0」，改一行就得。

## 今日數字（2026-12-30 收市）

| | 負訊號合計 | 改善 | 惡化 | 全站 |
|---|---|---|---|---|
| 美股 | 83 | 41 | 42 | 441 |
| 日股 | 61 | 41 | 20 | 193 |

## QA（jsdom 自動測，兩個站各 10/10 pass）

- chip 存在、位置正確（「精選 15」之後）、on 樣式正常
- 撳落去只出柱狀 < 0 嘅股票（美股 83、日股 61，違規 0 張）
- 表格 view 一樣只出負訊號（tr = 83 / 61）
- 撳「全部」可以離開（442 / 193 行）
- 再撳返 chip → 回復負訊號列表
- `localStorage.ss_filter === 'macdneg'`

## 對照

- `/_prod/us`、`/_prod/jp`：同一份 HTML，但冇注入 chip

## 如果之後要上 production

兩個 `build_page.py`（`stockscope/`、`stockscope-jp/`）：

1. chip 區 `data-f="top15"` 之後加 `<button class="chip" data-f="macdneg">MACD 負訊號</button>`
2. `filtered()` 加一條 `else if(FILTER==='macdneg')` 分支（同上）
3. 數字顯示可在 build 時計（`build_page.py` 已經有全部 rows）或寫成純文字 chip
