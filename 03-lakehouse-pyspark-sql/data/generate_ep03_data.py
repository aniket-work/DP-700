#!/usr/bin/env python3
"""Generate the synthetic Episode 03 data for Northwind Trail Outfitters (fictional).

Outputs (deterministic, seed 700):
  northwind_customers.json          60 customers (JSON array) with a few missing loyalty tiers and emails
  northwind_returns.parquet         product returns that reference Episode 01 order ids, a few missing reasons
  northwind_web_events_dirty.csv    website clickstream with intentional duplicate events and missing values

Usage: python generate_ep03_data.py [--orders path/to/northwind_orders.csv]
The Episode 01 orders file is only used to pick real order ids for the returns.
Requires pyarrow for the Parquet file.
"""
import argparse, csv, json, os, random
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
SEED = 700

FIRST = ["Ava", "Liam", "Maya", "Noah", "Zoe", "Ethan", "Iris", "Owen", "Lena", "Caleb", "Nora", "Miles",
         "Ruby", "Jonah", "Clara", "Felix", "Hazel", "Silas", "June", "Theo", "Elena", "Marcus", "Priya", "Diego"]
LAST = ["Carter", "Nguyen", "Patel", "Brooks", "Kim", "Alvarez", "Hughes", "Singh", "Morgan", "Fischer",
        "Reyes", "Bennett", "Okafor", "Larsen", "Costa", "Walsh"]
STORES = [f"S{i:02d}" for i in range(1, 13)]
TIERS = ["Bronze", "Silver", "Gold", None]
REGIONS = {"S01": "West", "S02": "West", "S03": "West", "S04": "West", "S05": "Central", "S06": "Central",
           "S07": "Central", "S08": "East", "S09": "East", "S10": "East", "S11": "East", "S12": "West"}


def gen_customers(rng):
    rows = []
    for i in range(1, 61):
        fn, ln = rng.choice(FIRST), rng.choice(LAST)
        store = rng.choice(STORES)
        tier = rng.choices(TIERS, weights=[45, 30, 17, 8])[0]
        email = None if rng.random() < 0.08 else f"{fn.lower()}.{ln.lower()}{i}.at.example"
        signup = datetime(2023, 1, 1) + timedelta(days=rng.randint(0, 1000))
        rows.append({
            "customer_id": f"C{i:04d}",
            "customer_name": f"{fn} {ln}",
            "email": email,
            "loyalty_tier": tier,
            "home_store_id": store,
            "region": REGIONS[store],
            "signup_date": signup.strftime("%Y-%m-%d"),
            "marketing_opt_in": rng.random() < 0.6,
        })
    return rows


def load_orders(path):
    if path and os.path.exists(path):
        with open(path, newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    return []


def gen_returns(rng, orders):
    reasons = ["Wrong size", "Changed mind", "Damaged in transit", "Defective", None]
    rows = []
    if orders:
        picked = rng.sample(orders, 28)
    else:
        picked = [{"order_id": f"ORD{rng.randint(1, 200):05d}", "product_id": f"P{rng.randint(1, 40):03d}",
                   "order_date": "2025-06-01", "quantity": "1", "sales_amount": "80.00"} for _ in range(28)]
    for i, o in enumerate(sorted(picked, key=lambda r: r["order_id"]), start=1):
        od = datetime.strptime(o["order_date"], "%Y-%m-%d")
        qty = max(1, int(float(o["quantity"])))
        rq = 1 if qty == 1 else rng.randint(1, qty)
        refund = round(float(o["sales_amount"]) * rq / qty, 2)
        rows.append({
            "return_id": f"RET{i:04d}",
            "order_id": o["order_id"],
            "product_id": o["product_id"],
            "return_date": (od + timedelta(days=rng.randint(3, 40))).date(),
            "return_quantity": rq,
            "return_reason": rng.choices(reasons, weights=[30, 30, 18, 14, 8])[0],
            "refund_amount": refund,
        })
    return rows


def gen_web_events(rng, customers):
    types = ["page_view", "page_view", "page_view", "search", "add_to_cart", "checkout", "purchase"]
    devices = ["mobile", "desktop", "tablet", None]
    pages = ["/", "/backpacks", "/tents", "/boots", "/jackets", "/sale", "/cart", "/checkout"]
    rows = []
    start = datetime(2026, 3, 1, 6, 0, 0)
    n = 1
    for _ in range(420):
        session = f"SES{rng.randint(1, 140):04d}"
        cust = None if rng.random() < 0.12 else rng.choice(customers)["customer_id"]
        et = rng.choice(types)
        t = start + timedelta(minutes=rng.randint(0, 60 * 24 * 30))
        rows.append({
            "event_id": f"EV{n:05d}",
            "event_time": t.strftime("%Y-%m-%d %H:%M:%S"),
            "session_id": session,
            "customer_id": cust or "",
            "event_type": et,
            "page": rng.choice(pages),
            "product_id": (f"P{rng.randint(1, 40):03d}" if et in ("add_to_cart", "purchase") else ""),
            "device": rng.choice(devices) or "",
        })
        n += 1
    # Intentional duplicates: the clickstream export was replayed, so 36 events appear twice
    # (30 exact copies and 6 late re-sends with a later event_time but the same event_id).
    dups = rng.sample(rows, 36)
    for k, d in enumerate(dups):
        c = dict(d)
        if k >= 30:
            t = datetime.strptime(c["event_time"], "%Y-%m-%d %H:%M:%S") + timedelta(seconds=rng.randint(20, 300))
            c["event_time"] = t.strftime("%Y-%m-%d %H:%M:%S")
        rows.append(c)
    rng.shuffle(rows)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--orders", default=os.path.join(HERE, "..", "..", "01-exam-overview-and-fabric-foundations",
                                                     "data", "northwind_orders.csv"))
    a = ap.parse_args()
    rng = random.Random(SEED)

    customers = gen_customers(rng)
    with open(os.path.join(HERE, "northwind_customers.json"), "w", encoding="utf-8") as f:
        json.dump(customers, f, indent=2)
        f.write("\n")

    returns = gen_returns(rng, load_orders(a.orders))
    import pyarrow as pa
    import pyarrow.parquet as pq
    schema = pa.schema([
        ("return_id", pa.string()), ("order_id", pa.string()), ("product_id", pa.string()),
        ("return_date", pa.date32()), ("return_quantity", pa.int32()), ("return_reason", pa.string()),
        ("refund_amount", pa.float64()),
    ])
    pq.write_table(pa.Table.from_pylist(returns, schema=schema), os.path.join(HERE, "northwind_returns.parquet"),
                   compression="snappy")

    events = gen_web_events(rng, customers)
    cols = ["event_id", "event_time", "session_id", "customer_id", "event_type", "page", "product_id", "device"]
    with open(os.path.join(HERE, "northwind_web_events_dirty.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(events)

    ids = [e["event_id"] for e in events]
    print(f"customers: {len(customers)}  returns: {len(returns)}  web events: {len(events)} "
          f"(distinct event_id {len(set(ids))}, duplicate rows {len(ids) - len(set(ids))})")


if __name__ == "__main__":
    main()
