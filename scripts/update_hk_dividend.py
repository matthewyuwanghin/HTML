#!/usr/bin/env python3
"""Build a searchable HKEX full-securities directory with dividend data where relevant.

Source universe: HKEX's official List of Securities workbook. Price/dividend
history for ordinary equity, REIT and exchange-traded products: Yahoo Finance
chart endpoint. Other products (bonds, derivative warrants, CBBCs, etc.) stay in
this directory but have dividend fields marked not applicable.
"""

from __future__ import annotations

# --- 舊網域 → 新網域跳轉（見 repo root site_redirect.py）---
import os as _os_r, sys as _sys_r
_here_r = _os_r.path.dirname(_os_r.path.abspath(__file__))
for _p_r in (_here_r, _os_r.path.dirname(_here_r)):
    if _os_r.path.isfile(_os_r.path.join(_p_r, "site_redirect.py")):
        _sys_r.path.insert(0, _p_r)
        break
from site_redirect import apply_redirect as _apply_redirect
# --- end ---

import concurrent.futures
import datetime as dt
import html
import io
import json
import re
import sys
import time
from pathlib import Path
from typing import Any

import requests
from openpyxl import load_workbook

OUTPUT = Path("hk_dividen.html")
HKEX_XLSX = "https://www.hkex.com.hk/chi/services/trading/securities/securitieslists/ListOfSecurities_c.xlsx"
YAHOO_CHART = "https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
HKT = dt.timezone(dt.timedelta(hours=8))
LOOKBACK = 365 * 24 * 60 * 60
MAX_WORKERS = 8
USER_AGENT = "Mozilla/5.0 (compatible; HKEX-Securities-Directory/1.0)"


def clean(value: Any) -> str:
    return "" if value is None else str(value).strip()


def parse_expiry(value: Any) -> dt.date | None:
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    text = clean(value)
    if not text:
        return None
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return dt.datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    return None


def load_hkex_universe() -> list[dict[str, Any]]:
    response = requests.get(HKEX_XLSX, headers={"User-Agent": USER_AGENT}, timeout=60)
    response.raise_for_status()
    wb = load_workbook(io.BytesIO(response.content), data_only=True, read_only=True)
    ws = wb["ListOfSecurities"] if "ListOfSecurities" in wb.sheetnames else wb.active
    # HKEX's workbook currently has a short declared dimension despite longer row data.
    ws.reset_dimensions()
    today = dt.datetime.now(HKT).date()
    results: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row in ws.iter_rows(min_row=4, values_only=True):
        if not row or len(row) < 4:
            continue
        raw_code, raw_name, raw_category, raw_subcategory = row[:4]
        code = re.sub(r"\D", "", clean(raw_code))
        name = clean(raw_name)
        category = clean(raw_category)
        subcategory = clean(raw_subcategory)
        if not code or not name or not category:
            continue
        expiry = parse_expiry(row[6] if len(row) > 6 else None)
        # Omit instruments whose listed expiry date has already passed.
        if expiry and expiry < today:
            continue
        key = f"{code}|{name}|{category}"
        if key in seen:
            continue
        seen.add(key)
        quote_eligible = (
            category == "股本"
            or category == "房地產投資信託基金"
            or category == "交易所買賣產品"
        )
        results.append({
            "code": code,
            "name": name,
            "category": category,
            "subcategory": subcategory,
            "expiry": expiry.isoformat() if expiry else "",
            "quoteEligible": quote_eligible,
        })
    wb.close()
    if len(results) < 10000:
        raise RuntimeError(f"HKEX workbook returned only {len(results)} active records; refusing to replace the page")
    return results


def yahoo_ticker(code: str) -> str:
    return f"{int(code):04d}.HK"


def fetch_quote(code: str) -> dict[str, Any]:
    ticker = yahoo_ticker(code)
    last_error: Exception | None = None
    for attempt in range(4):
        try:
            response = requests.get(
                YAHOO_CHART.format(ticker=ticker),
                params={"range": "1y", "interval": "1d", "events": "dividends,splits"},
                headers={"User-Agent": USER_AGENT},
                timeout=20,
            )
            if response.status_code in (429, 500, 502, 503, 504):
                raise requests.HTTPError(f"HTTP {response.status_code}")
            response.raise_for_status()
            chart = response.json().get("chart", {})
            if chart.get("error"):
                raise RuntimeError(str(chart["error"]))
            result = (chart.get("result") or [None])[0]
            if not result:
                raise RuntimeError("empty Yahoo chart")
            meta = result.get("meta", {})
            quote = (result.get("indicators", {}).get("quote") or [{}])[0]
            closes = [x for x in (quote.get("close") or []) if isinstance(x, (int, float)) and x > 0]
            price = meta.get("regularMarketPrice") or (closes[-1] if closes else None)
            if not price or float(price) <= 0:
                raise RuntimeError("no usable price")
            cutoff = int(time.time()) - LOOKBACK
            events: list[dict[str, Any]] = []
            for event in result.get("events", {}).get("dividends", {}).values():
                stamp = int(event.get("date", 0))
                amount = float(event.get("amount", 0) or 0)
                if stamp >= cutoff and amount > 0:
                    events.append({"date": stamp, "amount": amount})
            events.sort(key=lambda x: x["date"])
            return {"price": float(price), "dividends": events, "ticker": ticker, "available": True}
        except Exception as exc:
            last_error = exc
            if attempt < 3:
                time.sleep(1.5 * (2 ** attempt))
    return {"price": None, "dividends": None, "ticker": ticker, "available": False, "error": str(last_error)}


def enrich_quotes(securities: list[dict[str, Any]], skip_quotes: bool = False) -> tuple[int, int]:
    eligible = [s for s in securities if s["quoteEligible"]]
    for s in securities:
        s["quote"] = None
    if skip_quotes:
        return 0, len(eligible)

    unique_codes = sorted({s["code"] for s in eligible})
    quote_by_code: dict[str, dict[str, Any]] = {}
    completed = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        future_map = {pool.submit(fetch_quote, code): code for code in unique_codes}
        for future in concurrent.futures.as_completed(future_map):
            code = future_map[future]
            try:
                quote_by_code[code] = future.result()
            except Exception as exc:
                quote_by_code[code] = {"available": False, "price": None, "dividends": None, "error": str(exc)}
            completed += 1
            if completed % 250 == 0:
                print(f"Fetched quotes for {completed}/{len(unique_codes)} eligible codes", flush=True)
    for security in eligible:
        security["quote"] = quote_by_code.get(security["code"])
    available = sum(1 for q in quote_by_code.values() if q.get("available"))
    return available, len(unique_codes)


def cycle_regular_dps(dividends: list[dict[str, Any]], price: float) -> tuple[float, int, float, set[int]]:
    """計「經常性派息」：最近一個完整派息週期嘅派息總和，剔走偵測到嘅特別息。

    背景：Yahoo 事件日期係除淨日；過去 365 日直接相加會喺邊界重疊
    （例如半年派一次、喺 12 個月窗口入面會錄到 3 次），息率會高估。
    * 派息週期：由相鄰事件間隔中位數推斷每年派幾多次（1–12）。
    * 特別息：金額大過其他派息中位數 3.5 倍以上，視為一次性，剔出息率。
    回傳 (經常性 DPS, 每年次數, 剔走嘅特別息總額, 特別息喺 dividends 嘅 index 集合)。
    """
    import statistics as _st
    if not dividends:
        return 0.0, 1, 0.0, set()
    evs = sorted(dividends, key=lambda x: x["date"])
    amounts = [float(x["amount"]) for x in evs]
    per_year = 1
    if len(evs) >= 2:
        gaps = [(evs[i + 1]["date"] - evs[i]["date"]) / 86400.0 for i in range(len(evs) - 1)]
        med_gap = _st.median(gaps)
        if med_gap and med_gap > 0:
            per_year = max(1, min(12, int(round(365.0 / med_gap))))
    special_idx: set[int] = set()
    if len(amounts) >= 4:
        for i, amt in enumerate(amounts):
            others = [a for j, a in enumerate(amounts) if j != i]
            med_other = _st.median(others)
            if med_other > 0 and amt > 3.5 * med_other:
                special_idx.add(i)
    regular = [(i, a) for i, a in enumerate(amounts) if i not in special_idx]
    if not regular:
        regular = list(enumerate(amounts))
        special_idx = set()
    selected = regular[-per_year:] if per_year else regular
    dps = sum(a for _, a in selected)
    specials_total = sum(amounts[i] for i in special_idx)
    return dps, per_year, specials_total, special_idx


def compact_rows(securities: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for s in securities:
        q = s.get("quote")
        price = q.get("price") if q and q.get("available") else None
        dividends = q.get("dividends") if q and q.get("available") else None
        specials_total = 0.0
        one_off = False
        if dividends is not None and price:
            dps, _per_year, specials_total, _special_idx = cycle_regular_dps(dividends, price)
            yld = 100.0 * dps / price
            _sorted = sorted(dividends, key=lambda x: x["date"])
            schedule = [
                {
                    "date": dt.datetime.fromtimestamp(x["date"], HKT).strftime("%Y-%m-%d"),
                    "month": dt.datetime.fromtimestamp(x["date"], HKT).strftime("%y年%-m月"),
                    "amount": x["amount"],
                    **({"special": True} if i in _special_idx else {}),
                }
                for i, x in enumerate(_sorted)
            ]
            freq: int | None = min(_per_year, len(schedule) - len(_special_idx))
            latest_date = schedule[-1]["date"] if schedule else ""
            one_off = len(_sorted) == 1 and yld > 30.0
        elif q and q.get("available"):
            dps, yld, schedule, freq, latest_date = 0.0, 0.0, [], 0, ""
        else:
            dps = yld = freq = None
            schedule, latest_date = None, ""
        _tot = (dps or 0) + (specials_total or 0)
        if yld is not None and yld >= 40.0:
            warn = "息率 ≥40%，絕大多數係一次性／特別息，唔好當年年有"
        elif specials_total and _tot > 0 and specials_total / _tot >= 0.5:
            warn = "派息有一半以上係特別息"
        elif one_off:
            warn = "上市以來只派過一次息，未必年年有"
        elif specials_total:
            warn = "派息含特別息"
        else:
            warn = ""
        rows.append({
            "code": s["code"],
            "name": s["name"],
            "category": s["category"],
            "subcategory": s["subcategory"],
            "expiry": s["expiry"],
            "price": round(price, 6) if price is not None else None,
            "dps": round(dps, 8) if dps is not None else None,
            "freq": freq,
            "yield": round(yld, 4) if yld is not None else None,
            "latestDate": latest_date,
            "specials": round(specials_total, 6) if specials_total else 0,
            "oneOff": one_off,
            "warn": warn,
            "schedule": schedule,
            "notApplicable": not s["quoteEligible"],
        })
    return rows


def build_html(rows: list[dict[str, Any]], quote_ok: int, quote_total: int, asof: str) -> str:
    # Display only securities with a valid price and at least one recorded cash dividend.
    # This removes non-applicable instruments, quote failures, and zero-dividend rows.
    rows = [
        row for row in rows
        if not row["notApplicable"] and row["price"] is not None
        and row["dps"] is not None and row["dps"] > 0
        and row["latestDate"] and row["schedule"]
    ]
    rows.sort(key=lambda row: (row["latestDate"], row["yield"] or 0), reverse=True)
    data = json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
    # Keep the embedded JSON safe from closing the script element.
    data = data.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    template = r'''<!doctype html>
<html lang="zh-HK"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>港股有實際派息證券｜最新除淨日排序</title>
<style>
:root{color-scheme:dark;--bg:#111827;--panel:#1f2937;--line:#374151;--muted:#aab4c3;--green:#4ade80;--gold:#fbbf24;--blue:#93c5fd}*{box-sizing:border-box}body{margin:0;background:var(--bg);color:#f3f4f6;font:15px/1.5 system-ui,-apple-system,"Microsoft JhengHei",sans-serif}main{max-width:1500px;margin:auto;padding:22px 14px}h1{text-align:center;color:var(--green);font-size:clamp(1.45rem,4vw,2rem);margin:0 0 4px}.subtitle{text-align:center;color:var(--muted);margin:0 0 14px}.notice{background:#352b13;border:1px solid #6e581c;color:#ffe6a0;border-radius:9px;padding:10px 12px;margin:12px auto;max-width:1050px;font-size:.92rem}.stats{display:flex;justify-content:center;gap:18px;flex-wrap:wrap;color:var(--blue);margin:14px 0}.controls{display:grid;grid-template-columns:minmax(220px,1fr) minmax(180px,270px) auto;gap:10px;max-width:1050px;margin:16px auto}.controls input,.controls select,.controls button{width:100%;border:1px solid #526078;border-radius:8px;padding:11px 12px;background:var(--panel);color:#fff;font-size:1rem}.controls button{cursor:pointer;background:#174d36;border-color:#267650}.hint{text-align:center;color:var(--muted);font-size:.85rem;margin:8px 0}.table-wrap{overflow:auto;border:1px solid var(--line);border-radius:10px;background:#151e2c}table{border-collapse:collapse;width:100%;min-width:1080px}th,td{padding:9px 10px;border-bottom:1px solid #2b3545;text-align:left;vertical-align:top}th{background:#202c3b;color:var(--green);position:sticky;top:0;white-space:nowrap}td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}.code{color:#a5b4fc;font-weight:700;white-space:nowrap}.category{color:#d1d5db}.muted{color:var(--muted)}.yield{color:var(--green);font-weight:700}.expiry{white-space:nowrap}.pager{display:flex;align-items:center;justify-content:center;gap:10px;margin:16px 0}.pager button{padding:8px 14px;border:1px solid #526078;border-radius:7px;background:var(--panel);color:#fff;cursor:pointer}.pager button:disabled{opacity:.4;cursor:not-allowed}.footer{text-align:center;color:var(--muted);font-size:.82rem;margin:20px 0}.empty{text-align:center;color:var(--muted);padding:30px}@media(max-width:720px){main{padding:14px 8px}.controls{grid-template-columns:1fr}.stats{gap:8px;font-size:.9rem}}
</style></head><body><main>
<h1>有實際派息資料的港股／ETF／REIT</h1><p class="subtitle">只顯示有現價及過去12個月實際派息紀錄的證券</p>
<div class="notice">已從港交所全證券名單檢查股票、ETF／交易所買賣產品及 REIT；只保留 Yahoo Finance 成功提供現價、且近12個月有實際派息的項目。無派息、報價缺漏、債券、權證及牛熊證等不適用項目會自動排除。排序按最近一次除淨日期由新至舊。頁面日期全部為除淨日（ex-dividend date），並非實際派息／付款日，實際派息日以公司公告為準。</div>
<div class="stats"><span id="totalLabel">有資料的派息證券：__ROW_COUNT__</span><span id="quoteLabel">成功報價代號：__QUOTE_OK__/__QUOTE_TOTAL__</span><span id="dateLabel">更新：__ASOF__</span></div>
<div class="controls"><input id="search" type="search" placeholder="搜尋代號 / 中文或英文名稱 / 類別，例如 0005、滙豐、債券"><select id="category"><option value="">所有類別</option></select><button id="clear">清除搜尋</button></div>
<p class="hint">預設按「最近除淨日」由新至舊排列；同日項目再按週期收息率由高至低。收息率按最近一個派息週期嘅經常性派息計（剔走偵測到嘅特別息）；† 表示息率含可能一次性因素（特別息／只派過一次／息率 ≥40%），息率未必持續；將滑鼠放喺黃色息率上面可以睇到原因。每頁顯示 100 項。</p>
<div class="table-wrap"><table><thead><tr><th>代號</th><th>名稱</th><th>類別／子類別</th><th>最新除淨日</th><th class="num">現價</th><th class="num">經常性派息（週期）</th><th class="num">派息次數（週期）</th><th class="num">週期收息率</th><th>過去12月除淨日程</th></tr></thead><tbody id="body"></tbody></table></div>
<div id="empty" class="empty" hidden>搵唔到符合條件嘅證券。</div>
<div class="pager"><button id="prev">上一頁</button><span id="pageLabel">—</span><button id="next">下一頁</button></div>
<div class="footer">證券名單來源：HKEX List of Securities。收息率 = 最近一個派息週期嘅經常性派息 ÷ 現價（偵測到嘅特別息會剔除並喺日程標示「特別息」）；日期為除淨日，非實際派息日；僅供參考，不構成投資建議。名單於 __ASOF__ 更新。Yahoo Finance 公開圖表資料未必涵蓋全部證券。</div>
</main><script>
const ALL=__DATA__;
const PAGE_SIZE=100;let page=0;let sortDesc=true;
const search=document.getElementById('search'), category=document.getElementById('category'), body=document.getElementById('body');
const categories=[...new Set(ALL.map(x=>x.category))].sort((a,b)=>a.localeCompare(b,'zh-HK'));
for(const c of categories){const o=document.createElement('option');o.value=c;o.textContent=c;category.appendChild(o)}
document.getElementById('totalLabel').textContent=`有資料的派息證券：${ALL.length.toLocaleString()}`;
document.getElementById('quoteLabel').textContent=`成功取得報價代號：__QUOTE_OK__/__QUOTE_TOTAL__`;
function esc(s){return String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function money(v){return v==null?'—':'$'+Number(v).toFixed(2)}
function fmt(v){return v==null?'—':'$'+Number(v).toFixed(6).replace(/0+$/,'').replace(/\.$/,'')}
function render(){const q=search.value.trim().toLowerCase(),c=category.value;let list=ALL.filter(x=>(!c||x.category===c)&&(!q||`${x.code} ${x.name} ${x.category} ${x.subcategory}`.toLowerCase().includes(q)));
list.sort((a,b)=>{const d=(b.latestDate||'').localeCompare(a.latestDate||'');return d||((b.yield||0)-(a.yield||0))});
const pages=Math.max(1,Math.ceil(list.length/PAGE_SIZE));page=Math.min(page,pages-1);const start=page*PAGE_SIZE,shown=list.slice(start,start+PAGE_SIZE);body.innerHTML=shown.map(x=>{let sched=x.schedule==null?(x.notApplicable?'不適用':'未取得'):x.schedule.length?x.schedule.map(v=>`${esc(v.month)} $${Number(v.amount).toFixed(6).replace(/0+$/,'').replace(/\.$/,'')}${v.special?'（特別息）':''}`).join('<br>'):'無派息記錄';let na=x.notApplicable;return `<tr><td class="code">${esc(x.code.padStart(4,'0'))}</td><td>${esc(x.name)}</td><td class="category">${esc(x.category)}${x.subcategory?'<br><span class="muted">'+esc(x.subcategory)+'</span>':''}</td><td class="expiry">${esc(x.latestDate||'—')}</td><td class="num">${na?'不適用':x.price==null?'未取得':money(x.price)}</td><td class="num">${na?'不適用':x.dps==null?'未取得':fmt(x.dps)}</td><td class="num">${na?'—':x.freq==null?'—':x.freq}</td><td class="num yield"${(!na&&x.warn)?' title="'+esc(x.warn)+'" style="color:#fbbf24"':''}>${na?'不適用':x.yield==null?'未取得':x.yield.toFixed(2)+'%'+((x.specials>0||x.oneOff||x.warn)?'†':'')}</td><td>${sched}</td></tr>`}).join('');
document.getElementById('empty').hidden=list.length!==0;document.getElementById('pageLabel').textContent=`第 ${page+1} / ${pages} 頁 · 共 ${list.length.toLocaleString()} 項`;document.getElementById('prev').disabled=page<=0;document.getElementById('next').disabled=page>=pages-1;
}
search.addEventListener('input',()=>{page=0;render()});category.addEventListener('change',()=>{page=0;render()});document.getElementById('clear').onclick=()=>{search.value='';category.value='';page=0;render()};document.getElementById('prev').onclick=()=>{page--;render()};document.getElementById('next').onclick=()=>{page++;render()};
render();
</script></body></html>'''
    return (template.replace("__DATA__", data)
            .replace("__ASOF__", html.escape(asof))
            .replace("__QUOTE_OK__", str(quote_ok))
            .replace("__QUOTE_TOTAL__", str(quote_total))
            .replace("__ROW_COUNT__", str(len(rows))))


def main() -> int:
    skip_quotes = "--skip-quotes" in sys.argv[1:]
    asof = dt.datetime.now(HKT).strftime("%Y-%m-%d %H:%M HKT")
    try:
        securities = load_hkex_universe()
        print(f"Loaded {len(securities)} active HKEX securities", flush=True)
        quote_ok, quote_total = enrich_quotes(securities, skip_quotes=skip_quotes)
        rows = compact_rows(securities)
        content = build_html(rows, quote_ok, quote_total, asof)
        content = _apply_redirect(content, "hk_dividen.html")
        OUTPUT.write_text(content, encoding="utf-8")
        print(f"Wrote {OUTPUT}: {len(rows)} rows; quote coverage {quote_ok}/{quote_total} eligible codes", flush=True)
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
