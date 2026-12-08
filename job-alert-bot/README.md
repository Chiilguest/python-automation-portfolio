# Job & Lead Alert Bot

Watches job boards, freelance marketplaces and forums, filters new posts by your keywords,
and sends each match to **Telegram** and/or **email**, so nobody has to refresh sites all day.

Use it to:
- **Recruiters:** get new candidates or vacancies that match your filters the moment they appear
- **Freelancers:** see client requests ("need a scraper", "automate my Excel") before anyone else
- **Sales teams:** get alerts on posts mentioning your product or a competitor

I first built this for a recruiter to watch the Work.ua job portal and send new candidates' details to HR
by email and Telegram. This public version works with any RSS or Atom feed.

## How it works

1. Downloads every feed in `config.toml` (RSS 2.0 and Atom)
2. Skips posts it has already seen (SQLite)
3. Checks the rest against your rules: include / require / exclude keywords, whole-word matching
4. Sends matches: one Telegram message per post, one HTML digest email per run
5. If sending fails, the posts are retried on the next run, so nothing is lost

On the first run it remembers the existing backlog instead of flooding you, then alerts only on new posts.

## Quick start

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy config.example.toml config.toml     # macOS/Linux: cp

python alerts.py --dry-run      # see what matches right now; sends nothing
python alerts.py                # check once (good for Task Scheduler / cron)
python alerts.py --watch        # keep running, check every interval
```

## Turning on Telegram and email

Copy `.env.example` to `.env` and fill it in, then set `telegram = true` and/or `email = true`
in the `[notify]` section of `config.toml`.

- **Telegram:** create a bot with [@BotFather](https://t.me/BotFather), send it any message, and get your chat id from
  `https://api.telegram.org/bot<TOKEN>/getUpdates`.
- **Email:** any SMTP server. For Gmail, use an App Password.

## Example rule

```toml
[[rules]]
name = "Scraping & automation"
include = ["scraping", "scraper", "automation", "selenium", "bot"]   # any of these
require = ["remote"]                                                 # all of these
exclude = ["unpaid", "commission only"]                              # none of these
```

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

## Tech

Python · requests · Telegram Bot API · SMTP · SQLite · standard-library XML parsing
