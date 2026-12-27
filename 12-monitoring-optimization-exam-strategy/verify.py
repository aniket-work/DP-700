#!/usr/bin/env python3
"""Automated local verification for DP-700 Episode 12 lab (Monitoring, Optimization and Exam Strategy)."""
import ast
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
    "sql/01_warehouse_query_insights_and_dmvs.sql",
    "notebooks/12_spark_delta_optimization_and_diagnostics.py",
    "kql/01_eventhouse_monitoring_and_tuning.kql",
    "exam_prep/DP700_Complete_Cheat_Sheet.md",
    "scripts/monitoring_walkthrough.py",
]
for rel in required:
    p = os.path.join(ROOT, rel)
    check("file exists: " + rel, os.path.isfile(p) and os.path.getsize(p) > 100)

readme = read("README.md")
for term in ("Monitoring hub", "Query Insights", "sys.dm_exec_requests", "KILL", "OPTIMIZE", "V-Order", "Z-Order",
             "VACUUM", "168", "liquid clustering", "broadcast", "wh_northwind_analytics", "lh_northwind_bronze",
             "eh_northwind_telemetry", "test-lab", "October 19, 2026", "ConcurrentAppendException"):
    check("README mentions " + term, term in readme)

sql = read("sql/01_warehouse_query_insights_and_dmvs.sql")
for term in ("queryinsights.exec_requests_history", "queryinsights.long_running_queries",
             "queryinsights.frequently_run_queries", "queryinsights.exec_sessions_history",
             "sys.dm_exec_sessions", "sys.dm_exec_requests", "KILL", "wh_northwind_analytics", "sys.stats"):
    check("SQL uses " + term, term in sql)
check("SQL does not execute KILL", not re.search(r"(?m)^\s*KILL\b", sql))
sql_code = "\n".join(l for l in sql.splitlines() if not l.strip().startswith("--"))
check("SQL avoids RLS protected tables", not re.search(r"dbo\.dim_store\b", sql_code) and "dbo.fact_sales" not in sql_code)
check("SQL uses fact_store_sales columns", "sales_amount" in sql and "store_id" in sql)

nb = read("notebooks/12_spark_delta_optimization_and_diagnostics.py")
try:
    ast.parse(nb)
    ok = True
except SyntaxError as e:
    ok = False
check("notebook parses as Python", ok)
for term in ("DESCRIBE DETAIL", "DESCRIBE HISTORY", "OPTIMIZE ep12_orders_small_files", "VORDER", "ZORDER BY",
             "CLUSTER BY", "VACUUM", "DRY RUN", "168 HOURS", "broadcast(", "explain(", "spark.sql.adaptive.enabled",
             "spark.native.enabled", "bronze_orders", "bronze_stores", "lh_northwind_bronze"):
    check("notebook uses " + term, term in nb)
check("notebook writes only ep12 tables", all(t.startswith("ep12_") for t in re.findall(r"saveAsTable\(\"([^\"]+)\"\)", nb))
    and "DROP TABLE IF EXISTS bronze" not in nb)
check("notebook VACUUM is dry run only", all("DRY RUN" in line for line in nb.splitlines() if "VACUUM" in line and "spark.sql" in line))

kq = read("kql/01_eventhouse_monitoring_and_tuning.kql")
for term in (".show queries", ".show running queries", ".show ingestion failures", ".show table TelemetryRaw details",
             "policy retention", "policy caching", " has ", " contains ", "EventTime between", "TelemetryByStoreMinute",
             "eh_northwind_telemetry"):
    check("KQL uses " + term.strip(), term in kq)
check("KQL time window uses the lab date", "2026-12-25 09:00:00" in kq)

cs = read("exam_prep/DP700_Complete_Cheat_Sheet.md")
check("cheat sheet has 10 practice questions", cs.count("### Question ") == 10, str(cs.count("### Question ")))
check("cheat sheet has 10 answers", cs.count("**Answer:") == 10, str(cs.count("**Answer:")))
for term in ("40 to 60", "100 minutes", "700", "30 to 35%", "Microsoft Learn", "interactive delay", "Background rejection",
             "decision tree", "broadcast"):
    check("cheat sheet mentions " + term, term in cs)

sp = read("scripts/monitoring_walkthrough.py")
try:
    ast.parse(sp)
    ok = True
except SyntaxError:
    ok = False
check("walkthrough parses as Python", ok)
proc = subprocess.run([sys.executable, os.path.join(ROOT, "scripts/monitoring_walkthrough.py"), "all"], capture_output=True, text=True)
out = proc.stdout
check("walkthrough exits 0", proc.returncode == 0, proc.stderr[-200:])
for label in ("MONITORING HUB", "SPARK UI", "QUERY INSIGHTS", "EVENTHOUSE DIAGNOSTICS", "DELTA MAINTENANCE", "THROTTLING STAGES", "SUMMARY:"):
    check("walkthrough prints " + label, label in out)

guid = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
all_text = ""
for rel in required:
    all_text += read(rel)
check("no GUIDs in lab files", not guid.search(all_text))
check("no connection strings", "Endpoint=sb://" not in all_text and "SharedAccessKey" not in all_text)

block = []
if os.path.isfile(BLOCKLIST_PATH):
    block = [ln.strip() for ln in open(BLOCKLIST_PATH, encoding="utf-8") if ln.strip()]
check("private block list loaded", len(block) > 0)
hits = 0
low = all_text.lower()
for b in block:
    if b.lower() in low:
        hits += 1
check("0 private blocklist hits in lab files", hits == 0, f"{hits} hits")

failed = [c for c in checks if not c[1]]
print(f"SUMMARY: {len(checks) - len(failed)}/{len(checks)} checks passed")
sys.exit(1 if failed else 0)
