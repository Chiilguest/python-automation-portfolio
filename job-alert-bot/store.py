"""Remembers which items were already seen, so each one is sent only once."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone


class SeenStore:
    def __init__(self, path: str):
        self.db = sqlite3.connect(path)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS seen (id TEXT PRIMARY KEY, source TEXT, seen_at TEXT)")

    def is_empty(self) -> bool:
        return self.db.execute("SELECT 1 FROM seen LIMIT 1").fetchone() is None

    def filter_new(self, ids: list[str]) -> set[str]:
        known = set()
        for i in range(0, len(ids), 500):
            chunk = ids[i:i + 500]
            q = f"SELECT id FROM seen WHERE id IN ({','.join('?' * len(chunk))})"
            known.update(r[0] for r in self.db.execute(q, chunk))
        return set(ids) - known

    def mark(self, items: list[tuple[str, str]]) -> None:
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self.db:
            self.db.executemany("INSERT OR IGNORE INTO seen VALUES (?, ?, ?)",
                                [(i, s, now) for i, s in items])
