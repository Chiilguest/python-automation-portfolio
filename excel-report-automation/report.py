"""Writes the formatted Excel report: dashboard with charts, pivots, clean data, data-quality log."""

from __future__ import annotations

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import ColorScaleRule, DataBarRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo
from openpyxl.worksheet.worksheet import Worksheet

MONEY = '#,##0.00 "€"'
MONEY0 = '#,##0 "€"'
PCT = "0.0%"
ACCENT = "1F4E79"
TITLE = Font(size=18, bold=True, color=ACCENT)
H2 = Font(size=12, bold=True, color=ACCENT)
KPI_LABEL = Font(size=10, bold=True, color="7F7F7F")
KPI_VALUE = Font(size=16, bold=True, color="262626")
KPI_FILL = PatternFill("solid", fgColor="F2F6FA")
KPI_BORDER = Border(left=Side(style="thick", color=ACCENT))


def write_table(ws: Worksheet, df: pd.DataFrame, row: int, col: int, name: str,
                formats: dict[str, str] | None = None, style: str = "TableStyleMedium2") -> tuple[int, int]:
    """Write a DataFrame as an Excel table. Returns (first data row, last data row)."""
    formats = formats or {}
    for j, h in enumerate(df.columns):
        ws.cell(row, col + j, str(h))
    for i, rec in enumerate(df.itertuples(index=False), start=row + 1):
        for j, value in enumerate(rec):
            if isinstance(value, pd.Timestamp):
                value = value.to_pydatetime()
            cell = ws.cell(i, col + j, None if pd.isna(value) else value)
            if (fmt := formats.get(df.columns[j])):
                cell.number_format = fmt
    last = row + max(len(df), 1)
    ref = f"{get_column_letter(col)}{row}:{get_column_letter(col + len(df.columns) - 1)}{last}"
    t = Table(displayName=name, ref=ref)
    t.tableStyleInfo = TableStyleInfo(name=style, showRowStripes=True)
    ws.add_table(t)
    return row + 1, last


def widths(ws: Worksheet, **w: float) -> None:
    for col, width in w.items():
        ws.column_dimensions[col].width = width


def build(df: pd.DataFrame, log: list[dict], path: str, title: str = "Sales Report") -> None:
    wb = Workbook()
    dashboard(wb.active, df, title)
    region_month(wb.create_sheet("Region x Month"), df)
    products(wb.create_sheet("Products"), df)
    data(wb.create_sheet("Data"), df)
    quality(wb.create_sheet("Data Quality"), log, len(df))
    wb.save(path)


def dashboard(ws: Worksheet, df: pd.DataFrame, title: str) -> None:
    ws.title = "Dashboard"
    ws.sheet_view.showGridLines = False
    ws["B2"] = title
    ws["B2"].font = TITLE
    ws["B3"] = f"{df['date'].min():%d %b %Y} – {df['date'].max():%d %b %Y} · {df['store'].nunique()} stores"
    ws["B3"].font = Font(italic=True, color="7F7F7F")

    orders = df["order_id"].nunique()
    kpis = [("Revenue", df["revenue"].sum(), MONEY0), ("Orders", orders, "#,##0"),
            ("Units sold", int(df["qty"].sum()), "#,##0"),
            ("Avg order value", df["revenue"].sum() / orders, MONEY)]
    for k, (label, value, fmt) in enumerate(kpis):
        c = 2 + k  # one KPI card per column, B to E
        ws.cell(5, c, label).font = KPI_LABEL
        v = ws.cell(6, c, value)
        v.font, v.number_format = KPI_VALUE, fmt
        for r in (5, 6):
            ws.cell(r, c).fill = KPI_FILL
            ws.cell(r, c).border = KPI_BORDER
            ws.cell(r, c).alignment = Alignment(horizontal="left", indent=1)
    ws.row_dimensions[6].height = 26

    # Monthly revenue + line chart
    monthly = df.groupby("month").agg(Revenue=("revenue", "sum"), Units=("qty", "sum")).reset_index()
    monthly["Month"] = monthly["month"].dt.strftime("%b %Y")
    monthly = monthly[["Month", "Revenue", "Units"]]
    ws["B8"] = "Revenue by month"
    ws["B8"].font = H2
    first, last = write_table(ws, monthly, 9, 2, "Monthly", {"Revenue": MONEY0, "Units": "#,##0"})
    line = LineChart()
    line.title, line.legend, line.height, line.width = "Monthly revenue", None, 7.5, 15
    line.add_data(Reference(ws, min_col=3, min_row=9, max_row=last), titles_from_data=True)
    line.set_categories(Reference(ws, min_col=2, min_row=first, max_row=last))
    line.y_axis.numFmt = MONEY0
    line.y_axis.majorGridlines = None
    line.series[0].marker.symbol = "circle"
    line.series[0].smooth = False
    ws.add_chart(line, "G8")

    # Revenue by region + bar chart
    row = max(last + 3, 25)
    region = (df.groupby("region")["revenue"].sum().sort_values(ascending=False)
              .rename("Revenue").reset_index().rename(columns={"region": "Region"}))
    region["Share"] = region["Revenue"] / region["Revenue"].sum()
    ws.cell(row - 1, 2, "Revenue by region").font = H2
    first, last = write_table(ws, region, row, 2, "ByRegion", {"Revenue": MONEY0, "Share": PCT})
    bar = BarChart()
    bar.type, bar.title, bar.legend, bar.height, bar.width = "bar", "Revenue by region", None, 7.5, 15
    bar.add_data(Reference(ws, min_col=3, min_row=row, max_row=last), titles_from_data=True)
    bar.set_categories(Reference(ws, min_col=2, min_row=first, max_row=last))
    bar.x_axis.scaling.orientation = "maxMin"
    bar.y_axis.numFmt = MONEY0
    bar.y_axis.majorGridlines = None
    ws.add_chart(bar, f"G{row - 1}")

    # Top products + bar chart
    row = max(last + 3, row + 17)
    top = (df.groupby("product")["revenue"].sum().nlargest(5)
           .rename("Revenue").reset_index().rename(columns={"product": "Product"}))
    ws.cell(row - 1, 2, "Top 5 products").font = H2
    first, last = write_table(ws, top, row, 2, "TopProducts", {"Revenue": MONEY0})
    bar2 = BarChart()
    bar2.type, bar2.title, bar2.legend, bar2.height, bar2.width = "bar", "Top 5 products by revenue", None, 7.5, 15
    bar2.add_data(Reference(ws, min_col=3, min_row=row, max_row=last), titles_from_data=True)
    bar2.set_categories(Reference(ws, min_col=2, min_row=first, max_row=last))
    bar2.x_axis.scaling.orientation = "maxMin"
    bar2.y_axis.numFmt = MONEY0
    bar2.y_axis.majorGridlines = None
    ws.add_chart(bar2, f"G{row - 1}")
    widths(ws, A=2, B=22, C=17, D=17, E=19, F=3)


def region_month(ws: Worksheet, df: pd.DataFrame) -> None:
    pivot = df.pivot_table(index="region", columns="month", values="revenue", aggfunc="sum", fill_value=0)
    pivot.columns = [c.strftime("%b %Y") for c in pivot.columns]
    pivot["Total"] = pivot.sum(axis=1)
    pivot = pivot.sort_values("Total", ascending=False)
    pivot.loc["Total"] = pivot.sum()
    pivot = pivot.reset_index().rename(columns={"region": "Region"})
    ws["A1"] = "Revenue by region and month (€)"
    ws["A1"].font = H2
    first, last = write_table(ws, pivot, 3, 1, "RegionMonth", {c: MONEY0 for c in pivot.columns[1:]})
    n_months = len(pivot.columns) - 2
    ws.conditional_formatting.add(
        f"B{first}:{get_column_letter(1 + n_months)}{last - 1}",
        ColorScaleRule(start_type="min", start_color="FFFFFF", end_type="max", end_color="5B9BD5"))
    for c in range(1, len(pivot.columns) + 1):
        ws.cell(last, c).font = Font(bold=True)
        ws.column_dimensions[get_column_letter(c)].width = 14
    ws.freeze_panes = "B4"


def products(ws: Worksheet, df: pd.DataFrame) -> None:
    p = (df.groupby(["product", "category"])
         .agg(Units=("qty", "sum"), Revenue=("revenue", "sum"), Orders=("order_id", "nunique"))
         .reset_index().rename(columns={"product": "Product", "category": "Category"})
         .sort_values("Revenue", ascending=False))
    p["Avg price"] = p["Revenue"] / p["Units"]
    p["Share"] = p["Revenue"] / p["Revenue"].sum()
    ws["A1"] = "Product performance"
    ws["A1"].font = H2
    first, last = write_table(ws, p, 3, 1, "Products",
                              {"Units": "#,##0", "Revenue": MONEY0, "Orders": "#,##0", "Avg price": MONEY, "Share": PCT})
    ws.conditional_formatting.add(f"D{first}:D{last}", DataBarRule(start_type="num", start_value=0,
                                                                  end_type="max", color="5B9BD5"))
    widths(ws, A=24, B=16, C=10, D=16, E=10, F=12, G=10)
    ws.freeze_panes = "A4"


def data(ws: Worksheet, df: pd.DataFrame) -> None:
    out = df[["date", "order_id", "store", "region", "product", "category", "qty", "unit_price", "revenue",
              "source_file"]].copy()
    out.columns = ["Date", "Order ID", "Store", "Region", "Product", "Category", "Qty", "Unit price",
                   "Revenue", "Source file"]
    write_table(ws, out, 1, 1, "CleanData", {"Date": "dd.mm.yyyy", "Unit price": MONEY, "Revenue": MONEY},
                style="TableStyleLight9")
    widths(ws, A=12, B=10, C=16, D=10, E=22, F=14, G=6, H=11, I=11, J=20)
    ws.freeze_panes = "A2"


def quality(ws: Worksheet, log: list[dict], clean_rows: int) -> None:
    ws["A1"] = "Data quality: what was fixed automatically"
    ws["A1"].font = H2
    ws["A2"] = f"{clean_rows:,} clean rows in the report."
    ws["A2"].font = Font(italic=True, color="7F7F7F")
    if not log:
        ws["A4"] = "No problems found."
        return
    write_table(ws, pd.DataFrame(log), 4, 1, "Quality", {"Rows": "#,##0"}, style="TableStyleMedium4")
    widths(ws, A=20, B=42, C=8, D=32)
