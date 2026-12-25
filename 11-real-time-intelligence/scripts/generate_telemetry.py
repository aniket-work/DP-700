#!/usr/bin/env python3
"""Generate the synthetic Northwind Trail Outfitters telemetry used by Episode 11.

Sources: store POS sales, trail sensors near the stores, and web clickstream events.
Deterministic (fixed seed) so the offline simulator and the KQL inline ingest use the same rows.
Writes data/northwind_telemetry.csv and data/northwind_telemetry.jsonl.
"""
import csv
import json
import os
import random
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data")
os.makedirs(OUT, exist_ok=True)

START = datetime(2026, 12, 25, 9, 0, 0)
STORES = ["S01", "S02", "S03"]
TRAILS = {"S01": "T-RIDGE", "S02": "T-LAKE", "S03": "T-SUMMIT"}
PAGES = ["/", "/boots", "/tents", "/jackets", "/cart", "/checkout"]
rng = random.Random(11)

rows = []


def add(ts, source, store, etype, device, amount, qty, temp, payload):
    rows.append({
        "EventTime": ts.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "SourceSystem": source,
        "StoreId": store,
        "EventType": etype,
        "DeviceId": device,
        "Amount": round(amount, 2),
        "Quantity": qty,
        "TemperatureC": temp,
        "Payload": payload,
    })


for minute in range(60):
    base = START + timedelta(minutes=minute)
    for store in STORES:
        # POS sales: a few per minute, with a burst at store S02 between minute 40 and 44
        n = rng.randint(1, 3)
        if store == "S02" and 40 <= minute <= 44:
            n += 6
        for _ in range(n):
            ts = base + timedelta(seconds=rng.randint(0, 59))
            qty = rng.randint(1, 4)
            amount = qty * rng.choice([19.5, 34.0, 59.0, 89.0, 129.0])
            add(ts, "pos", store, "sale", f"POS-{store}-0{rng.randint(1, 2)}", amount, qty, "",
                {"channel": "store", "payment": rng.choice(["card", "wallet", "cash"])})
        # Trail sensor reading every minute
        ts = base + timedelta(seconds=rng.randint(0, 20))
        temp = round(rng.uniform(-6.0, 3.0), 1)
        if store == "S03" and 30 <= minute <= 33:
            temp = round(rng.uniform(14.0, 17.0), 1)  # sensor fault spike
        add(ts, "trail_sensor", store, "reading", TRAILS[store], 0.0, 0, temp,
            {"trail": TRAILS[store], "humidity": rng.randint(55, 90)})
    # Web clicks: sessions per visitor with gaps
    for _ in range(rng.randint(3, 7)):
        ts = base + timedelta(seconds=rng.randint(0, 59))
        visitor = f"V{rng.randint(1, 12):03d}"
        page = rng.choice(PAGES)
        add(ts, "web", rng.choice(STORES), "click", visitor, 0.0, 0, "",
            {"page": page, "visitor": visitor})

# A few late-arriving POS events (event time earlier than arrival order suggests)
late = START + timedelta(minutes=52, seconds=10)
add(START + timedelta(minutes=47, seconds=5), "pos", "S01", "sale", "POS-S01-01", 59.0, 1, "",
    {"channel": "store", "payment": "card", "late": True, "arrived": late.strftime("%H:%M:%S")})

rows.sort(key=lambda r: r["EventTime"])
cols = ["EventTime", "SourceSystem", "StoreId", "EventType", "DeviceId", "Amount", "Quantity", "TemperatureC", "Payload"]
with open(os.path.join(OUT, "northwind_telemetry.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(cols)
    for r in rows:
        w.writerow([json.dumps(r[c], separators=(",", ":")) if c == "Payload" else r[c] for c in cols])
with open(os.path.join(OUT, "northwind_telemetry.jsonl"), "w", encoding="utf-8") as f:
    for r in rows:
        f.write(json.dumps(r, separators=(",", ":")) + "\n")
print(f"rows {len(rows)}")
