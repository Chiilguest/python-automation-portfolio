"""Job & lead alert bot: watches feeds, filters by keywords, alerts by Telegram and email.

Examples:
    python alerts.py --dry-run          # show what would be sent, change nothing
    python alerts.py                    # check once (for Task Scheduler / cron)
    python alerts.py --watch            # keep running, check every N minutes
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
import time
import tomllib
from datetime import datetime, timezone
from pathlib import Path

import requests

from feeds import Item, fetch
from filters import Rule
from notifiers import Alert, ConsoleNotifier, EmailNotifier, NotifyError, TelegramNotifier
from store import SeenStore

log = logging.getLogger("alerts")


def load_env(path: str = ".env") -> None:
    """Minimal .env loader (KEY=value lines); real environment variables win."""
    p = Path(path)
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def load_config(path: str) -> dict:
    with open(path, "rb") as f:
        cfg = tomllib.load(f)
    if not cfg.get("feeds") or not cfg.get("rules"):
        raise SystemExit(f"{path} needs at least one [[feeds]] and one [[rules]] entry")
    return cfg


def match(items: list[Item], rules: list[Rule]) -> list[Alert]:
    alerts = []
    for item in items:
        for rule in rules:
            if kws := rule.matches(item):
                alerts.append(Alert(item, rule.name, kws))
                break  # first matching rule wins; one alert per item
    epoch = datetime.min.replace(tzinfo=timezone.utc)
    return sorted(alerts, key=lambda a: a.item.published or epoch, reverse=True)


def run_once(cfg: dict, dry_run: bool = False, send_existing: bool = False) -> int:
    settings = cfg.get("settings", {})
    store = SeenStore(settings.get("database", "seen.sqlite"))
    session = requests.Session()
    session.headers["User-Agent"] = settings.get("user_agent", "job-alert-bot/1.0")

    items: dict[str, Item] = {}
    for feed in cfg["feeds"]:
        for it in fetch(feed["name"], feed["url"], session):
            items.setdefault(it.id, it)
    new_ids = store.filter_new(list(items))
    new_items = [items[i] for i in new_ids]
    rules = [Rule(**r) for r in cfg["rules"]]
    alerts = match(new_items, rules)
    log.info("%d items fetched, %d new, %d match your rules", len(items), len(new_items), len(alerts))

    first_run = store.is_empty()
    if first_run and not send_existing and not dry_run:
        # Don't flood you with the whole backlog: remember it and alert only on newer posts.
        store.mark([(i.id, i.source) for i in new_items])
        log.info("First run: %d existing posts remembered, alerts start with the next new ones. "
                 "(Use --send-existing to get them now.)", len(new_items))
        return 0

    to_send = alerts[: int(settings.get("max_alerts_per_run", 20))]
    notify = cfg.get("notify", {"console": True})
    targets = []
    if notify.get("console", True) or dry_run:
        targets.append(ConsoleNotifier())
    if not dry_run:
        try:
            if notify.get("telegram"):
                targets.append(TelegramNotifier(session))
            if notify.get("email"):
                targets.append(EmailNotifier())
        except NotifyError as exc:
            log.error("%s", exc)
            return 2

    if to_send:
        for t in targets:
            try:
                t.send(to_send)
            except NotifyError as exc:
                log.error("%s; these posts will be retried next run", exc)
                return 2
    if dry_run:
        log.info("Dry run: nothing was sent or remembered.")
    else:
        store.mark([(i.id, i.source) for i in new_items])
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="config.toml", help="default: %(default)s")
    ap.add_argument("--watch", action="store_true", help="keep running and check every interval")
    ap.add_argument("--dry-run", action="store_true", help="print matches only; send and remember nothing")
    ap.add_argument("--send-existing", action="store_true", help="on the first run, alert on posts already there")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)-7s %(message)s", datefmt="%H:%M:%S")
    load_env()
    if not Path(args.config).exists():
        raise SystemExit(f"{args.config} not found. Copy config.example.toml to config.toml and edit it.")
    cfg = load_config(args.config)

    if not args.watch:
        return run_once(cfg, args.dry_run, args.send_existing)
    minutes = float(cfg.get("settings", {}).get("interval_minutes", 15))
    log.info("Watching %d feeds every %g min. Ctrl+C to stop.", len(cfg["feeds"]), minutes)
    first = True
    while True:
        try:
            run_once(cfg, args.dry_run, args.send_existing and first)
        except Exception:  # keep the watcher alive through any unexpected error
            log.exception("Check failed; retrying next interval")
        first = False
        try:
            time.sleep(minutes * 60)
        except KeyboardInterrupt:
            return 0


if __name__ == "__main__":
    sys.exit(main())
