"""Keyword rules that decide which items are worth an alert."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from feeds import Item


def _pattern(words: list[str]) -> re.Pattern | None:
    # Whole-word, case-insensitive: "bot" matches "Telegram bot" but not "robotics".
    if not words:
        return None
    return re.compile(r"\b(" + "|".join(re.escape(w) for w in words) + r")\b", re.IGNORECASE)


@dataclass
class Rule:
    name: str
    include: list[str]                  # at least one must appear
    exclude: list[str] = field(default_factory=list)  # none may appear
    require: list[str] = field(default_factory=list)  # all must appear
    title_only: bool = False

    def __post_init__(self):
        self._inc = _pattern(self.include)
        self._exc = _pattern(self.exclude)
        self._req = [_pattern([w]) for w in self.require]

    def matches(self, item: Item) -> list[str]:
        """Return the matched keywords, or [] if the item does not pass."""
        text = item.title if self.title_only else f"{item.title}\n{item.summary}"
        if self._exc and self._exc.search(text):
            return []
        if any(not p.search(text) for p in self._req):
            return []
        if self._inc is None:  # no include list: everything that passed the other checks
            return ["*"]
        return sorted({m.lower() for m in self._inc.findall(text)})
