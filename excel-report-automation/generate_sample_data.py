"""Creates realistic *messy* sales exports in sample_data/ to demonstrate the cleaner.

The mess is the kind real exports have: different delimiters and date formats per file,
comma decimals, inconsistent capitalisation and spacing, renamed columns, duplicates,
blank rows and missing values.
"""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

PRODUCTS = {
    "Running Shoes": ("Footwear", 89.99), "Trail Shoes": ("Footwear", 109.99),
    "Yoga Mat": ("Fitness", 24.99), "Dumbbell Set": ("Fitness", 59.99),
    "Road Bike Helmet": ("Cycling", 49.99), "Cycling Gloves": ("Cycling", 19.99),
    "Hiking Backpack 30L": ("Outdoor", 69.99), "Tent 2P": ("Outdoor", 149.99),
    "Swim Goggles": ("Swimming", 12.99), "Football": ("Team Sports", 22.99),
}
STORES = {"Sofia Mall": "Sofia", "Sofia Ring": "Sofia", "Plovdiv Center": "Plovdiv",
          "Varna Grand": "Varna", "Burgas Plaza": "Burgas"}


def messy(text: str, rng: random.Random) -> str:
    return rng.choice([text, text.upper(), text.lower(), f" {text}", f"{text}  "])


def make_rows(month_start: date, n: int, rng: random.Random, start_id: int):
    rows = []
    for k in range(n):
        product = rng.choice(list(PRODUCTS))
        category, price = PRODUCTS[product]
        store = rng.choice(list(STORES))
        day = month_start + timedelta(days=rng.randrange(28))
        # Seasonality: outdoor gear sells more in summer.
        qty = rng.choice([1, 1, 1, 2, 2, 3]) + (2 if category == "Outdoor" and day.month in (6, 7, 8) else 0)
        discount = rng.choice([1, 1, 1, 0.9, 0.8])
        rows.append(dict(order=start_id + k, day=day, store=store, region=STORES[store],
                         product=product, category=category, qty=qty, price=round(price * discount, 2)))
    return rows


def main(out: str = "sample_data", seed: int = 42) -> None:
    rng = random.Random(seed)
    Path(out).mkdir(exist_ok=True)
    order = 10_000
    # Six months, three different export "systems".
    for m in range(1, 7):
        rows = make_rows(date(2026, m, 1), rng.randint(180, 260), rng, order)
        order += len(rows) + 1
        rows += rng.sample(rows, 5)  # duplicated lines, as exports often have
        path = Path(out) / f"sales_2026_{m:02d}.csv"
        if m % 3 == 1:   # system A: comma, ISO dates, English headers
            header = ["Order ID", "Date", "Store", "Region", "Product", "Category", "Qty", "Unit Price"]
            fmt = lambda r: [r["order"], r["day"].isoformat(), messy(r["store"], rng), r["region"],
                             messy(r["product"], rng), r["category"], r["qty"], f'{r["price"]:.2f}']
            delim = ","
        elif m % 3 == 2:  # system B: semicolon, dd.mm.yyyy, comma decimals, other column names
            header = ["order_no", "sale_date", "shop", "region", "item", "category", "quantity", "price"]
            fmt = lambda r: [r["order"], r["day"].strftime("%d.%m.%Y"), messy(r["store"], rng), r["region"],
                             messy(r["product"], rng), r["category"], r["qty"], f'{r["price"]:.2f}'.replace(".", ",")]
            delim = ";"
        else:             # system C: comma, dd/mm/yyyy, revenue column instead of unit price, gaps
            header = ["Order", "Date", "Store", "Region", "Product", "Category", "Units", "Revenue"]
            fmt = lambda r: [r["order"], r["day"].strftime("%d/%m/%Y"), messy(r["store"], rng),
                             "" if rng.random() < 0.05 else r["region"], messy(r["product"], rng), r["category"],
                             r["qty"], f'{r["price"] * r["qty"]:.2f}']
            delim = ","
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, delimiter=delim)
            w.writerow(header)
            for i, r in enumerate(rows):
                w.writerow(fmt(r))
                if i % 97 == 0:
                    w.writerow([""] * len(header))  # blank line
            w.writerow([order, "", "Sofia Mall", "Sofia", "", "", "", ""])  # broken row
    print(f"Wrote 6 messy CSV files to {out}/")


if __name__ == "__main__":
    main()
