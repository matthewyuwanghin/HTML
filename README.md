# HK dividend page: daily GitHub Actions updater

These files add a scheduled updater for `hk_dividen.html`:

- `.github/workflows/hk-dividend-update.yml` — runs daily at **11:07 Hong Kong time** (`03:07 UTC`) and can also be started manually in the Actions tab.
- `scripts/update_hk_dividend.py` — reads the ticker rows already in `hk_dividen.html`, requests Yahoo Finance chart data, refreshes the latest price and trailing-12-month dividend details, then writes the page.

## Important data note

Yahoo's public chart endpoint exposes recent prices and past dividend events, but not dependable declared future payouts. Therefore the page's “Forward” yield is updated as a **trailing-12-month proxy**, and the updater adds a visible note/title so it is not mistaken for a company forecast. For tickers Yahoo cannot retrieve, the previous row is retained. If fewer than 80% of the rows update, the script exits without writing the page so a partial refresh is not committed.

The scheduled workflow commits the refreshed `hk_dividen.html` back to the repository using GitHub's built-in Actions token. It does not need a personal access token. GitHub scheduled workflows can start later than the requested minute, so 11:07 is the schedule target, not a hard real-time guarantee. It runs on weekends too; the latest available market quote may then be the prior trading session.

## Install in the repository

Copy these paths into the root of `matthewyuwanghin/HTML`:

```text
.github/workflows/hk-dividend-update.yml
scripts/update_hk_dividend.py
```

Commit and push them to the repository's default branch (`main`). Then open **Actions → Update HK dividend page** and use **Run workflow** for the first manual test. The workflow requires Actions to be enabled and the repository setting **Settings → Actions → General → Workflow permissions** to allow workflows to write to the repository (or equivalent write access).

## Schedule conversion

Hong Kong is UTC+8 year-round:

```text
03:07 UTC = 11:07 HKT
cron: 7 3 * * *
```
