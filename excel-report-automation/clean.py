"""Loads messy sales CSV exports and returns one clean table plus a data-quality log.

Handles: different delimiters, renamed columns, several date formats, comma decimals,
inconsistent spelling/capitalisation, blank and broken rows, duplicates, missing regions,
and files that give total revenue instead of unit price.
"""

from __future__ import annotations

import csv
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

import pandas as pd

# Every known name for each column -> the standard name.
ALIASES = {
    "order_id": ["order id", "order", "order_no", "order number", "id"],
    "date": ["date", "sale_date", "sale date", "order date"],
    "store": ["store", "shop", "store name"],
    "region": ["region", "city", "area"],
    "product": ["product", "item", "product name"],
    "category": ["category", "product category"],
    "qty": ["qty", "quantity", "units"],
    "unit_price": ["unit price", "price", "unit_price"],
    "revenue": ["revenue", "total", "amount", "sales"],
}
LOOKUP = {alias: std for std, names in ALIASES.items() for alias in names}
DATE_FORMATS = ["%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"]
REQUIRED = ["date", "product", "qty"]
COLUMNS = ["order_id", "date", "store", "region", "product", "category", "qty", "unit_price", "revenue"]


def parse_date(value) -> pd.Timestamp | None:
    text = str(value).strip()
    for fmt in DATE_FORMATS:
        try:
            return pd.Timestamp(datetime.strptime(text, fmt))
        except ValueError:
            continue
    return None


def parse_number(value) -> float | None:
    """'1 234,50' / '1,234.50' / '22,49' / '€ 9.99' -> float."""
    text = re.sub(r"[^\d,.\-]", "", str(value))
    if not text or text in {"-", ".", ","}:
        return None
    if "," in text and "." in text:            # the later one is the decimal mark
        text = text.replace(",", "") if text.rfind(".") > text.rfind(",") else text.replace(".", "").replace(",", ".")
    elif "," in text:
        text = text.replace(",", ".") if len(text.split(",")[-1]) != 3 else text.replace(",", "")
    try:
        return float(text)
    except ValueError:
        return None


def _canonical(series: pd.Series) -> pd.Series:
    """Unify spelling variants ('RUNNING SHOES', ' running shoes') to the most common form."""
    stripped = series.astype("string").str.strip().str.replace(r"\s+", " ", regex=True)
    keys = stripped.str.casefold()
    best: dict[str, str] = {}
    for key, variants in stripped.groupby(keys):
        counts = Counter(v for v in variants if pd.notna(v))
        # Prefer a properly capitalised form, then the most frequent.
        best[key] = max(counts, key=lambda v: (v[:1].isupper() and not v.isupper(), counts[v]))
    return keys.map(best)


def read_file(path: Path) -> pd.DataFrame:
    sample = path.read_text(encoding="utf-8-sig")[:4096]
    delimiter = csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    df = pd.read_csv(path, sep=delimiter, dtype=str, encoding="utf-8-sig", skip_blank_lines=True)
    df.columns = [LOOKUP.get(c.strip().lower(), c.strip().lower()) for c in df.columns]
    df["source_file"] = path.name
    return df


def clean(paths: list[Path]) -> tuple[pd.DataFrame, list[dict]]:
    log: list[dict] = []

    def note(file: str, issue: str, rows: int, action: str) -> None:
        if rows:
            log.append({"File": file, "Issue": issue, "Rows": int(rows), "Action": action})

    frames = []
    for p in paths:
        df = read_file(p)
        unknown = [c for c in df.columns if c not in COLUMNS + ["source_file"]]
        if unknown:
            note(p.name, f"Unknown columns: {', '.join(unknown)}", len(df), "Ignored")
        frames.append(df.reindex(columns=COLUMNS + ["source_file"]))
    df = pd.concat(frames, ignore_index=True)

    blank = df[COLUMNS].isna().all(axis=1)
    for f, n in df[blank].groupby("source_file").size().items():
        note(f, "Blank line", n, "Removed")
    df = df[~blank].copy()

    df["date"] = df["date"].map(lambda v: parse_date(v) if pd.notna(v) else None)
    for col in ["qty", "unit_price", "revenue"]:
        df[col] = df[col].map(lambda v: parse_number(v) if pd.notna(v) else None).astype("float64")
    for col in ["store", "region", "product", "category"]:
        df[col] = _canonical(df[col])

    # Files that only give revenue: derive the unit price, and vice versa.
    need_price = df["unit_price"].isna() & df["revenue"].notna() & (df["qty"] > 0)
    for f, n in df[need_price].groupby("source_file").size().items():
        note(f, "No unit price (revenue only)", n, "Unit price = revenue / qty")
    df.loc[need_price, "unit_price"] = (df["revenue"] / df["qty"]).round(2)
    df["revenue"] = df["revenue"].fillna(df["qty"] * df["unit_price"]).round(2)

    # Missing region: take it from other rows of the same store.
    store_region = df.dropna(subset=["region"]).groupby("store")["region"].agg(lambda s: s.mode().iat[0])
    no_region = df["region"].isna() & df["store"].isin(store_region.index)
    for f, n in df[no_region].groupby("source_file").size().items():
        note(f, "Missing region", n, "Filled from the store's region")
    df.loc[no_region, "region"] = df.loc[no_region, "store"].map(store_region)

    broken = df[REQUIRED + ["unit_price"]].isna().any(axis=1) | (df["qty"] <= 0)
    for f, n in df[broken].groupby("source_file").size().items():
        note(f, "Missing date, product, quantity or price", n, "Removed")
    df = df[~broken]

    dupes = df.duplicated(subset=COLUMNS, keep="first")
    for f, n in df[dupes].groupby("source_file").size().items():
        note(f, "Duplicate line", n, "Removed")
    df = df[~dupes]

    df = df.sort_values(["date", "order_id"]).reset_index(drop=True)
    df["qty"] = df["qty"].astype(int)
    df["month"] = df["date"].dt.to_period("M").dt.to_timestamp()
    return df, log
