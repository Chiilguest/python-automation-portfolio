"""Keeps a history of every run in SQLite and finds what changed since the last one."""

from __future__ import annotations

import sqlite3
from dataclasses import asdict, dataclass
from datetime import datetime

from scraper import Product

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS snapshots (
    run_id INTEGER NOT NULL REFERENCES runs(id),
    sku TEXT NOT NULL,
    title TEXT, category TEXT, price REAL, in_stock INTEGER,
    stock_qty INTEGER, rating INTEGER, url TEXT,
    PRIMARY KEY (run_id, sku)
);
"""


@dataclass
class Change:
    kind: str            # "Price drop", "Price rise", "Out of stock", "Back in stock", "New", "Removed"
    sku: str
    title: str
    category: str
    old: float | str | None
    new: float | str | None

    @property
    def pct(self) -> float | None:
        if isinstance(self.old, (int, float)) and isinstance(self.new, (int, float)) and self.old:
            return (self.new - self.old) / self.old
        return None


class History:
    def __init__(self, path: str):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def last_snapshot(self) -> dict[str, Product]:
        row = self.db.execute("SELECT MAX(id) FROM runs").fetchone()
        if row[0] is None:
            return {}
        rows = self.db.execute("SELECT * FROM snapshots WHERE run_id = ?", (row[0],))
        return {r["sku"]: Product(
            sku=r["sku"], title=r["title"], category=r["category"], price=r["price"],
            in_stock=bool(r["in_stock"]), stock_qty=r["stock_qty"], rating=r["rating"], url=r["url"],
        ) for r in rows}

    def save(self, products: list[Product], when: datetime) -> int:
        with self.db:
            run_id = self.db.execute(
                "INSERT INTO runs (started_at) VALUES (?)", (when.isoformat(timespec="seconds"),)
            ).lastrowid
            self.db.executemany(
                "INSERT OR REPLACE INTO snapshots VALUES "
                "(:run_id, :sku, :title, :category, :price, :in_stock, :stock_qty, :rating, :url)",
                [{**asdict(p), "run_id": run_id} for p in products],
            )
        return run_id

    def run_count(self) -> int:
        return self.db.execute("SELECT COUNT(*) FROM runs").fetchone()[0]


def diff(previous: dict[str, Product], current: list[Product]) -> list[Change]:
    """Everything that changed between two runs. Empty on the very first run."""
    if not previous:
        return []
    changes: list[Change] = []
    seen = set()
    for p in current:
        seen.add(p.sku)
        old = previous.get(p.sku)
        if old is None:
            changes.append(Change("New", p.sku, p.title, p.category, None, p.price))
            continue
        if round(p.price - old.price, 2) != 0:
            kind = "Price drop" if p.price < old.price else "Price rise"
            changes.append(Change(kind, p.sku, p.title, p.category, old.price, p.price))
        if old.in_stock and not p.in_stock:
            changes.append(Change("Out of stock", p.sku, p.title, p.category, "In stock", "Out of stock"))
        elif not old.in_stock and p.in_stock:
            changes.append(Change("Back in stock", p.sku, p.title, p.category, "Out of stock", "In stock"))
    scraped_categories = {p.category for p in current}
    for sku, old in previous.items():
        # Only call a product removed if its category was checked this run.
        if sku not in seen and old.category in scraped_categories:
            changes.append(Change("Removed", sku, old.title, old.category, old.price, None))
    return changes
