"""Scrapes product listings (price, stock, rating) from an online store.

The demo targets https://books.toscrape.com, a store built for scraping practice.
Adapting to a real shop means changing the CSS selectors in this file only.
"""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

log = logging.getLogger(__name__)

BASE_URL = "https://books.toscrape.com/"
RATINGS = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}


@dataclass
class Product:
    sku: str          # stable id used to match products between runs
    title: str
    category: str
    price: float
    in_stock: bool
    stock_qty: int | None  # only known when product pages are fetched
    rating: int
    url: str


def make_session(user_agent: str = "price-stock-monitor/1.0") -> requests.Session:
    """HTTP session with automatic retries on network errors and 429/5xx."""
    session = requests.Session()
    retry = Retry(total=4, backoff_factor=1.0, status_forcelist=(429, 500, 502, 503, 504))
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.mount("http://", HTTPAdapter(max_retries=retry))
    session.headers["User-Agent"] = user_agent
    return session


class Scraper:
    def __init__(self, session: requests.Session | None = None, delay: float = 0.3):
        self.session = session or make_session()
        self.delay = delay  # pause between requests, to be polite to the server

    def _get(self, url: str) -> BeautifulSoup:
        time.sleep(self.delay)
        resp = self.session.get(url, timeout=20)
        resp.raise_for_status()
        resp.encoding = "utf-8"
        return BeautifulSoup(resp.text, "html.parser")

    def categories(self) -> dict[str, str]:
        """Return {category name: first page URL}."""
        soup = self._get(BASE_URL)
        links = soup.select("div.side_categories ul.nav-list ul a")
        return {a.get_text(strip=True): urljoin(BASE_URL, a["href"]) for a in links}

    def scrape_category(self, name: str, url: str, details: bool = False) -> list[Product]:
        products: list[Product] = []
        page_url: str | None = url
        while page_url:
            soup = self._get(page_url)
            products.extend(parse_listing(soup, page_url, name))
            nxt = soup.select_one("li.next a")
            page_url = urljoin(page_url, nxt["href"]) if nxt else None
        if details:
            for p in products:
                p.stock_qty = parse_stock_qty(self._get(p.url))
        log.info("%-25s %4d products", name, len(products))
        return products

    def scrape(self, only: list[str] | None = None, details: bool = False) -> list[Product]:
        cats = self.categories()
        if only:
            wanted = {c.lower() for c in only}
            unknown = wanted - {c.lower() for c in cats}
            if unknown:
                raise SystemExit(f"Unknown categories: {', '.join(sorted(unknown))}")
            cats = {k: v for k, v in cats.items() if k.lower() in wanted}
        result: list[Product] = []
        for name, url in cats.items():
            try:
                result.extend(self.scrape_category(name, url, details))
            except requests.RequestException as exc:  # one bad category must not stop the run
                log.error("Skipping %s: %s", name, exc)
        return result


def parse_price(text: str) -> float:
    match = re.search(r"\d+(?:[.,]\d+)?", text)
    if not match:
        raise ValueError(f"No price in {text!r}")
    return float(match.group().replace(",", "."))


def parse_listing(soup: BeautifulSoup, page_url: str, category: str) -> list[Product]:
    items = []
    for pod in soup.select("article.product_pod"):
        link = pod.select_one("h3 a")
        url = urljoin(page_url, link["href"])
        rating_cls = next((c for c in pod.select_one("p.star-rating")["class"] if c in RATINGS), "")
        items.append(Product(
            sku=url.rstrip("/").split("/")[-2],  # e.g. "a-light-in-the-attic_1000"
            title=link.get("title") or link.get_text(strip=True),
            category=category,
            price=parse_price(pod.select_one("p.price_color").get_text()),
            in_stock="in stock" in pod.select_one("p.availability").get_text().lower(),
            stock_qty=None,
            rating=RATINGS.get(rating_cls, 0),
            url=url,
        ))
    return items


def parse_stock_qty(soup: BeautifulSoup) -> int:
    """'In stock (22 available)' -> 22; out of stock -> 0."""
    text = soup.select_one("p.availability").get_text(" ", strip=True)
    match = re.search(r"\((\d+) available\)", text)
    return int(match.group(1)) if match else 0
