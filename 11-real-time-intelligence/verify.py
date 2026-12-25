#!/usr/bin/env python3
"""Automated local verification for DP-700 Episode 11 lab (Real-Time Intelligence)."""
import ast
import csv
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))


def _find_blocklist():
    cands = [os.environ.get("DP700_BLOCKLIST", "")]
    d = ROOT
    for _ in range(6):
        d = os.path.dirname(d)
        cands.append(os.path.join(d, "dp700_series", ".private_blocklist.txt"))
        cands.append(os.path.join(d, ".private_blocklist.txt"))
    cands.append(os.path.join(os.sep, "workspace", "dp700_series", ".private_blocklist.txt"))
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return cands[-1]


BLOCKLIST_PATH = _find_blocklist()
checks = []


def check(name, cond, detail=""):
    checks.append((name, bool(cond), detail))
    print(("[PASS] " if cond else "[FAIL] ") + name + ((" -- " + detail) if detail else ""))


def read(rel):
    return open(os.path.join(ROOT, rel), encoding="utf-8").read()


required = [
    "README.md",
    "kql/01_schema_and_ingest.kql",
    "kql/02_update_policy_and_mv.kql",
    "kql/03_kql_analytics_and_windowing.kql",
    "spark/04_spark_structured_streaming_reference.py",
    "scripts/generate_telemetry.py",
    "scripts/streaming_simulator.py",
    "data/northwind_telemetry.csv",
    "data/northwind_telemetry.jsonl",
    "practice-questions.md",
]
for rel in required:
    p = os.path.join(ROOT, rel)
    check("file exists: " + rel, os.path.isfile(p) and os.path.getsize(p) > 100)

readme = read("README.md")
for term in ("Eventstream", "Eventhouse", "eh_northwind_telemetry", "es_northwind_orders_stream", "update policy",
             "materialized view", "Tumbling", "Hopping", "Sliding", "Session", "Snapshot", "streaming ingestion",
             "OneLake availability", "Query acceleration", "Structured Streaming", "test-lab", "October 19, 2026"):
    check("README mentions " + term, term in readme)

rows = list(csv.DictReader(open(os.path.join(ROOT, "data/northwind_telemetry.csv"), encoding="utf-8")))
check("telemetry has 860 rows", len(rows) == 860, str(len(rows)))
check("telemetry has three sources", {r["SourceSystem"] for r in rows} == {"pos", "trail_sensor", "web"})
check("telemetry payload is valid JSON", all(isinstance(json.loads(r["Payload"]), dict) for r in rows))
jl = [json.loads(l) for l in open(os.path.join(ROOT, "data/northwind_telemetry.jsonl"), encoding="utf-8") if l.strip()]
check("jsonl matches csv row count", len(jl) == len(rows))

s1 = read("kql/01_schema_and_ingest.kql")
check("01 creates TelemetryRaw", ".create table TelemetryRaw" in s1)
check("01 uses inline ingestion", ".ingest inline into table TelemetryRaw" in s1)
inline = s1.split(".ingest inline into table TelemetryRaw", 1)[1].split("\n", 1)[1]
inline_rows = []
for l in inline.split("\n"):
    if l.startswith("2026-"):
        inline_rows.append(l)
    elif inline_rows:
        break
check("01 inline rows equal data rows", len(inline_rows) == len(rows), str(len(inline_rows)))
check("01 inline data follows the command directly", inline.split("\n")[0].startswith("2026-"))
check("01 sets retention policy with alter-merge", ".alter-merge table TelemetryRaw policy retention softdelete = 30d" in s1)
check("01 sets caching policy", "policy caching hot = 7d" in s1)
check("01 shows batching policy", "ingestionbatching" in s1)
check("01 mentions streaming ingestion policy", "streamingingestion" in s1)

s2 = read("kql/02_update_policy_and_mv.kql")
check("02 creates TelemetryCurated", ".create table TelemetryCurated" in s2)
check("02 defines CurateTelemetry function", "CurateTelemetry()" in s2)
check("02 alters update policy with alter-merge", ".alter-merge table TelemetryCurated policy update" in s2)
check("02 update policy names source TelemetryRaw", '"Source": "TelemetryRaw"' in s2)
check("02 backfills existing rows", ".set-or-append TelemetryCurated" in s2)
check("02 creates materialized view", ".create materialized-view TelemetryByStoreMinute" in s2)
check("02 arg_max materialized view", "arg_max(EventTime, TemperatureC" in s2)

s3 = read("kql/03_kql_analytics_and_windowing.kql")
for op in ("where", "project", "extend", "summarize", "bin(", "arg_max(", "dcount(", "percentile(", "top ", "sort by",
           "join kind=inner", "join kind=leftouter", "union", "parse_json(", "mv-expand", "render", "make-series",
           "series_decompose_anomalies", "row_window_session"):
    check("03 uses " + op.strip(), op in s3)

sp = read("spark/04_spark_structured_streaming_reference.py")
try:
    ast.parse(sp)
    sp_ok = True
except SyntaxError:
    sp_ok = False
check("spark reference parses as Python", sp_ok)
for term in ("readStream", "checkpointLocation", "withWatermark", "window(", "foreachBatch", "availableNow=True", "delta", "awaitTermination"):
    check("spark reference uses " + term, term in sp)
check("spark reference has no credentials", not re.search(r"(password|secret|token)\s*=", sp, re.I))

for rel in ("scripts/generate_telemetry.py", "scripts/streaming_simulator.py"):
    try:
        ast.parse(read(rel))
        ok = True
    except SyntaxError:
        ok = False
    check(rel + " parses as Python", ok)

proc = subprocess.run([sys.executable, os.path.join(ROOT, "scripts/streaming_simulator.py"), "all"], capture_output=True, text=True)
out = proc.stdout
check("simulator exits 0", proc.returncode == 0, proc.stderr[-200:])
for label in ("Tumbling", "Hopping", "Sliding", "Session", "Snapshot", "Update policy", "Materialized view",
              "streaming ingestion", "ANOMALY DETECTION", "SPARK STRUCTURED STREAMING VS EVENTSTREAM"):
    check("simulator prints " + label, label in out)
check("simulator finds S02 burst anomalies", re.search(r"S02: anomalies [1-9]", out) is not None)
check("simulator finds T-SUMMIT sensor anomalies", re.search(r"T-SUMMIT: temperature anomalies [1-9]", out) is not None)
check("simulator tumbling counts each POS event once", "events counted 379 of 379" in out)

s3b = read("kql/03_kql_analytics_and_windowing.kql")
check("03 session window groups by SessionKey", "extend SessionKey = row_window_session" in s3b and "by DeviceId, SessionKey" in s3b)
check("03 leftouter join repeats let Stores", s3b.count("let Stores = datatable") == 2, str(s3b.count("let Stores = datatable")))
check("02 notes materialized view backfill behavior", "backfill=true" in read("kql/02_update_policy_and_mv.kql"))

pq = read("practice-questions.md")
check("practice questions include 5 answers", pq.count("**Answer:") == 5, str(pq.count("**Answer:")))

# No GUIDs or connection strings in lab files.
guid = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
all_text = ""
for rel in required:
    all_text += read(rel)
check("no GUIDs in lab files", not guid.search(all_text))
check("no connection strings", "Endpoint=sb://" not in all_text and "SharedAccessKey" not in all_text)

# Private block list scan. Do not print the matched private term.
block = []
if os.path.isfile(BLOCKLIST_PATH):
    block = [ln.strip() for ln in open(BLOCKLIST_PATH, encoding="utf-8") if ln.strip()]
check("blocklist file found", bool(block), "entries " + str(len(block)))

hits = 0
scanned = 0
for dirpath, dirnames, filenames in os.walk(ROOT):
    dirnames[:] = [d for d in dirnames if d != "__pycache__"]
    for fn in filenames:
        if fn.endswith((".png", ".jpg", ".mp4", ".pyc")):
            continue
        path = os.path.join(dirpath, fn)
        try:
            text = open(path, encoding="utf-8").read().lower()
        except UnicodeDecodeError:
            continue
        scanned += 1
        for b in block:
            if b.lower() in text:
                hits += 1
check("private blocklist hits are 0", hits == 0, f"hits {hits}, files scanned {scanned}")

failed = [c for c in checks if not c[1]]
print(f"SUMMARY: {len(checks) - len(failed)}/{len(checks)} checks passed, blocklist hits {hits}")
sys.exit(1 if failed else 0)
