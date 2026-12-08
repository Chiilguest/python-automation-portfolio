"""Turn a folder of messy sales CSV exports into one formatted Excel report.

Examples:
    python make_report.py                              # sample_data/ -> output/sales_report.xlsx
    python make_report.py --input exports --out report.xlsx --title "Q2 Sales"
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from clean import clean
from report import build


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", default="sample_data", help="folder with .csv files (default: %(default)s)")
    ap.add_argument("--out", default="output/sales_report.xlsx", help="default: %(default)s")
    ap.add_argument("--title", default="Sales Report")
    args = ap.parse_args(argv)

    files = sorted(Path(args.input).glob("*.csv"))
    if not files:
        print(f"No .csv files in {args.input}/ (run generate_sample_data.py for demo data)", file=sys.stderr)
        return 1
    df, log = clean(files)
    if df.empty:
        print("No usable rows after cleaning.", file=sys.stderr)
        return 1
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    build(df, log, args.out, args.title)
    fixed = sum(entry["Rows"] for entry in log)
    print(f"{len(files)} files -> {len(df):,} clean rows ({fixed:,} rows fixed or removed, see 'Data Quality')")
    print(f"Report: {Path(args.out).resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
