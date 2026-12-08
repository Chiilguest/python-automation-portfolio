"""Downloads RSS 2.0 and Atom feeds and turns them into a common Item format.

Uses only the standard library XML parser, so any job board, marketplace or forum
that publishes a feed can be watched without extra dependencies.
"""

from __future__ import annotations

import html
import logging
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime
from email.utils import parsedate_to_datetime

import requests

log = logging.getLogger(__name__)
ATOM = "{http://www.w3.org/2005/Atom}"


@dataclass
class Item:
    id: str
    title: str
    link: str
    summary: str
    published: datetime | None
    source: str


def clean_text(raw: str | None, limit: int = 400) -> str:
    """Strip HTML tags and entities and collapse whitespace."""
    text = re.sub(r"<[^>]+>", " ", html.unescape(raw or ""))
    text = re.sub(r"\s+", " ", html.unescape(text)).strip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _date(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return parsedate_to_datetime(value)                      # RSS: RFC 822
    except (TypeError, ValueError):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))  # Atom: ISO 8601
        except ValueError:
            return None


def parse_feed(xml_text: str | bytes, source: str) -> list[Item]:
    root = ET.fromstring(xml_text)
    items: list[Item] = []
    for node in root.iter("item"):                                  # RSS 2.0
        link = (node.findtext("link") or "").strip()
        items.append(Item(
            id=(node.findtext("guid") or link).strip(),
            title=clean_text(node.findtext("title"), 200),
            link=link,
            summary=clean_text(node.findtext("description")),
            published=_date(node.findtext("pubDate")),
            source=source,
        ))
    for node in root.iter(f"{ATOM}entry"):                          # Atom
        # Elements without children are falsy, so compare with None explicitly.
        link_el = node.find(f"{ATOM}link[@rel='alternate']")
        if link_el is None:
            link_el = node.find(f"{ATOM}link")
        link = link_el.get("href", "") if link_el is not None else ""
        items.append(Item(
            id=(node.findtext(f"{ATOM}id") or link).strip(),
            title=clean_text(node.findtext(f"{ATOM}title"), 200),
            link=link,
            summary=clean_text(node.findtext(f"{ATOM}summary") or node.findtext(f"{ATOM}content")),
            published=_date(node.findtext(f"{ATOM}updated") or node.findtext(f"{ATOM}published")),
            source=source,
        ))
    return items


def fetch(name: str, url: str, session: requests.Session) -> list[Item]:
    """Fetch one feed; a broken feed is logged and skipped, never fatal."""
    try:
        resp = session.get(url, timeout=20)
        resp.raise_for_status()
        return parse_feed(resp.content, name)
    except (requests.RequestException, ET.ParseError) as exc:
        log.error("Feed %s failed: %s", name, exc)
        return []
