#!/usr/bin/env python3
"""Automated local verification for DP-700 Episode 09 lab (OneLake Shortcuts, Mirroring and Choosing Data Stores and Tools)."""
import ast
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))


def _find_blocklist():
    # Works both in the repository and when the lab folder is copied elsewhere for a terminal demo.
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


def balanced(sql):
    t = re.sub(r"/\*[\s\S]*?\*/", "", sql)
    t = re.sub(r"--[^\n]*", "", t)
    t = re.sub(r"'[^']*'", "''", t)
    return t.count("(") == t.count(")"), t.count("("), t.count(")")
import json

required = [
    "README.md",
    "sql/01_shortcut_source_baseline.sql",
    "sql/02_query_shortcuts_gold_hub.sql",
    "sql/03_shortcut_delete_source_check.sql",
    "notebooks/04_pyspark_query_shortcuts.py",
    "scripts/open_mirroring_landing_zone_demo.py",
    "scripts/store_and_tool_decision_simulator.py",
]
for rel in required:
    p = os.path.join(ROOT, rel)
    check("file exists: " + rel, os.path.isfile(p) and os.path.getsize(p) > 100)

# ---------------- sql ----------------
s1 = read("sql/01_shortcut_source_baseline.sql")
s2 = read("sql/02_query_shortcuts_gold_hub.sql")
s3 = read("sql/03_shortcut_delete_source_check.sql")
for name, s in (("sql 01", s1), ("sql 02", s2), ("sql 03", s3)):
    ok, a, b = balanced(s)
    check(f"{name}: parentheses balanced", ok, f"{a} open, {b} close")
    check(f"{name}: names test-lab", "test-lab" in s)
    check(f"{name}: no HASHBYTES (rejected by Fabric Warehouse in Episode 08)", "HASHBYTES" not in s.upper())
for t in ("dbo.dim_store", "dbo.fact_sales"):
    check(f"sql 01: baselines {t}", t in s1)
check("sql 01: creates disposable probe table safely", "DROP TABLE IF EXISTS dbo.ep09_shortcut_probe;" in s1 and "CREATE TABLE dbo.ep09_shortcut_probe" in s1)
check("sql 01: inserts 3 probe rows", s1.count("'probe row kept after shortcut delete'") == 3)
check("sql 01: sales by store join", "INNER JOIN dbo.dim_store AS s" in s1)
for t in ("bronze_stores", "wh_dim_store", "wh_fact_sales", "wh_shortcut_probe"):
    check(f"sql 02: queries shortcut {t}", re.search(r"FROM " + t + r"\b", s2) is not None)
check("sql 02: lists tables from INFORMATION_SCHEMA.TABLES", "INFORMATION_SCHEMA.TABLES" in s2)
check("sql 02: joins two warehouse shortcuts", "FROM wh_fact_sales AS f" in s2 and "INNER JOIN wh_dim_store AS s" in s2)
check("sql 02: read-only (no INSERT, UPDATE, DELETE, MERGE, DROP)", not re.search(r"^\s*(INSERT|UPDATE|DELETE|MERGE|DROP|CREATE)\b", re.sub(r"--[^\n]*", "", s2), re.M | re.I))
check("sql 02: names lh_northwind_gold_hub", "lh_northwind_gold_hub" in s2)
check("sql 03: checks probe table after shortcut delete", "dbo.ep09_shortcut_probe" in s3 and "after shortcut delete" in s3)
check("sql 03: documents pointer-only delete rule", "deletes only the shortcut object" in s3)
check("sql 03: clean-up is optional and commented", "-- DROP TABLE IF EXISTS dbo.ep09_shortcut_probe;" in s3)

# ---------------- notebook ----------------
nb = read("notebooks/04_pyspark_query_shortcuts.py")
try:
    ast.parse(nb)
    check("notebook: parses as Python", True)
except SyntaxError as ex:
    check("notebook: parses as Python", False, str(ex))
check("notebook: reads shortcut by relative Delta path", 'spark.read.format("delta").load("Tables/wh_dim_store")' in nb)
check("notebook: reads shortcuts as tables", "spark.table(name)" in nb)
check("notebook: attached to lh_northwind_gold_hub", "lh_northwind_gold_hub" in nb)

# ---------------- scripts run ----------------
def run_script(rel, *args):
    r = subprocess.run([sys.executable, os.path.join(ROOT, rel), *args], cwd=ROOT, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr

rc, out = run_script("scripts/open_mirroring_landing_zone_demo.py")
check("mirroring demo: runs", rc == 0, f"exit {rc}")
check("mirroring demo: sample landing zone passes contract", "[PASS] landing zone contract satisfied" in out)
check("mirroring demo: initial load inserts 4", "(initial load): 4 inserted" in out)
check("mirroring demo: file 2 inserts 1 and updates 1", "1 inserted, 1 updated, 0 deleted" in out)
check("mirroring demo: file 3 inserts 1, updates 1, deletes 1", "1 inserted, 1 updated, 1 deleted" in out)
check("mirroring demo: final mirrored table has 5 rows", out.count("mirrored Delta table rows: 5") >= 2)
check("mirroring demo: order 5003 cancelled", re.search(r"5003\s+3\s+1\s+219\.00\s+Cancelled", out) is not None)
check("mirroring demo: order 5002 deleted", re.search(r"^\s+5002\s", out, re.M) is None)
check("mirroring demo: 4 of 4 broken examples caught", "Broken examples caught: 4 of 4" in out)
for v in ("__rowMarker__ must be the final column", "file name must be 20 digits", "need keyColumns", "unsupported __rowMarker__ values"):
    check(f"mirroring demo: catches '{v}'", v in out)

lz = os.path.join(ROOT, "open_mirroring_sample", "Files", "LandingZone")
td = os.path.join(lz, "dbo.online_orders")
check("landing zone: table folder dbo.online_orders exists", os.path.isdir(td))
if os.path.isdir(td):
    meta = json.load(open(os.path.join(td, "_metadata.json"), encoding="utf-8"))
    check("landing zone: _metadata.json keyColumns = [order_id]", meta.get("keyColumns") == ["order_id"])
    files = sorted(f for f in os.listdir(td) if f[:1].isdigit())
    check("landing zone: 3 numbered data files", len(files) == 3, str(files))
    check("landing zone: 20-digit continuous file names", all(re.fullmatch(r"\d{20}\.(parquet|csv)", f) for f in files) and [int(f[:20]) for f in files] == [1, 2, 3])
    check("landing zone: _partnerEvents.json at landing zone level", os.path.isfile(os.path.join(lz, "_partnerEvents.json")))

rc, out = run_script("scripts/store_and_tool_decision_simulator.py")
check("decision simulator: runs", rc == 0, f"exit {rc}")
for sec in ("DATA STORES", "DATA MOVEMENT", "TOOLS", "COPY SPRAWL", "EXAM SCENARIOS"):
    check(f"decision simulator: section {sec}", sec in out)
check("decision simulator: sprawl shows 600 GB extra storage", "Extra storage: 600 GB" in out)
check("decision simulator: shortcuts remove copies", "Copies: 0. Extra storage: 0 GB" in out)
check("decision simulator: 8 of 8 scenarios answered", "Scenarios answered: 8 of 8" in out)
for store in ("Lakehouse", "Warehouse", "Eventhouse", "SQL database"):
    check(f"decision simulator: store {store}", store in out)

# ---------------- README ----------------
readme = read("README.md")
for term in ("OneLake shortcut", "lh_northwind_gold_hub", "wh_northwind_analytics", "lh_northwind_bronze", "test-lab",
             "Mirroring", "Open Mirroring", "__rowMarker__", "keyColumns", "1 to 28 days", "1 GB", "passthrough", "delegated",
             "Lakehouse", "Warehouse", "Eventhouse", "SQL database in Fabric", "Dataflow Gen2", "Spark notebook", "COPY INTO",
             "Eventstream", "read-only", "September 5, 2025", "symbolic links", "Tables", "Files"):
    check(f"README covers {term}", term.lower() in readme.lower())

# ---------------- privacy ----------------
blocklist = []
if os.path.exists(BLOCKLIST_PATH):
    blocklist = [l.strip().lower() for l in open(BLOCKLIST_PATH, encoding="utf-8") if l.strip() and not l.startswith("#")]
hits = []
abspath = []
for dirpath, dirnames, filenames in os.walk(ROOT):
    dirnames[:] = [d for d in dirnames if d != "__pycache__"]
    for fn in filenames:
        if fn.endswith(".pyc"):
            continue
        fp = os.path.join(dirpath, fn)
        txt = open(fp, encoding="utf-8", errors="ignore").read().lower()
        for idx, term in enumerate(blocklist):
            if term and term != "aniket" and (term in txt or term in fn.lower()):
                hits.append((os.path.relpath(fp, ROOT), idx + 1))
        if re.search(os.sep + "workspace" + os.sep + "|" + os.sep + "home" + os.sep + "box|" + os.sep + "Users" + os.sep, txt):
            abspath.append(os.path.relpath(fp, ROOT))
check("private blocklist file found", len(blocklist) > 0, f"{len(blocklist)} entries")
check("Private blocklist scan == 0 hits", len(hits) == 0, f"hits={hits}")
check("no absolute local paths in lab files", len(abspath) == 0, f"files={abspath}")

passed = sum(1 for _, ok_, _ in checks if ok_)
print(f"\nSUMMARY: {passed}/{len(checks)} checks passed")
sys.exit(0 if passed == len(checks) else 1)
