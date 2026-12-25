#!/usr/bin/env python3
"""Offline streaming and KQL simulator for DP-700 Episode 11.

Runs without Fabric, Spark or network access. It replays the synthetic Northwind
Trail Outfitters telemetry and demonstrates:
  windows    tumbling, hopping, sliding, session and snapshot windows
  kql        the core KQL operators used in the lab (where, summarize, bin, arg_max,
             dcount, percentile, join, union, parse_json, mv-expand)
  policies   update policy behavior, materialized view freshness, batching vs streaming
  anomaly    a simple series anomaly score like series_decompose_anomalies
  spark      Spark Structured Streaming vs Eventstream trade-offs

Usage: python3 scripts/streaming_simulator.py [windows|kql|policies|anomaly|spark|all]
"""
import csv
import json
import math
import os
import sys
from collections import defaultdict
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "northwind_telemetry.csv")


def load():
    rows = []
    with open(DATA, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            r["t"] = datetime.strptime(r["EventTime"], "%Y-%m-%dT%H:%M:%SZ")
            r["Amount"] = float(r["Amount"])
            r["Quantity"] = int(r["Quantity"])
            r["TemperatureC"] = float(r["TemperatureC"]) if r["TemperatureC"] else None
            r["Payload"] = json.loads(r["Payload"])
            rows.append(r)
    rows.sort(key=lambda r: r["t"])
    return rows


def hm(t):
    return t.strftime("%H:%M")


def floor_to(t, minutes):
    m = (t.minute // minutes) * minutes
    return t.replace(minute=m, second=0, microsecond=0)


def percentile(values, p):
    if not values:
        return 0.0
    s = sorted(values)
    k = (len(s) - 1) * p / 100.0
    lo, hi = math.floor(k), math.ceil(k)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def windows(rows):
    pos = [r for r in rows if r["SourceSystem"] == "pos"]
    start = datetime(2026, 12, 25, 9, 0)
    print("=== WINDOWING FUNCTIONS (POS sales, S02 burst around 09:40 to 09:44) ===")
    print()
    print("--- Tumbling: fixed 5 minute windows, no overlap, each event in exactly one window ---")
    tum = defaultdict(lambda: [0, 0.0])
    for r in pos:
        k = floor_to(r["t"], 5)
        tum[k][0] += 1
        tum[k][1] += r["Amount"]
    print(f"{'window':<15}{'sales':>7}{'revenue':>11}")
    for k in sorted(tum):
        print(f"{hm(k)}-{hm(k + timedelta(minutes=5)):<9}{tum[k][0]:>7}{tum[k][1]:>11.1f}")
    print(f"events counted {sum(v[0] for v in tum.values())} of {len(pos)} (each event once)")

    print()
    print("--- Hopping: 5 minute windows that hop every 1 minute, events appear in several windows ---")
    hop = defaultdict(int)
    memberships = 0
    for r in pos:
        last = floor_to(r["t"], 1)
        first = floor_to(r["t"] - timedelta(minutes=4), 1)
        w = first
        while w <= last:
            hop[w] += 1
            memberships += 1
            w += timedelta(minutes=1)
    print(f"{'window':<15}{'sales':>7}")
    for k in sorted(hop):
        if start + timedelta(minutes=36) <= k <= start + timedelta(minutes=46):
            print(f"{hm(k)}-{hm(k + timedelta(minutes=5)):<9}{hop[k]:>7}")
    print(f"window memberships {memberships} for {len(pos)} events (overlap is expected)")

    print()
    print("--- Sliding: a window is emitted when an event enters or leaves it; never empty ---")
    sensors = [r for r in rows if r["SourceSystem"] == "trail_sensor" and r["DeviceId"] == "T-SUMMIT"]
    emitted = 0
    shown = 0
    for e in sensors:
        inside = [x for x in sensors if e["t"] - timedelta(minutes=3) < x["t"] <= e["t"]]
        if inside:
            emitted += 1
            if datetime(2026, 12, 25, 9, 29) <= e["t"] <= datetime(2026, 12, 25, 9, 35) and shown < 7:
                avg = sum(x["TemperatureC"] for x in inside) / len(inside)
                print(f"window ending {e['t'].strftime('%H:%M:%S')}  readings {len(inside)}  avg temp {avg:5.1f} C")
                shown += 1
    print(f"sliding windows emitted {emitted}, empty windows 0")

    print()
    print("--- Session: groups web clicks per visitor until a 5 minute gap closes the session ---")
    web = [r for r in rows if r["SourceSystem"] == "web"]
    by_visitor = defaultdict(list)
    for r in web:
        by_visitor[r["DeviceId"]].append(r["t"])
    sessions = []
    for v, times in by_visitor.items():
        times.sort()
        s_start = times[0]
        prev = times[0]
        n = 1
        for t in times[1:]:
            if t - prev >= timedelta(minutes=5) or t - s_start >= timedelta(minutes=30):
                sessions.append((v, s_start, prev, n))
                s_start, n = t, 0
            prev = t
            n += 1
        sessions.append((v, s_start, prev, n))
    sessions.sort()
    print(f"{'visitor':<9}{'start':<8}{'end':<8}{'clicks':>7}")
    for v, a, b, n in sessions[:8]:
        print(f"{v:<9}{hm(a):<8}{hm(b):<8}{n:>7}")
    print(f"sessions {len(sessions)} from {len(web)} clicks by {len(by_visitor)} visitors (timeout 5m, max 30m)")

    print()
    print("--- Snapshot: groups events that share exactly the same timestamp ---")
    snap = defaultdict(int)
    for r in rows:
        snap[r["t"]] += 1
    multi = sorted((t, n) for t, n in snap.items() if n > 1)
    for t, n in multi[:5]:
        print(f"timestamp {t.strftime('%H:%M:%S')}  events {n}")
    print(f"timestamps shared by more than one event: {len(multi)}")


def kql(rows):
    print("=== CORE KQL OPERATORS ON THE CURATED TELEMETRY ===")
    pos = [r for r in rows if r["SourceSystem"] == "pos"]
    print()
    print("--- where, project, extend, top ---")
    top = sorted(pos, key=lambda r: -(r["Amount"] / r["Quantity"]))[:5]
    for r in top:
        print(f"{r['EventTime'][11:19]}  {r['StoreId']}  amount {r['Amount']:>7.1f}  qty {r['Quantity']}  unit price {r['Amount'] / r['Quantity']:.1f}")

    print()
    print("--- summarize by StoreId: revenue, dcount(DeviceId), percentile(Amount, 95) ---")
    print(f"{'store':<7}{'sales':>7}{'revenue':>10}{'devices':>9}{'p95':>9}")
    for s in sorted({r["StoreId"] for r in pos}):
        rs = [r for r in pos if r["StoreId"] == s]
        print(f"{s:<7}{len(rs):>7}{sum(r['Amount'] for r in rs):>10.1f}{len({r['DeviceId'] for r in rs}):>9}{percentile([r['Amount'] for r in rs], 95):>9.1f}")

    print()
    print("--- arg_max(EventTime, TemperatureC) by DeviceId ---")
    latest = {}
    for r in rows:
        if r["SourceSystem"] == "trail_sensor":
            d = r["DeviceId"]
            if d not in latest or r["t"] >= latest[d]["t"]:
                latest[d] = r
    for d in sorted(latest):
        print(f"{d:<10}{latest[d]['EventTime'][11:19]}  {latest[d]['TemperatureC']:>5.1f} C")

    print()
    print("--- join kind=inner with the Stores dimension, and union ---")
    stores = {"S01": ("Northwind Ridge Store", "North"), "S02": ("Northwind Lake Store", "East"), "S03": ("Northwind Summit Store", "West")}
    for s in sorted(stores):
        rev = sum(r["Amount"] for r in pos if r["StoreId"] == s)
        print(f"{stores[s][0]:<24}{stores[s][1]:<7}{rev:>10.1f}")
    u = [r for r in rows if r["StoreId"] == "S01" and r["SourceSystem"] in ("pos", "web")]
    print(f"union of S01 pos and web events: {len(u)}")

    print()
    print("--- parse_json(Payload) and mv-expand bag_keys ---")
    keys = defaultdict(int)
    for r in rows:
        for k in r["Payload"]:
            keys[k] += 1
    for k in sorted(keys, key=lambda k: -keys[k]):
        print(f"{k:<10}{keys[k]:>6}")


def policies(rows):
    print("=== EVENTHOUSE POLICIES ===")
    print()
    print("--- Update policy: runs only on rows ingested AFTER the policy is created ---")
    before = len(rows)
    after_policy = 3
    print(f"rows in TelemetryRaw before the policy   {before}")
    print(f"rows copied to TelemetryCurated by policy {0}  (existing rows are not reprocessed)")
    print(f"backfill with .set-or-append              {before}")
    print(f"new rows ingested after the policy        {after_policy}  -> policy writes {after_policy} curated rows")
    print(f"TelemetryCurated total                    {before + after_policy}")
    print("IsTransactional false (default): a failed policy does not fail the source ingestion.")
    print("IsTransactional true: a failed policy fails the ingestion into the source table.")

    print()
    print("--- Materialized view: materialized part plus the not yet materialized delta ---")
    mv = defaultdict(int)
    for r in rows:
        if r["SourceSystem"] == "pos":
            mv[(r["StoreId"], floor_to(r["t"], 1))] += 1
    print(f"TelemetryByStoreMinute groups {len(mv)}; a query on the view always returns current results")

    print()
    print("--- Ingestion latency: batching policy vs streaming ingestion ---")
    print(f"{'mode':<28}{'max delay':<14}{'best for'}")
    print(f"{'queued, default batching':<28}{'5 minutes':<14}{'throughput'}")
    print(f"{'queued, low latency batching':<28}{'20 to 30 s':<14}{'near real time'}")
    print(f"{'streaming ingestion':<28}{'few seconds':<14}{'low latency, small per table rates'}")

    print()
    print("--- Hot cache vs cold storage ---")
    print("caching hot = 7d keeps the last 7 days on local SSD; older data stays in cold storage")
    print("retention softdelete = 30d removes data older than 30 days")
    print("OneLake availability writes a Delta Parquet copy that other Fabric engines can query")


def anomaly(rows):
    print("=== ANOMALY DETECTION (make-series + series_decompose_anomalies) ===")
    start = datetime(2026, 12, 25, 9, 0)
    for store in ("S01", "S02", "S03"):
        series = [0] * 60
        for r in rows:
            if r["SourceSystem"] == "pos" and r["StoreId"] == store:
                series[int((r["t"] - start).total_seconds() // 60)] += 1
        n = len(series)
        xs = list(range(n))
        mx, my = sum(xs) / n, sum(series) / n
        b = sum((x - mx) * (y - my) for x, y in zip(xs, series)) / sum((x - mx) ** 2 for x in xs)
        a = my - b * mx
        resid = [y - (a + b * x) for x, y in zip(xs, series)]
        med = sorted(resid)[n // 2]
        mad = sorted(abs(v - med) for v in resid)[n // 2] or 1.0
        flags = [(i, series[i], (resid[i] - med) / (1.4826 * mad)) for i in range(n)]
        hits = [(i, c, s) for i, c, s in flags if abs(s) >= 3.0]
        print(f"{store}: anomalies {len(hits)}" + ("".join(f"  at {hm(start + timedelta(minutes=i))} ({c} sales, score {s:.1f})" for i, c, s in hits)))

    temps = defaultdict(list)
    for r in rows:
        if r["SourceSystem"] == "trail_sensor":
            temps[r["DeviceId"]].append((r["t"], r["TemperatureC"]))
    for d in sorted(temps):
        vals = [v for _, v in temps[d]]
        med = sorted(vals)[len(vals) // 2]
        mad = sorted(abs(v - med) for v in vals)[len(vals) // 2] or 0.1
        hits = [(t, v) for t, v in temps[d] if abs(v - med) / (1.4826 * mad) >= 3.0]
        span = f"{hits[0][0].strftime('%H:%M')} to {hits[-1][0].strftime('%H:%M')}" if hits else "-"
        print(f"{d}: temperature anomalies {len(hits)}  {span}")


def spark():
    print("=== SPARK STRUCTURED STREAMING VS EVENTSTREAM ===")
    print(f"{'need':<38}{'prefer':<26}{'why'}")
    rows = [
        ("No code routing and transforms", "Eventstream", "canvas operators, sample data, many connectors"),
        ("Complex code, ML, custom sinks", "Spark Structured Streaming", "PySpark or Scala, foreachBatch, Delta MERGE"),
        ("Sub minute latency, KQL analytics", "Eventstream to Eventhouse", "KQL, materialized views, update policies"),
        ("Scheduled incremental processing", "Spark availableNow", "checkpoint resumes offsets, then stops"),
        ("Exactly once style file sink", "Spark with checkpoint", "checkpoint plus idempotent Delta writes"),
        ("React with an alert or action", "Activator", "rules on streams, dashboards or events"),
    ]
    for a, b, c in rows:
        print(f"{a:<38}{b:<28}{c}")
    print()
    print("Spark reminders: checkpointLocation stores offsets and state; withWatermark bounds late data;")
    print("triggers are processing time, available now and real time mode; append is the default output mode.")
    print("Eventstream delivery is at least once, so design destinations to tolerate duplicates.")


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    rows = load()
    parts = {"windows": lambda: windows(rows), "kql": lambda: kql(rows), "policies": lambda: policies(rows),
             "anomaly": lambda: anomaly(rows), "spark": spark}
    if cmd == "all":
        for k in ("windows", "kql", "policies", "anomaly", "spark"):
            parts[k]()
            print()
    elif cmd in parts:
        parts[cmd]()
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
