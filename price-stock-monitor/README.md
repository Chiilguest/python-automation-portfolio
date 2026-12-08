# Price & Stock Monitor

Scrapes an online store, remembers every run, and produces an Excel report that shows
**what changed since last time**: price drops and rises, products going out of or back in
stock, new and removed products.

Built for retail and marketing teams who check competitor prices by hand.
I built the original version of this tool while working at Decathlon, to monitor sports retailers.
This public demo runs against [books.toscrape.com](https://books.toscrape.com), a store made for scraping practice.

## What the report looks like

`examples/sample_report.xlsx` has three sheets:

| Sheet | Contents |
| --- | --- |
| **Summary** | KPIs (products, % in stock, average price, changes), a per-category table and a bar chart |
| **Changes** | Each price or stock change since the previous run, with % change colour-coded |
| **Products** | Full product list as a filterable Excel table with links |

## Features

- Crawls every category with pagination, or only the categories you choose
- Optional `--details` mode opens each product page for exact stock quantities
- Run history in SQLite, so every run is compared with the one before
- Retries on network errors, polite delay between requests, one failing category never stops the run
- Formatted Excel output: tables, number formats, conditional formatting, data bars, chart
- Unit tests for parsing, change detection and the report

## Quick start

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt

python monitor.py                                  # whole store, ~1 min
python monitor.py --categories Travel Poetry       # only some categories
python monitor.py --categories Travel --details    # with exact stock quantities
python monitor.py --demo                           # preview the Changes sheet with simulated changes
```

Reports are written to `output/`. Run it on a schedule (Windows Task Scheduler or cron) to track a store daily.

## Adapting it to another shop

All site-specific code is in `scraper.py`: the category links, the product card selector and the
price/stock fields. Everything else (history, change detection, report) works unchanged.
Always check a site's terms of use and robots.txt before scraping it.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

## Tech

Python · requests · BeautifulSoup · SQLite · openpyxl
