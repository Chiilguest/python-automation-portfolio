"""Builds the Excel report: Summary (with chart), Changes and Products sheets."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from statistics import mean

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.formatting.rule import CellIsRule, DataBarRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo
from openpyxl.worksheet.worksheet import Worksheet

from scraper import Product
from storage import Change

CURRENCY = '"£"#,##0.00'
PERCENT = "0.0%"
ACCENT = "1F4E79"
GREEN = PatternFill("solid", fgColor="E2EFDA")
RED = PatternFill("solid", fgColor="FCE4E4")
TITLE = Font(size=16, bold=True, color=ACCENT)
LABEL = Font(bold=True, color="595959")


def _table(ws: Worksheet, name: str, header: list[str], rows: list[list], start_row: int = 1) -> str:
    """Write rows as a styled, filterable Excel table and return its range."""
    for c, h in enumerate(header, 1):
        ws.cell(start_row, c, h)
    for r, row in enumerate(rows, start_row + 1):
        for c, value in enumerate(row, 1):
            ws.cell(r, c, value)
    last_row = start_row + max(len(rows), 1)
    ref = f"A{start_row}:{get_column_letter(len(header))}{last_row}"
    table = Table(displayName=name, ref=ref)
    table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
    ws.add_table(table)
    return ref


def _widths(ws: Worksheet, widths: dict[str, int]) -> None:
    for col, w in widths.items():
        ws.column_dimensions[col].width = w


def build_report(products: list[Product], changes: list[Change], path: str,
                 run_at: datetime, run_number: int, demo: bool = False) -> None:
    wb = Workbook()
    _summary_sheet(wb.active, products, changes, run_at, run_number, demo)
    _changes_sheet(wb.create_sheet("Changes"), changes, run_number)
    _products_sheet(wb.create_sheet("Products"), products)
    wb.save(path)


def _summary_sheet(ws: Worksheet, products: list[Product], changes: list[Change],
                   run_at: datetime, run_number: int, demo: bool) -> None:
    ws.title = "Summary"
    ws["A1"] = "Price & Stock Report"
    ws["A1"].font = TITLE
    ws["A2"] = f"Generated {run_at:%d %b %Y, %H:%M} · run #{run_number}"
    ws["A2"].font = Font(italic=True, color="808080")
    if demo:
        ws["A3"] = "DEMO MODE: some price and stock changes were simulated to show the Changes sheet."
        ws["A3"].font = Font(bold=True, color="C00000")

    in_stock = sum(p.in_stock for p in products)
    kpis = [
        ("Products tracked", len(products), "0"),
        ("In stock", in_stock / len(products) if products else 0, PERCENT),
        ("Average price", mean(p.price for p in products) if products else 0, CURRENCY),
        ("Changes since last run", len(changes), "0"),
        ("Price drops", sum(c.kind == "Price drop" for c in changes), "0"),
    ]
    for i, (label, value, fmt) in enumerate(kpis):
        ws.cell(5, 1 + i * 2, label).font = LABEL
        cell = ws.cell(6, 1 + i * 2, value)
        cell.font = Font(size=14, bold=True)
        cell.number_format = fmt

    by_cat: dict[str, list[Product]] = defaultdict(list)
    for p in products:
        by_cat[p.category].append(p)
    rows = sorted(
        ([cat, len(ps), sum(x.in_stock for x in ps) / len(ps), mean(x.price for x in ps),
          min(x.price for x in ps), max(x.price for x in ps)] for cat, ps in by_cat.items()),
        key=lambda r: -r[1],
    )
    ws["A8"] = "By category"
    ws["A8"].font = Font(size=12, bold=True, color=ACCENT)
    header = ["Category", "Products", "In stock", "Avg price", "Min price", "Max price"]
    _table(ws, "ByCategory", header, rows, start_row=9)
    for r in range(10, 10 + len(rows)):
        ws.cell(r, 3).number_format = PERCENT
        for c in (4, 5, 6):
            ws.cell(r, c).number_format = CURRENCY
    if rows:
        ws.conditional_formatting.add(
            f"D10:D{9 + len(rows)}", DataBarRule(start_type="min", end_type="max", color="5B9BD5"))

        # Bar chart of average price for the 12 largest categories.
        top = min(len(rows), 12)
        chart = BarChart()
        chart.type = "bar"
        chart.title = "Average price, largest categories"
        chart.legend = None
        chart.height, chart.width = 9, 16
        chart.add_data(Reference(ws, min_col=4, min_row=9, max_row=9 + top), titles_from_data=True)
        chart.set_categories(Reference(ws, min_col=1, min_row=10, max_row=9 + top))
        chart.y_axis.numFmt = CURRENCY
        chart.x_axis.scaling.orientation = "maxMin"  # largest category on top
        ws.add_chart(chart, "H8")
    _widths(ws, {"A": 24, "B": 12, "C": 12, "D": 12, "E": 12, "F": 12, "G": 4, "I": 14})
    ws.freeze_panes = "A5"


def _changes_sheet(ws: Worksheet, changes: list[Change], run_number: int) -> None:
    if not changes:
        ws["A1"] = ("First run: nothing to compare yet. Run again later to see changes."
                    if run_number == 1 else "No changes since the last run.")
        ws["A1"].font = Font(italic=True, color="808080")
        ws.column_dimensions["A"].width = 70
        return
    order = {"Price drop": 0, "Price rise": 1, "Out of stock": 2, "Back in stock": 3, "New": 4, "Removed": 5}
    rows = [[c.kind, c.title, c.category, c.old, c.new, c.pct]
            for c in sorted(changes, key=lambda c: (order[c.kind], c.pct or 0))]
    _table(ws, "Changes", ["Change", "Product", "Category", "Before", "After", "Change %"], rows)
    last = len(rows) + 1
    for r in range(2, last + 1):
        for c in (4, 5):
            if isinstance(ws.cell(r, c).value, float):
                ws.cell(r, c).number_format = CURRENCY
        ws.cell(r, 6).number_format = PERCENT
    ws.conditional_formatting.add(f"F2:F{last}", CellIsRule(operator="lessThan", formula=["0"], fill=GREEN))
    ws.conditional_formatting.add(f"F2:F{last}", CellIsRule(operator="greaterThan", formula=["0"], fill=RED))
    _widths(ws, {"A": 15, "B": 55, "C": 20, "D": 14, "E": 14, "F": 11})
    ws.freeze_panes = "A2"


def _products_sheet(ws: Worksheet, products: list[Product]) -> None:
    rows = [[p.title, p.category, p.price, "Yes" if p.in_stock else "No", p.stock_qty, p.rating, p.url]
            for p in sorted(products, key=lambda p: (p.category, p.title))]
    _table(ws, "Products", ["Product", "Category", "Price", "In stock", "Qty", "Rating", "URL"], rows)
    for r in range(2, len(rows) + 2):
        ws.cell(r, 3).number_format = CURRENCY
        ws.cell(r, 7).hyperlink = ws.cell(r, 7).value
        ws.cell(r, 7).font = Font(color="0563C1", underline="single")
    ws.conditional_formatting.add(
        f"D2:D{len(rows) + 1}", CellIsRule(operator="equal", formula=['"No"'], fill=RED))
    _widths(ws, {"A": 55, "B": 20, "C": 11, "D": 10, "E": 7, "F": 8, "G": 60})
    for col in "DEF":
        for r in range(2, len(rows) + 2):
            ws[f"{col}{r}"].alignment = Alignment(horizontal="center")
    ws.freeze_panes = "A2"
