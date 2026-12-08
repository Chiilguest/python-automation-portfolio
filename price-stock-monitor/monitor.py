"""Price & stock monitor: scrape a store, compare with the last run, write an Excel report.

Examples:
    python monitor.py                                 # whole store
    python monitor.py --categories Travel Poetry      # only some categories
    python monitor.py --categories Travel --details   # also exact stock quantities
"""

from __future__ import annotations

import argparse
import logging
import random
import sys
from datetime import datetime
from pathlib import Path

from report import build_report
from scraper import Product, Scraper
from storage import History, diff

log = logging.getLogger("monitor")


def simulate_changes(products: list[Product], seed: int = 7) -> None:
    """Demo only: nudge a few prices and stock states so the report has changes to show."""
    rng = random.Random(seed)
    for p in rng.sample(products, k=min(8, len(products))):
        p.price = round(p.price * rng.choice([0.75, 0.85, 0.9, 1.1, 1.2]), 2)
    for p in rng.sample(products, k=min(3, len(products))):
        p.in_stock, p.stock_qty = False, 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--categories", nargs="+", metavar="NAME", help="only these categories")
    ap.add_argument("--details", action="store_true", help="open each product page for exact stock (slower)")
    ap.add_argument("--db", default="history.sqlite", help="history database (default: %(default)s)")
    ap.add_argument("--out", default="output", help="folder for reports (default: %(default)s)")
    ap.add_argument("--delay", type=float, default=0.3, help="seconds between requests (default: %(default)s)")
    ap.add_argument("--demo", action="store_true",
                    help="simulate a few price/stock changes to preview the Changes sheet (not saved)")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)-7s %(message)s", datefmt="%H:%M:%S")

    run_at = datetime.now()
    history = History(args.db)
    previous = history.last_snapshot()

    log.info("Scraping...")
    products = Scraper(delay=args.delay).scrape(args.categories, details=args.details)
    if not products:
        log.error("No products scraped; nothing to report.")
        return 1

    if args.demo:
        if not previous:
            log.warning("--demo needs at least one earlier run to compare with; run once without it first.")
        simulate_changes(products)
        run_number = history.run_count() + 1
    else:
        run_number = history.save(products, run_at)
    changes = diff(previous, products)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"report_{run_at:%Y-%m-%d_%H%M}{'_demo' if args.demo else ''}.xlsx"
    build_report(products, changes, str(path), run_at, run_number, demo=args.demo)

    log.info("%d products, %d changes since last run", len(products), len(changes))
    for c in changes[:10]:
        log.info("  %-13s %s (%s -> %s)", c.kind, c.title[:50], c.old, c.new)
    log.info("Report saved: %s", path.resolve())
    return 0


if __name__ == "__main__":
    sys.exit(main())
