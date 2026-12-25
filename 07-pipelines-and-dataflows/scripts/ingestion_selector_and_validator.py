#!/usr/bin/env python3
"""Offline ingestion selector and validator for DP-700 Episode 07.

Northwind Trail Outfitters, workspace test-lab.

  python3 scripts/ingestion_selector_and_validator.py            # validate, cleanse, and walk the exam scenarios
  python3 scripts/ingestion_selector_and_validator.py validate   # validate the daily CSV batches only
  python3 scripts/ingestion_selector_and_validator.py cleanse    # show the Dataflow Gen2 cleansing result
  python3 scripts/ingestion_selector_and_validator.py decide     # DP-700 batch ingestion decision scenarios

Standard library only. No secrets, no network, no absolute paths.
"""
import csv
import glob
import os
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
EXPECTED_COLUMNS = ["order_id", "order_date", "store_id", "store_name", "product_sku",
                    "product_name", "quantity", "unit_price", "channel", "customer_email"]


def batch_files():
    return sorted(glob.glob(os.path.join(DATA, "northwind_daily_orders_*.csv")))


def read_rows(path):
    with open(path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        return reader.fieldnames, list(reader)


def to_int(v):
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return None


def to_float(v):
    try:
        return float(str(v).strip())
    except (TypeError, ValueError):
        return None


def row_problems(row):
    problems = []
    if not (row.get("order_id") or "").strip():
        problems.append("missing order_id")
    if not (row.get("order_date") or "").strip():
        problems.append("missing order_date")
    q = to_int(row.get("quantity"))
    if q is None:
        problems.append("quantity is not a whole number")
    elif q <= 0:
        problems.append("quantity is not positive")
    if to_float(row.get("unit_price")) is None:
        problems.append("unit_price is not a number")
    return problems


def cosmetic_issues(row):
    issues = []
    for col in ("store_name", "product_name", "channel"):
        v = row.get(col) or ""
        if v != v.strip():
            issues.append(col + " has extra spaces")
    sn = (row.get("store_name") or "").strip()
    if sn and sn != sn.title():
        issues.append("store_name casing")
    pn = (row.get("product_name") or "").strip()
    if pn and pn != pn.title():
        issues.append("product_name casing")
    ch = (row.get("channel") or "").strip()
    if ch and ch != ch.lower():
        issues.append("channel casing")
    return issues


def validate(verbose=True):
    files = batch_files()
    total = 0
    invalid = 0
    cosmetic = 0
    dupes = 0
    for path in files:
        cols, rows = read_rows(path)
        name = os.path.basename(path)
        ids = Counter((r.get("order_id") or "").strip() for r in rows)
        file_dupes = sum(c - 1 for c in ids.values() if c > 1)
        dupes += file_dupes
        total += len(rows)
        print(f"[{name}] columns ok: {cols == EXPECTED_COLUMNS} | rows: {len(rows)} | duplicate order_id rows: {file_dupes}")
        for i, r in enumerate(rows, start=2):
            probs = row_problems(r)
            cos = cosmetic_issues(r)
            if probs:
                invalid += 1
                if verbose:
                    print(f"   line {i:>2} {r.get('order_id') or '(blank)':<10} INVALID : {', '.join(probs)}")
            if cos:
                cosmetic += 1
                if verbose:
                    print(f"   line {i:>2} {r.get('order_id') or '(blank)':<10} CLEANSE : {', '.join(cos)}")
    print(f"Batches: {len(files)} | rows: {total} | invalid rows: {invalid} | rows needing trim or casing fixes: {cosmetic} | duplicate rows: {dupes}")
    return {"files": len(files), "rows": total, "invalid": invalid, "cosmetic": cosmetic, "dupes": dupes}


def cleanse():
    """Apply the same rules as dataflow/df_northwind_cleanse_orders.pq."""
    kept = []
    seen = set()
    removed = Counter()
    for path in batch_files():
        _, rows = read_rows(path)
        for r in rows:
            r = {k: (v or "").strip() for k, v in r.items()}
            r["store_name"] = r["store_name"].title()
            r["product_name"] = r["product_name"].title()
            r["channel"] = r["channel"].lower()
            probs = row_problems(r)
            if probs:
                removed[probs[0]] += 1
                continue
            if r["order_id"] in seen:
                removed["duplicate order_id"] += 1
                continue
            seen.add(r["order_id"])
            r["quantity"] = to_int(r["quantity"])
            r["unit_price"] = to_float(r["unit_price"])
            r["line_amount"] = round(r["quantity"] * r["unit_price"], 2)
            kept.append(r)
    print("=== DATAFLOW GEN2 CLEANSING RESULT (silver_daily_orders_clean) ===")
    print(f"{'order_id':<10} {'order_date':<11} {'store_name':<19} {'product_name':<19} {'channel':<7} {'qty':>3} {'price':>7} {'amount':>8}")
    for r in sorted(kept, key=lambda x: (x["order_date"], x["order_id"])):
        print(f"{r['order_id']:<10} {r['order_date']:<11} {r['store_name']:<19} {r['product_name']:<19} {r['channel']:<7} {r['quantity']:>3} {r['unit_price']:>7.2f} {r['line_amount']:>8.2f}")
    print("Removed rows by reason:")
    for reason, n in sorted(removed.items()):
        print(f"   {reason:<32} {n}")
    by_store = Counter()
    for r in kept:
        by_store[r["store_name"]] += r["line_amount"]
    print("Sales by store:")
    for store, amt in sorted(by_store.items(), key=lambda x: -x[1]):
        print(f"   {store:<19} {amt:>9.2f}")
    print(f"Clean rows kept: {len(kept)} | rows removed: {sum(removed.values())}")
    return kept, removed


SCENARIOS = [
    {
        "id": 1,
        "need": "Land hundreds of daily CSV files from a lake folder into a bronze Lakehouse table, no transformation, scheduled, lowest effort.",
        "answer": "Pipeline Copy activity",
        "why": "Copy activity is the low code, high scale ingestion tool. Get Metadata plus ForEach handles many files, and parameters make the folder and date reusable.",
    },
    {
        "id": 2,
        "need": "Business analysts must trim, fix casing, filter invalid rows and load a cleansed table, with no code, low to medium volume.",
        "answer": "Dataflow Gen2",
        "why": "Dataflow Gen2 gives Power Query transformations (300+ functions) and data destinations such as Lakehouse, Warehouse, Azure SQL and KQL database.",
    },
    {
        "id": 3,
        "need": "Complex cleansing and joins across semi structured files at large scale, with reusable Python logic and unit tests.",
        "answer": "Spark Notebook",
        "why": "Notebooks are code first, handle large volumes with distributed Spark, and support complex logic that Power Query would make hard to maintain.",
    },
    {
        "id": 4,
        "need": "A SQL developer wants the highest throughput load of staged files into a Warehouse table as part of T-SQL logic.",
        "answer": "T-SQL COPY INTO",
        "why": "COPY INTO is the recommended high throughput T-SQL ingestion statement for Warehouse, reading from Azure storage or OneLake lakehouse folders.",
    },
    {
        "id": 5,
        "need": "A Dataflow Gen2 reads 400 MB of Parquet from ADLS Gen2, only selects and renames columns, and writes to a Lakehouse table.",
        "answer": "Dataflow Gen2 with Fast Copy",
        "why": "Fast copy uses the Copy activity backend. File sources need CSV or Parquet of at least 100 MB, only light file transformations are allowed, and the output must be a Lakehouse.",
    },
    {
        "id": 6,
        "need": "A nightly load must continue when a few rows have incompatible types, and the skipped rows must be logged for review.",
        "answer": "Pipeline Copy activity with fault tolerance",
        "why": "Copy activity fault tolerance skips incompatible rows instead of failing, and logging records the skipped rows.",
    },
]


def decide():
    print("=== DP-700 BATCH INGESTION DECISION SCENARIOS ===")
    for s in SCENARIOS:
        print(f"[{s['id']}] {s['need']}")
        print(f"     Best choice: {s['answer']}")
        print(f"     Why: {s['why']}")
    print()
    print("=== QUICK MATRIX ===")
    print(f"{'Option':<22} {'Style':<10} {'Transformations':<18} {'Best for'}")
    print(f"{'Copy activity':<22} {'low code':<10} {'light':<18} {'high scale ingestion and orchestration'}")
    print(f"{'Dataflow Gen2':<22} {'low code':<10} {'low to high (M)':<18} {'visual cleansing, multiple destinations'}")
    print(f"{'Spark notebook':<22} {'code':<10} {'low to high':<18} {'complex logic at scale'}")
    print(f"{'T-SQL COPY INTO':<22} {'code':<10} {'none on load':<18} {'highest throughput load into Warehouse'}")


def main(argv):
    mode = argv[1] if len(argv) > 1 else "all"
    if mode not in ("all", "validate", "cleanse", "decide"):
        print(__doc__)
        return 2
    if not batch_files():
        print("No daily order batches found in data/")
        return 1
    if mode in ("all", "validate"):
        print("=== VALIDATE NORTHWIND DAILY ORDER BATCHES ===")
        validate()
        print()
    if mode in ("all", "cleanse"):
        cleanse()
        print()
    if mode in ("all", "decide"):
        decide()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
