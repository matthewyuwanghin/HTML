# StockScope JP — 日股版（獨立新站）

由 `https://matthewyuwanghin.github.io/HTML/stockscope/index.html` 嘅美股 StockScope **clone 出嚟嘅另一個網站**，改做日股版。

> ✅ **美股原站完全唔郁**：`stockscope/` 目錄、入面嘅 `index.html`、`data/`、`.github/workflows/stockscope.yml` 一律保持原狀。
> 日股版放喺新目錄 **`stockscope-jp/`**，兩邊各自有自己嘅資料同 workflow，唔會互相覆寫。

## 兩條 link

| 版本 | URL |
|---|---|
| 美股（保留） | https://matthewyuwanghin.github.io/HTML/stockscope/index.html |
| 日股（新） | https://matthewyuwanghin.github.io/HTML/stockscope-jp/index.html |

## 呢版包啲乜

- 完整 StockScope 深色網站：市場環境、評分、篩選、圖卡／表格、完整 K 線彈窗、回測、行業熱力圖。
- 8 維度形態評分、A–F 級別、流動性／時機／新鮮度／止蝕、風險回報、120 日籌碼分布、MACD、TDX 頂底、形態清單。
- 全部 193 隻真實日股（yfinance 1y/2y 歷史）+ `1306.T` 做市場基準。
- 中文公司名沿用原本 `JPStock Scan Pattern Website.py`。
- 照設定保留 `$` 同 Finviz 風格；冇轉 ¥／Yahoo Japan。
- Finviz 對 `.T` 圖唔可靠，所以用 `local_charts.py` 由真實 OHLC 畫 466×219 Finviz 式 WebP 圖。
- 頁尾有 link 返去美股版 StockScope；美股版頁尾唔會改。

## 檔案

- `index.html` — 完整日股網站
- `review.html` — review 檢查表
- `backtest_fallback.json` — 上次成功嘅日股回測／權重（萬一某日回測失敗就用呢份）
- `data/latest.json` — 日股評分資料
- `data/charts/*.webp` — 193 張 Finviz 式走勢圖
- `export_daily_jp.py` — 由 yfinance 計日股資料
- `export_daily.py` — StockScope 上游 helper（`_clean_row` / `_ohlc` / `_tdx_topbottom`）
- `local_charts.py` — 本機畫圖
- `app/` — 日股 universe／中文名／1306.T 基準
- `build_page.py`, `chart_render.js`, `macd_panel.js`, `tdx_panel.js` — 前端產生器（已直接輸出「全部日股」）
- **AI 分析（結論＋評分拆解＋利好利淡＋入場距離＋同類排名）** — 對齊美股版：圖表正下方顯示 AI 分析面板，包括總評結論（值得入手／可分批入手／觀望為主／暫避）、趨勢/動能/抗風險三軸評分條、▲ 利好與 ▼ 利淡重點、入場距離（止蝕/目標1/風報比）以及同類日股排名。
- **AI 分析對齊美股 v4**：股票卡 + 大圖 modal 都有；結論、趨勢／動能／抗風險分、利好／利淡、風險警示、形態 chips（中譯／首見年齡／pattern backtest）、MACD/MA50/RSI/60日突破/OBV 背離、同類排名、近 5 日量能、日股市場廣度與相對強弱、風險倉位換算。訊號勝率由 JP 193 隻自身 160 日 OHLC 回測，唔會引用美股統計。
- **形態／訊號歷史資料**：`data/pattern_state.json` 逐日追蹤形態持續日數；`backtest_signals.py` 產生 JP 專用 `data/signals_stats.json`，每日 workflow 先更新 stats 再 build。
- **注意**：「AI 分析」係技術指標規則式摘要（無 LLM 呼叫），僅供參考，唔係投資建議。
- **預設排序：形態數量（多→少）**，對齊美股版；篩選列有排序選擇器（形態數量／總分／股價／一日升跌／距高位／風險回報／日波幅／代號），表格標題亦可撳嚟排序。設定用 `ss_jp_sort` 獨立儲存，唔會同美股版互相干擾。
- **大資金／資金柱（龍頭之神）** — 對齊美股版：卡片 MACD／頂底下面有 `dragonPanel()`（紅色柱 + 黃色 5 日均線 + 「今／均線」數值），彈出大圖嘅 `chart_render.js` 亦加咗同一組柱；用 `ohlc.c/h/l` 即時計，唔使改 data pipeline。
- `app/i18n.py` — 原站嘅繁中翻譯字典；`build_page.py` 由佢抽出 45 個 `PATTERN_NAME` 做 `PATTERN_ZH`，形態清單全部顯示中文（資料本身保留英文 key，唔影響分組／回測）

## 重新產生

```bash
cd stockscope-jp
python3 -m pip install -r requirements.txt
EXPORT_DIR=$PWD/data python3 export_daily_jp.py --limit 0
EXPORT_DIR=$PWD/data python3 build_page.py
```

`build_page.py` 而家已經直接輸出「全部日股 · 形態評分」，**唔使再做事後字串取代**。

## GitHub 自動更新

- Workflow：`.github/workflows/stockscope-jp-daily.yml`（只此一個新檔；舊 `stockscope.yml` 唔改、唔停用）
- 排程：每日 15:37 HKT（`37 7 * * *` UTC，東證收市後），亦可手動 `workflow_dispatch`
- 收市前手動跑都安全：東京 16:00 之前會丟棄當日嘅 K 線（`app/quality.py`）
- 缺日：Yahoo 漏咗某日就先單隻重抓，再用舊快照補；補唔到就唔顯示一日升跌，卡上會標明
- 憑證：GitHub Actions 內建 `GITHUB_TOKEN` + `permissions: contents: write`，**唔需要 PAT**
- 動作：checkout → 裝 `stockscope-jp/requirements.txt` → `export_daily_jp.py --limit 0` → `backtest_signals.py` → `build_page.py` → 資料同 JavaScript 驗證 → **驗證 `stockscope/` 零改動** → 只 commit `stockscope-jp/index.html` + `stockscope-jp/data/` → push 去 `main`
- GitHub Pages：repo 已經係 Deploy from branch `main` / `/root`，新目錄會自動出現在 `/HTML/stockscope-jp/`

## 注意

- `trade.py` 嘅流動性門檻係日圓成交額（按 1 美元 ≈ 150 日圓換算）；顯示照用戶設定保留 `$`。
- 行業分類由 yfinance `info.sector` 抓，個別股票可能落入「其他」。
- Demo 用真實歷史，但只係研究／版面示範，唔係投資建議。

## 公司名稱（唔再 hard code）

以前中文公司名寫死喺 `app/universe.py` 嘅 `JP_COMPANY_NAMES`；而家改為三層解析（`app/names.py`）：

1. `data/names_zh.json` —— **可選** 中文名覆寫表（純資料，可以刪）
2. `data/names.json` —— 由供應商（yfinance `longName`/`shortName`）**自動抓**，會自動累積
3. ticker 本身 —— 兩樣都冇（例如啱啱上市、供應商未收錄）

**加新股票**：只需要將代號加入 `app/universe.py` 嘅 `DEFAULT_UNIVERSE`。
下次 `export_daily_jp.py` 會自動問供應商攞公司名、寫入 `data/names.json`（workflow 會一齊 commit），
**唔需要改任何 code，亦唔需要手動填中文名**。

想自己指定中文／自訂名（例如「トヨタ」→「豐田汽車」）：喺 `data/names_zh.json` 嘅 `names` 加一行就得，
冇加嘅會自動顯示供應商名稱。

手動查／補抓：

```bash
cd stockscope-jp
python3 -m app.names 7203.T 285A.T   # 查／補抓指定股票
python3 -m app.names --universe      # 補抓整個 universe
```
