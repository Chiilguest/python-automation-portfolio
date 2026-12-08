# Python Automation Portfolio

Small, production-style Python tools that remove manual work: scraping, monitoring, alerts and Excel reporting.
Each project runs on its own, has tests, and comes with sample output.

| Project | What it does | Tech |
| --- | --- | --- |
| [Price & Stock Monitor](price-stock-monitor/) | Scrapes an online store, compares with the previous run, and writes an Excel report of price drops, price rises and stock changes | requests, BeautifulSoup, SQLite, openpyxl |
| [Job & Lead Alert Bot](job-alert-bot/) | Watches job boards and marketplaces, filters new posts by keywords, sends matches to Telegram and email | requests, Telegram Bot API, SMTP, SQLite |
| [Excel Report Automation](excel-report-automation/) | Turns messy CSV exports from different systems into one formatted Excel report with a dashboard and charts | pandas, openpyxl |

Sample reports: [price-stock-monitor/examples](price-stock-monitor/examples/) ·
[excel-report-automation/examples](excel-report-automation/examples/)

## Running a project

```bash
cd price-stock-monitor            # or any other project folder
python -m venv .venv
.venv\Scripts\activate            # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt -r requirements-dev.txt
pytest                            # run the tests
```

Then follow that project's README.

## Need something similar?

These are versions of tools I have built for real teams: competitor price monitoring for a retailer,
candidate alerts for a recruiter, and weekly sales reports. I can adapt them to your sites, data and
workflow. Open an issue on this repository to get in touch.
