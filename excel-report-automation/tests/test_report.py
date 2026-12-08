from pathlib import Path

import pandas as pd
import pytest
from openpyxl import load_workbook

import generate_sample_data
from clean import clean, parse_date, parse_number
from report import build


@pytest.mark.parametrize("raw, expected", [
    ("22,49", 22.49), ("1 234,50", 1234.5), ("1,234.50", 1234.5), ("1.234,50", 1234.5),
    ("€ 9.99", 9.99), ("1,234", 1234.0), ("", None), ("abc", None),
])
def test_parse_number(raw, expected):
    assert parse_number(raw) == expected


def test_parse_date_formats():
    for raw in ["2026-03-07", "07.03.2026", "07/03/2026"]:
        assert parse_date(raw) == pd.Timestamp(2026, 3, 7)
    assert parse_date("not a date") is None


def test_clean_fixes_messy_exports(tmp_path):
    (tmp_path / "a.csv").write_text(
        "Order ID,Date,Store,Region,Product,Category,Qty,Unit Price\n"
        "1,2026-01-05,Sofia Mall,Sofia,Yoga Mat,Fitness,2,24.99\n"
        "1,2026-01-05,Sofia Mall,Sofia,Yoga Mat,Fitness,2,24.99\n"       # duplicate
        ",,,,,,,\n"                                                       # blank
        "2,2026-01-06,SOFIA MALL,Sofia, yoga mat ,Fitness,1,24.99\n", encoding="utf-8")
    (tmp_path / "b.csv").write_text(
        "order_no;sale_date;shop;region;item;category;units;revenue\n"
        "3;07.02.2026;Sofia Mall;;Yoga Mat;Fitness;2;40,00\n"             # no region, revenue only
        "4;;Sofia Mall;Sofia;Yoga Mat;Fitness;1;10,00\n", encoding="utf-8")  # no date
    df, log = clean(sorted(tmp_path.glob("*.csv")))
    assert list(df["order_id"]) == ["1", "2", "3"]
    assert set(df["product"]) == {"Yoga Mat"} and set(df["store"]) == {"Sofia Mall"}
    assert df.loc[df.order_id == "3", "unit_price"].item() == 20.0
    assert df.loc[df.order_id == "3", "region"].item() == "Sofia"
    issues = {(e["File"], e["Issue"]) for e in log}
    assert ("a.csv", "Duplicate line") in issues and ("a.csv", "Blank line") in issues
    assert ("b.csv", "Missing region") in issues
    assert ("b.csv", "Missing date, product, quantity or price") in issues


def test_full_pipeline_on_sample_data(tmp_path):
    generate_sample_data.main(str(tmp_path / "data"))
    df, log = clean(sorted((tmp_path / "data").glob("*.csv")))
    assert df["product"].nunique() == 10 and df["store"].nunique() == 5
    assert df["region"].notna().all() and not df.duplicated().any()
    out = tmp_path / "r.xlsx"
    build(df, log, str(out))
    wb = load_workbook(out)
    assert wb.sheetnames == ["Dashboard", "Region x Month", "Products", "Data", "Data Quality"]
    assert len(wb["Dashboard"]._charts) == 3
    assert wb["Dashboard"]["B6"].value == pytest.approx(df["revenue"].sum())
