#!/usr/bin/env python3
"""Refresh the HK dividend table from Yahoo Finance chart data.

For each ticker already present in hk_dividen.html, refreshes the latest quoted
price, trailing-12-month cash dividends, dividend count, yields, and the recent
12-month dividend history. The "Forward" yield is explicitly a trailing-data
proxy; Yahoo's public chart endpoint does not provide a reliable declared
forward dividend forecast.
"""
from __future__ import annotations

import concurrent.futures
import datetime as dt
import html
import re
import sys
import time
from pathlib import Path
from typing import Any

import requests
from bs4 import BeautifulSoup

HTML_PATH = Path("hk_dividen.html")
YAHOO_CHART = "https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
USER_AGENT = "Mozilla/5.0 (compatible; HKDividendUpdater/1.0)"
HKT = dt.timezone(dt.timedelta(hours=8))
LOOKBACK_SECONDS = 365 * 24 * 60 * 60
MAX_WORKERS = 4


def parse_symbol(raw: str) -> str:
    """Turn an HKEX code into Yahoo's 4-digit HK ticker notation."""
    digits = re.sub(r"\D", "", raw)
    if not digits:
        raise ValueError(f"Cannot parse HK ticker from {raw!r}")
    return f"{int(digits):04d}.HK"


def get_yahoo_data(symbol: str) -> dict[str, Any]:
    ticker = parse_symbol(symbol)
    last_error: Exception | None = None
    for attempt in range(4):
        try:
            response = requests.get(
                YAHOO_CHART.format(ticker=ticker),
                params={"range": "1y", "interval": "1d", "events": "dividends,splits"},
                headers={"User-Agent": USER_AGENT},
                timeout=25,
            )
            if response.status_code in (429, 500, 502, 503, 504):
                raise requests.HTTPError(f"Yahoo returned HTTP {response.status_code}")
            response.raise_for_status()
            payload = response.json().get("chart", {})
            if payload.get("error"):
                raise RuntimeError(str(payload["error"]))
            result = (payload.get("result") or [None])[0]
            if not result:
                raise RuntimeError("Yahoo returned no chart result")

            meta = result.get("meta", {})
            quotes = result.get("indicators", {}).get("quote", [{}])[0]
            closes = [v for v in (quotes.get("close") or []) if isinstance(v, (int, float))]
            price = meta.get("regularMarketPrice") or (closes[-1] if closes else None)
            if not price or price <= 0:
                raise RuntimeError("No usable latest price")

            cutoff = int(time.time()) - LOOKBACK_SECONDS
            events = result.get("events", {}).get("dividends", {})
            dividends: list[tuple[int, float]] = []
            for event in events.values():
                stamp = int(event.get("date", 0))
                amount = float(event.get("amount", 0) or 0)
                if stamp >= cutoff and amount > 0:
                    dividends.append((stamp, amount))
            dividends.sort()
            return {
                "price": float(price),
                "dividends": dividends,
                "ticker": ticker,
            }
        except Exception as exc:  # retry transient network / throttling errors
            last_error = exc
            if attempt < 3:
                time.sleep(1.5 * (2 ** attempt))
    raise RuntimeError(f"{ticker}: {last_error}")


def money(value: float) -> str:
    return f"{value:.6f}".rstrip("0").rstrip(".") or "0"


def set_span_text(cell, class_name: str, value: str, *, classes: list[str] | None = None) -> None:
    span = cell.find("span", class_=lambda c: c and class_name in c.split())
    if span is None:
        span = cell.find("span")
    if span is None:
        span = BeautifulSoup("<span></span>", "html.parser").span
        cell.append(span)
    if classes is not None:
        span["class"] = classes
    span.string = value


def refresh_row(row, symbol: str, data: dict[str, Any]) -> None:
    cells = row.find_all("td", recursive=False)
    if len(cells) < 7:
        raise RuntimeError(f"Unexpected table row for {symbol}: {len(cells)} cells")

    price = data["price"]
    dividends: list[tuple[int, float]] = data["dividends"]
    total = sum(amount for _, amount in dividends)
    frequency = len(dividends)
    ttm_yield = 100.0 * total / price if price else 0.0

    cells[1]["data-value"] = f"{price:.6f}"
    set_span_text(cells[1], "price", f"${price:,.2f}")

    cells[2]["data-value"] = f"{total:.8f}"
    set_span_text(cells[2], "dps-annual", f"${money(total)}")

    cells[3]["data-value"] = str(frequency)
    set_span_text(cells[3], "freq", str(frequency))

    cells[4]["data-value"] = f"{ttm_yield:.6f}"
    set_span_text(cells[4], "ttm-yield", f"{ttm_yield:.2f}%", classes=["ttm-yield"])

    # Yahoo's public chart endpoint gives payment history, not a declared forward
    # payout forecast. Use TTM as a transparent proxy rather than leave a stale value.
    cells[5]["data-value"] = f"{ttm_yield:.6f}"
    set_span_text(cells[5], "forward-yield", f"{ttm_yield:.2f}%", classes=["forward-yield"])
    fwd_span = cells[5].find("span", class_="forward-yield")
    if fwd_span is not None:
        fwd_span["title"] = "估算代理：沿用過去12個月實際派息；不是公司已宣派的未來股息。"

    schedule = cells[6].find(class_="schedule-container")
    if schedule is None:
        schedule = BeautifulSoup('<div class="schedule-container"></div>', "html.parser").div
        cells[6].append(schedule)
    schedule.clear()
    if dividends:
        for stamp, amount in dividends:
            month = dt.datetime.fromtimestamp(stamp, HKT)
            item = BeautifulSoup(
                '<div class="schedule-item"><span class="year-month"></span> '
                '<span class="amount"></span></div>',
                "html.parser",
            ).div
            item.select_one(".year-month").string = f"{month.year % 100:02d}年{month.month}月"
            item.select_one(".amount").string = f"${money(amount)}"
            schedule.append(item)
    else:
        no_div = BeautifulSoup('<div class="schedule-item">無派息記錄</div>', "html.parser").div
        schedule.append(no_div)


def main() -> int:
    if not HTML_PATH.exists():
        print(f"ERROR: {HTML_PATH} not found in the repository root", file=sys.stderr)
        return 2

    original = HTML_PATH.read_text(encoding="utf-8")
    soup = BeautifulSoup(original, "html.parser")
    tbody = soup.find(id="tableBody")
    if tbody is None:
        print("ERROR: could not find #tableBody in hk_dividen.html", file=sys.stderr)
        return 2
    rows = tbody.find_all("tr", recursive=False)
    jobs: list[tuple[Any, str]] = []
    for row in rows:
        cells = row.find_all("td", recursive=False)
        if cells:
            symbol = cells[0].get("data-value", "").strip()
            if symbol:
                jobs.append((row, symbol))
    if not jobs:
        print("ERROR: no stock rows found", file=sys.stderr)
        return 2

    successes = failures = 0
    errors: list[str] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = {pool.submit(get_yahoo_data, symbol): (row, symbol) for row, symbol in jobs}
        for future in concurrent.futures.as_completed(futures):
            row, symbol = futures[future]
            try:
                data = future.result()
                refresh_row(row, symbol, data)
                successes += 1
            except Exception as exc:
                failures += 1
                errors.append(str(exc))

    # Do not publish a partially refreshed table if Yahoo is broadly unavailable.
    if successes < max(1, int(len(jobs) * 0.80)):
        print(f"ERROR: only {successes}/{len(jobs)} tickers updated; refusing to write HTML", file=sys.stderr)
        for error in errors[:20]:
            print(f"  - {error}", file=sys.stderr)
        return 1

    # Make the limitations of the forward-yield proxy visible on the page.
    footer = soup.find(class_="footer")
    if footer is not None and not footer.find(id="forwardYieldNotice"):
        notice = soup.new_tag("p", id="forwardYieldNotice")
        notice.string = "Forward 股息率為過去12個月派息的估算代理，並非公司已宣派的未來股息。"
        footer.append(notice)

    rendered = str(soup)
    if rendered != original:
        HTML_PATH.write_text(rendered, encoding="utf-8")
    print(f"Updated {successes}/{len(jobs)} HK tickers; {failures} failed. Wrote {HTML_PATH}.")
    if errors:
        print("First errors:")
        for error in errors[:10]:
            print(f"  - {error}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
