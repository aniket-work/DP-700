#!/usr/bin/env python3
"""Automated local verification for DP-700 Episode 10 lab (Orchestration)."""
import ast
import json
import os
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
    "notebooks/10_child_stage_orders.py",
    "notebooks/10_child_validate_gold.py",
    "notebooks/10_orchestrate_dag_runmultiple.py",
    "pipelines/pl_northwind_orchestrate_medallion.json",
    "airflow/dag_northwind_medallion_daily.py",
    "scripts/orchestration_simulator.py",
]
for rel in required:
    p = os.path.join(ROOT, rel)
    check("file exists: " + rel, os.path.isfile(p) and os.path.getsize(p) > 100)

readme = read("README.md")
for term in (
    "dependency condition",
    "5,000",
    "4 MB",
    "runMultiple",
    "Apache Airflow",
    "Fail",
    "p_simulate_failure",
    "DeltaProtocolConcurrentModification",
    "notebookutils",
    "test-lab",
):
    check("README mentions " + term, term in readme)

stage = read("notebooks/10_child_stage_orders.py")
gold = read("notebooks/10_child_validate_gold.py")
master = read("notebooks/10_orchestrate_dag_runmultiple.py")

for name, src in (
    ("stage", stage),
    ("gold", gold),
    ("master", master),
):
    try:
        ast.parse(src)
        ok = True
    except SyntaxError as ex:
        ok = False
        print(ex)
    check(name + " notebook parses as Python", ok)
    check(name + " notebook has a PARAMETERS CELL", "PARAMETERS CELL" in src)
    check(name + " notebook exits with notebookutils.notebook.exit", "notebookutils.notebook.exit" in src)
    check(name + " notebook does not use legacy mssparkutils calls", "mssparkutils.notebook" not in src)

check("stage notebook returns JSON metrics", "json.dumps(metrics)" in stage and "rows_staged" in stage)
check("stage notebook accepts simulate_failure", "simulate_failure" in stage)
check("gold notebook reads stage_result", "stage_result" in gold)
check("gold notebook returns JSON metrics", "json.dumps(metrics)" in gold and "expected_rows" in gold)
check("master calls runMultiple", "notebookutils.notebook.runMultiple" in master)
check("master DAG has dependencies", '"dependencies": ["Stage_Orders"]' in master)
check("master DAG sets concurrency", '"concurrency": 2' in master)
check("master DAG passes args", '"args"' in master)
check("master DAG displays graph", "displayDAGViaGraphviz" in master)
check("master reads exit values", "exitVal" in master)
check("master writes audit table", "dbo.ep10_orchestration_audit" in master)
check("master names lh_northwind_bronze", "lh_northwind_bronze" in master)
check("exit is not inside try in stage", "try:" not in stage.split("notebookutils.notebook.exit")[0][-80:])

pipe = json.loads(read("pipelines/pl_northwind_orchestrate_medallion.json"))
check("pipeline name", pipe.get("name") == "pl_northwind_orchestrate_medallion")
params = pipe["properties"]["parameters"]
for p in ("p_run_date", "p_env", "p_simulate_failure"):
    check("pipeline parameter " + p, p in params)
acts = pipe["properties"]["activities"]
names = [a["name"] for a in acts]
check("pipeline starts with Set_Run_Label", "Set_Run_Label" in names)
check("pipeline has If_Simulate_Failure", "If_Simulate_Failure" in names)
iff = next(a for a in acts if a["name"] == "If_Simulate_Failure")
true_acts = iff["typeProperties"]["ifTrueActivities"]
false_acts = iff["typeProperties"]["ifFalseActivities"]
true_names = [a["name"] for a in true_acts]
false_names = [a["name"] for a in false_acts]
check("true branch has Fail activity", any(a["type"] == "Fail" for a in true_acts), ",".join(true_names))
check("true branch sets a variable", any(a["type"] == "SetVariable" for a in true_acts))
check("false branch has Script activity", any(a["type"] == "Script" for a in false_acts))
check("false branch has Notebook activity", any(a["type"] == "TridentNotebook" for a in false_acts))
check("false branch has Succeeded dependency", any(
    any("Succeeded" in d.get("dependencyConditions", []) for d in a.get("dependsOn", []))
    for a in false_acts
))
check("false branch has Failed dependency", any(
    any("Failed" in d.get("dependencyConditions", []) for d in a.get("dependsOn", []))
    for a in false_acts
))
check("false branch Fail follows notebook failure", "Fail_After_Notebook_Failure" in false_names)
blob = json.dumps(pipe)
for expr in ("@pipeline().parameters.p_run_date", "@concat(", "utcNow()", "p_simulate_failure"):
    check("pipeline expression " + expr, expr in blob)
check("pipeline has no real GUID", not __import__("re").search(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", blob))

air = read("airflow/dag_northwind_medallion_daily.py")
try:
    ast.parse(air)
    air_ok = True
except SyntaxError:
    air_ok = False
check("airflow DAG parses as Python", air_ok)
check("airflow DAG id", "dag_northwind_medallion_daily" in air)
check("airflow retries", "retries" in air)
check("airflow task dependencies", "start >> stage >> validate >> audit >> finish" in air)
check("airflow schedule", "schedule=" in air)

sim = read("scripts/orchestration_simulator.py")
try:
    ast.parse(sim)
    sim_ok = True
except SyntaxError:
    sim_ok = False
check("simulator parses as Python", sim_ok)

proc = subprocess.run([sys.executable, os.path.join(ROOT, "scripts/orchestration_simulator.py"), "all"], capture_output=True, text=True)
out = proc.stdout
check("simulator exits 0", proc.returncode == 0, proc.stderr[-200:])
check("simulator prints truth table", "DEPENDENCY CONDITION TRUTH TABLE" in out)
check("simulator prints false green trap", "Succeeded TRAP" in out)
check("simulator prints DAG order", "Stage_Orders" in out and "Validate_Gold" in out)
check("simulator prints Lookup limits", "5,000" in out and "4 MB" in out)
check("simulator prints Delta concurrency lesson", "DeltaProtocolConcurrentModification" in out)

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
