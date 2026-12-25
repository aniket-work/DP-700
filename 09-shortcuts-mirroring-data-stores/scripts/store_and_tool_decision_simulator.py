#!/usr/bin/env python3
"""Store and tool decision simulator for DP-700 Episode 09.

Northwind Trail Outfitters scenario. Standard library only, no network, no secrets.

Usage:
  python3 scripts/store_and_tool_decision_simulator.py            run every demonstration
  python3 scripts/store_and_tool_decision_simulator.py stores     data store decision matrix
  python3 scripts/store_and_tool_decision_simulator.py movement   shortcut vs mirroring vs copy
  python3 scripts/store_and_tool_decision_simulator.py tools      ingestion and transformation tools
  python3 scripts/store_and_tool_decision_simulator.py sprawl     copy sprawl vs zero-copy shortcuts
  python3 scripts/store_and_tool_decision_simulator.py exam       DP-700 exam scenarios (answer key)
"""
import sys

STORES = [
    # store, best for, write engine, transactions, languages, OneLake by default
    ("Lakehouse", "Big data, ML, unstructured to structured data", "Spark (PySpark, Spark SQL)", "Delta ACID per table", "Spark, read-only T-SQL", "Yes"),
    ("Warehouse", "Enterprise DW, star schema, SQL BI", "T-SQL DML and DDL", "Multi-table ACID", "T-SQL", "Yes"),
    ("Eventhouse", "Streaming, telemetry, time series, JSON", "KQL ingestion, update policies", "Append oriented", "KQL, T-SQL", "Opt-in"),
    ("SQL database", "Operational OLTP apps, enforced keys", "T-SQL", "Full OLTP ACID", "T-SQL", "Yes (auto mirrored)"),
]

MOVEMENT = [
    # method, data copied, freshness, transform, best when
    ("Shortcut", "No (pointer)", "Live, reads the source", "None", "Data already in OneLake or external lake storage"),
    ("Mirroring", "Yes, managed replica", "Near real time, continuous", "None (replica)", "Operational database must land as Delta tables"),
    ("Copy activity", "Yes, pipeline copy", "Scheduled or triggered", "Light", "Controlled batch loads, many connectors"),
]

TOOLS = [
    ("Pipeline copy activity", "Data engineer", "No or low code", "Low", "Ingest and orchestrate batch copies"),
    ("Dataflow Gen2", "Analyst, citizen developer", "Power Query, low code", "Low to high", "Visual wrangling, 300+ transforms"),
    ("Spark notebook", "Data engineer, data scientist", "Code", "Low to high", "Large scale transforms, ML, Delta tuning"),
    ("T-SQL", "SQL developer", "Code", "Medium", "Set based transforms in Warehouse: COPY INTO, CTAS"),
    ("KQL", "Data engineer, analyst", "Code", "Medium", "Real time and time series queries in Eventhouse"),
    ("Eventstream", "Data engineer", "No or low code", "Low", "Streaming ingestion and routing"),
]

SCENARIOS = [
    dict(id=1, text="Analysts need the warehouse sales tables in a lakehouse for Spark, with no copy and always current data.",
         answer="Shortcut", why="Internal OneLake shortcut: zero copy, reads the live target."),
    dict(id=2, text="An operational Azure SQL Database must appear in OneLake as Delta tables, kept current continuously, with no pipeline to maintain.",
         answer="Mirroring", why="Mirroring continuously replicates the database into OneLake Delta tables."),
    dict(id=3, text="Nightly files from a partner SFTP server must be loaded into bronze with retries and a dependency on a lookup.",
         answer="Copy activity", why="Pipeline copy activity with control flow, scheduling and retries."),
    dict(id=4, text="Billions of clickstream events per day need time series queries within seconds.",
         answer="Eventhouse", why="Eventhouse and KQL are built for high volume streaming and time series data."),
    dict(id=5, text="A .NET ordering app needs high concurrency OLTP with enforced foreign keys.",
         answer="SQL database", why="SQL database in Fabric is the OLTP store and is mirrored to OneLake automatically."),
    dict(id=6, text="A SQL team builds a star schema with stored procedures and multi-table transactions.",
         answer="Warehouse", why="Warehouse supports full T-SQL DML, stored procedures and multi-table transactions."),
    dict(id=7, text="A business analyst with Power Query skills cleans low to medium volumes of data in a visual editor.",
         answer="Dataflow Gen2", why="Dataflow Gen2 is the low code Power Query tool for wrangling."),
    dict(id=8, text="Complex Python transformations and Delta optimization over terabytes of semi-structured data.",
         answer="Spark notebook", why="Spark notebooks handle large scale code-first transforms and Delta tuning."),
]


def table(headers, rows):
    widths = [max(len(str(h)), *(len(str(r[i])) for r in rows)) for i, h in enumerate(headers)]
    line = "  ".join(str(h).ljust(widths[i]) for i, h in enumerate(headers))
    print("  " + line)
    print("  " + "  ".join("-" * w for w in widths))
    for r in rows:
        print("  " + "  ".join(str(v).ljust(widths[i]) for i, v in enumerate(r)))


def stores():
    print("=== DATA STORES: choose an appropriate data store ===")
    table(["Store", "Best for", "Write engine", "Transactions", "Languages", "OneLake by default"], STORES)
    print("  Rule of thumb: Spark and files -> Lakehouse; T-SQL writes and star schema -> Warehouse;")
    print("  streaming and telemetry -> Eventhouse; operational OLTP -> SQL database in Fabric.")


def movement():
    print("=== DATA MOVEMENT: shortcut vs mirroring vs copy ===")
    table(["Method", "Data copied?", "Freshness", "Transform", "Best when"], MOVEMENT)


def tools():
    print("=== TOOLS: ingestion and transformation ===")
    table(["Tool", "Primary persona", "Code", "Transform complexity", "Best for"], TOOLS)


def sprawl():
    print("=== COPY SPRAWL vs ZERO COPY SHORTCUTS (Northwind Trail Outfitters) ===")
    teams = ["Finance", "Marketing", "Store Ops", "Data Science", "Partner Reporting"]
    source_gb = 120
    print(f"  Source table set in wh_northwind_analytics: {source_gb} GB, refreshed every hour.")
    print("  Before: every team keeps its own nightly export.")
    rows = []
    for i, t in enumerate(teams):
        age = [14, 9, 26, 3, 31][i]
        rows.append((t, "nightly export copy", f"{source_gb} GB", f"up to {age} h stale"))
    table(["Team", "Access method", "Extra storage", "Freshness"], rows)
    copies = len(teams)
    print(f"  Copies: {copies}. Extra storage: {copies * source_gb} GB. Oldest copy: 31 h stale.")
    print("  After: every team reads an internal OneLake shortcut to the same warehouse tables.")
    rows = [(t, "OneLake shortcut", "0 GB", "live source") for t in teams]
    table(["Team", "Access method", "Extra storage", "Freshness"], rows)
    print(f"  Copies: 0. Extra storage: 0 GB. One version of the truth, read in place.")


def exam():
    print("=== DP-700 EXAM SCENARIOS ===")
    score = 0
    for s in SCENARIOS:
        print(f"  [{s['id']}] {s['text']}")
        print(f"      Answer: {s['answer']}. {s['why']}")
        score += 1
    print(f"  Scenarios answered: {score} of {len(SCENARIOS)}")
    return score


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    actions = {"stores": stores, "movement": movement, "tools": tools, "sprawl": sprawl, "exam": exam}
    if cmd == "all":
        for fn in actions.values():
            fn()
            print()
        return 0
    if cmd in actions:
        actions[cmd]()
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
