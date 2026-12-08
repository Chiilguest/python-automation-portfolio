from datetime import datetime

from bs4 import BeautifulSoup
from openpyxl import load_workbook

from report import build_report
from scraper import Product, parse_listing, parse_price, parse_stock_qty
from storage import History, diff

LISTING = """
<article class="product_pod">
  <p class="star-rating Three"></p>
  <h3><a href="../../../a-light-in-the-attic_1000/index.html" title="A Light in the Attic">A Light...</a></h3>
  <p class="price_color">£51.77</p>
  <p class="instock availability"> In stock </p>
</article>
<article class="product_pod">
  <p class="star-rating One"></p>
  <h3><a href="../../../gone-book_7/index.html" title="Gone Book">Gone Book</a></h3>
  <p class="price_color">£10.00</p>
  <p class="availability"> Out of stock </p>
</article>
"""


def product(sku="a", price=10.0, in_stock=True, category="Poetry"):
    return Product(sku, sku.title(), category, price, in_stock, None, 3, f"https://x/{sku}")


def test_parse_listing():
    page = "https://books.toscrape.com/catalogue/category/books/poetry_23/index.html"
    items = parse_listing(BeautifulSoup(LISTING, "html.parser"), page, "Poetry")
    assert [i.title for i in items] == ["A Light in the Attic", "Gone Book"]
    assert items[0].sku == "a-light-in-the-attic_1000"
    assert items[0].price == 51.77 and items[0].rating == 3 and items[0].in_stock
    assert not items[1].in_stock
    assert items[0].url == "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html"


def test_parse_price_and_stock():
    assert parse_price("£51.77") == 51.77
    assert parse_price("€ 19,99") == 19.99
    html = '<p class="instock availability">In stock (22 available)</p>'
    assert parse_stock_qty(BeautifulSoup(html, "html.parser")) == 22


def test_diff_detects_every_kind_of_change():
    previous = {p.sku: p for p in [product("a", 10), product("b", 20), product("c", 5, in_stock=False),
                                   product("d", 8), product("x", 1, category="Travel")]}
    current = [product("a", 8), product("b", 25, in_stock=False), product("c", 5), product("e", 3)]
    kinds = {(c.kind, c.sku) for c in diff(previous, current)}
    assert kinds == {("Price drop", "a"), ("Price rise", "b"), ("Out of stock", "b"),
                     ("Back in stock", "c"), ("New", "e"), ("Removed", "d")}
    # "x" is in a category not scraped this run, so it is not reported as removed.


def test_first_run_has_no_changes():
    assert diff({}, [product("a")]) == []


def test_history_round_trip_and_report(tmp_path):
    h = History(str(tmp_path / "h.sqlite"))
    assert h.last_snapshot() == {}
    h.save([product("a", 10)], datetime(2026, 1, 1))
    h.save([product("a", 12)], datetime(2026, 1, 2))
    assert h.last_snapshot()["a"].price == 12 and h.run_count() == 2

    changes = diff({"a": product("a", 12)}, [product("a", 9), product("b", 4)])
    out = tmp_path / "r.xlsx"
    build_report([product("a", 9), product("b", 4)], changes, str(out), datetime(2026, 1, 3), 3)
    wb = load_workbook(out)
    assert wb.sheetnames == ["Summary", "Changes", "Products"]
    assert wb["Changes"]["A2"].value == "Price drop"
    assert wb["Products"].max_row == 3
