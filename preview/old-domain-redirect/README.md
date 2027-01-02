# 舊網域跳轉站（matthewyuwanghin.github.io/HTML → matthewyuyu.github.io/HTML）

## 背景：GitHub 本身唔會幫你 redirect

改咗 GitHub 用戶名（`matthewyuwanghin` → `matthewyuyu`）之後：

| 舊址 | 會唔會自動跳？ |
|---|---|
| `github.com/matthewyuwanghin/HTML`（repo 頁） | ✅ 會（GitHub 有 redirect，約 30 日～直到有人搶返個名） |
| `git clone / push` 舊 URL | ✅ 會 |
| **`matthewyuwanghin.github.io/HTML/...`（網站）** | ❌ **唔會** — GitHub 明確唔 redirect Pages 網域 |

所以舊網址一改用戶名就會 404，除非有人喺舊 host 放跳轉頁。

## 兩個做法

### 做法 1（已經做咗，喺主 repo）

`site_redirect.py` + 5 個 generator 已經喺每一頁 `<head>` 插入：

```html
<link rel="canonical" href="https://matthewyuyu.github.io/HTML/...">
<script data-old-host-redirect="1">…location.hostname 係舊 host 就 location.replace…</script>
```

- **新網域完全唔受影響**（host 唔係舊 host 就唔會做嘢）
- 如果 GitHub 舊 host 仲有殘留／日後有人用舊 host serve 你嘅 build，就會即刻跳去新網址
- 另外提供 `404.html`：新站任何打錯／舊深層連結都會顯示返正確入口

### 做法 2（唯一可以「復活」舊網址嘅方法）

GitHub 舊用戶名釋放之後，用**另一個 GitHub 帳號**註冊返 `matthewyuwanghin`：

1. 開新 GitHub 帳號（用另一個 email），用戶名填 `matthewyuwanghin`
   - 如果 GitHub 話已被保留／不可用，就代表搶唔返（通常要等一段時間）
2. 新開一個 **public repo，名一定要叫 `HTML`**（唔係 `matthewyuwanghin.github.io`，因為你要保住 `/HTML/...` 呢個路徑）
3. 將呢個 folder 嘅檔案 push 上去（已經準備好）：
   ```bash
   cd preview/old-domain-redirect
   git init -b main && git add -A && git commit -m "old domain redirect"
   git remote add origin https://github.com/matthewyuwanghin/HTML.git
   git push -u origin main
   ```
4. 該 repo → **Settings → Pages → Source: Deploy from a branch → main / (root)** → Save
5. 等 1 分鐘 → 舊網址全部復活：
   - `matthewyuwanghin.github.io/HTML/` → 跳去新首頁
   - `/HTML/stockscope/`、`/HTML/stockscope-jp/`、`/HTML/hk_dividen.html`、
     `/HTML/pattern_scan_report.html`、`/HTML/pattern_scan_report_1.html` → 逐頁跳
   - 其他任何舊路徑 → 由 `404.html` 接手，同樣跳去新網域同一路徑

每頁都係 `<script>location.replace("https://matthewyuyu.github.io" + location.pathname + …)</script>`
＋ `<noscript>` meta refresh fallback，所以連 query string / `#anchor` 都會保留。

## 提醒

- 舊帳號改名後，如果**你自己唔搶返**，任何人搶到都可以用你個舊名開站 → 建議盡快搶返（順便防釣魚）
- 搶返之後，舊 host 只係跳轉站，**唔好**再放真內容，避免同新站兩份內容（SEO duplicate）
- Google 收錄會慢慢更新；舊站跳轉 + 新站 `canonical` 雙管齊下就夠
