# Excel Report Automation

Turns a folder of **messy CSV exports** into one **clean, formatted Excel report** in seconds:
a dashboard with charts, a region-by-month pivot, product performance, the clean data,
and a log of every problem that was fixed.

Built for teams that spend hours every week copying exports into Excel, fixing formats and rebuilding the same charts.

## What it fixes automatically

Real exports from different systems never match. The sample data has all of these problems on purpose:

| Problem | Example | Fix |
| --- | --- | --- |
| Different delimiters | `,` in one file, `;` in another | Detected per file |
| Different column names | `Qty` / `quantity` / `Units` | Mapped to one standard |
| Different date formats | `2026-03-07`, `07.03.2026`, `07/03/2026` | All parsed |
| Comma decimals | `22,49`, `1 234,50` | Parsed as numbers |
| Inconsistent spelling | `RUNNING SHOES`, ` running shoes` | Unified to `Running Shoes` |
| Revenue instead of unit price | one system exports totals only | Unit price calculated |
| Missing region | blank cells | Filled from the store's region |
| Blank, broken and duplicate lines | | Removed |

Every fix is listed on the **Data Quality** sheet with the file and row count, so nothing changes silently.

## The report

`examples/sample_report.xlsx`:

| Sheet | Contents |
| --- | --- |
| **Dashboard** | KPIs (revenue, orders, units, average order value) and charts: monthly revenue, revenue by region, top 5 products |
| **Region x Month** | Pivot with totals and a colour scale |
| **Products** | Units, revenue, orders, average price and share per product, with data bars |
| **Data** | All clean rows as a filterable Excel table |
| **Data Quality** | What was fixed or removed, per file |

## Quick start

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt

python generate_sample_data.py                       # creates 6 messy CSVs in sample_data/
python make_report.py --title "Sales Report H1 2026"  # -> output/sales_report.xlsx
python make_report.py --input path\to\exports --out report.xlsx
```

## Adapting it to your data

Add your column names to `ALIASES` in `clean.py`; for a new date format, add it to `DATE_FORMATS`.
The report sheets are in `report.py`, one function each.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

## Tech

Python · pandas · openpyxl (tables, charts, conditional formatting)
