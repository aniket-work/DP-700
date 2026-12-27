#!/usr/bin/env python3
"""Offline monitoring and optimization walkthrough for DP-700 Episode 12.

Northwind Trail Outfitters. No Fabric connection is needed.
Usage: python3 scripts/monitoring_walkthrough.py [hub|spark|warehouse|kql|tuning|capacity|all]
"""
import sys

BEATS = {}


def beat(name):
    def deco(fn):
        BEATS[name] = fn
        return fn
    return deco


@beat("hub")
def hub():
    print("=== MONITORING HUB: NORTHWIND RUNS IN test-lab ===")
    rows = [
        ("pl_northwind_orchestrate_medallion", "Pipeline", "Succeeded", "00:03:12"),
        ("10_orchestrate_dag_runmultiple", "Notebook", "Succeeded", "00:04:48"),
        ("pl_northwind_orchestrate_medallion", "Pipeline", "Failed", "00:01:05"),
        ("Refresh gold semantic model", "Semantic model", "Succeeded", "00:00:41"),
        ("es_northwind_orders_stream", "Eventstream", "In progress", "02:15:09"),
    ]
    print(f"{'Item':38} {'Type':15} {'Status':12} {'Duration'}")
    for r in rows:
        print(f"{r[0]:38} {r[1]:15} {r[2]:12} {r[3]}")
    print()
    print("Failed pipeline detail:")
    print("  Activity : Copy_Orders_To_Bronze")
    print("  Error    : The column mapping does not match the sink table.")
    print("  Action   : fix the mapping, then rerun the pipeline.")
    print("Filters: item type, status, start time, workspace. Actions: retry, cancel, open details.")


@beat("spark")
def spark():
    print("=== SPARK UI: STAGE SKEW AND SPILL ===")
    print(f"{'Task':6} {'Store':6} {'Rows':>10} {'Duration':>10} {'Spill MB':>9}")
    tasks = [("0", "S01", 120400, "6 s", 0), ("1", "S02", 118900, "6 s", 0),
             ("2", "S03", 121100, "6 s", 0), ("3", "S04", 2450000, "94 s", 812)]
    for t in tasks:
        print(f"{t[0]:6} {t[1]:6} {t[2]:>10} {t[3]:>10} {t[4]:>9}")
    print()
    print("Diagnosis: task 3 holds store S04 with about 20 times more rows. That is data skew.")
    print("Fixes: AQE skew join handling, salting the key, or broadcasting the small table.")
    print("Spill: task 3 wrote 812 MB to disk because it did not fit in memory.")


@beat("warehouse")
def warehouse():
    print("=== WAREHOUSE QUERY INSIGHTS: wh_northwind_analytics ===")
    print("queryinsights.long_running_queries")
    print(f"{'Query shape':44} {'Median ms':>10} {'Runs':>6}")
    print(f"{'SELECT ... FROM fact_store_sales JOIN ...':44} {48210:>10} {18:>6}")
    print(f"{'SELECT store_id, SUM(sales_amount) ...':44} {1310:>10} {240:>6}")
    print()
    print("queryinsights.frequently_run_queries")
    print(f"{'SELECT store_id, SUM(sales_amount) ...':44} {'runs':>10} {240:>6}")
    print()
    print("sys.dm_exec_requests (running now)")
    print(f"{'session_id':10} {'status':10} {'elapsed ms':>10}")
    print(f"{57:<10} {'running':10} {2405000:>10}")
    print("Only a workspace Admin can stop session 57 with: KILL 57;")


@beat("kql")
def kql():
    print("=== EVENTHOUSE DIAGNOSTICS: eh_northwind_telemetry ===")
    print(".show queries | top 3 by Duration")
    print(f"{'Duration':10} {'State':10} {'Text'}")
    print(f"{'00:00:07':10} {'Completed':10} TelemetryRaw | where Payload contains 'card'")
    print(f"{'00:00:01':10} {'Completed':10} TelemetryRaw | where SourceSystem has 'pos'")
    print(f"{'00:00:01':10} {'Completed':10} TelemetryByStoreMinute | take 10")
    print()
    print(".show ingestion failures")
    print("  (no rows)  Ingestion failures from management commands are kept for 14 days.")
    print()
    print(".show table TelemetryRaw details")
    print(f"{'TotalExtents':13} {'TotalRows':10} {'HotExtents':11} {'HotRows':8}")
    print(f"{3:<13} {860:<10} {3:<11} {860:<8}")


@beat("tuning")
def tuning():
    print("=== DELTA MAINTENANCE: ep12_orders_small_files ===")
    print(f"{'Step':34} {'numFiles':>8} {'Note'}")
    steps = [
        ("after 12 small appends", 48, "small file problem"),
        ("OPTIMIZE", 1, "compacted"),
        ("OPTIMIZE VORDER", 1, "V-Order layout for faster reads"),
        ("OPTIMIZE ZORDER BY (store_id)", 1, "rows colocated by store"),
        ("VACUUM RETAIN 168 HOURS DRY RUN", 1, "lists old files, deletes nothing"),
    ]
    for s in steps:
        print(f"{s[0]:34} {s[1]:>8} {s[2]}")
    print()
    print("Default VACUUM retention is 7 days (168 hours). Shorter retention reduces time travel.")
    print()
    print("=== QUERY TUNING CHOICES ===")
    print("  broadcast()      small dimension joined to a large fact")
    print("  AQE              adjusts joins and partitions at runtime")
    print("  Native engine    vectorized C++ execution for Parquet and Delta")
    print("  has vs contains  has matches a whole term and is faster")
    print("  time filter      put the EventTime filter first in KQL")


@beat("capacity")
def capacity():
    print("=== CAPACITY THROTTLING STAGES (CONCEPTUAL) ===")
    print(f"{'Future capacity used':28} {'Stage':24} {'Effect'}")
    rows = [
        ("up to 10 minutes", "Overage protection", "no throttling"),
        ("10 to 60 minutes", "Interactive delay", "interactive jobs delayed 20 seconds"),
        ("60 minutes to 24 hours", "Interactive rejection", "interactive jobs rejected"),
        ("more than 24 hours", "Background rejection", "all new requests rejected"),
    ]
    for r in rows:
        print(f"{r[0]:28} {r[1]:24} {r[2]}")
    print()
    print("Bursting: an operation can temporarily use more compute than the SKU.")
    print("Smoothing: interactive 5 to 64 minutes, background 24 hours.")


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    names = list(BEATS) if which == "all" else [which]
    for n in names:
        if n not in BEATS:
            print("Unknown beat:", n, "choices:", ", ".join(BEATS))
            sys.exit(2)
        BEATS[n]()
        print()
    print("SUMMARY: monitor first, read the error, then tune the table, the query or the capacity.")


if __name__ == "__main__":
    main()
