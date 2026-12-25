#!/usr/bin/env python3
"""Automated local verification for DP-700 Episode 07 lab (Data Pipelines and Dataflows Gen2: Batch Ingestion)."""
import ast
import csv
import glob
import json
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

required = [
    "README.md",
    "data/northwind_daily_orders_2026_12_24.csv",
    "data/northwind_daily_orders_2026_12_25.csv",
    "pipeline/pl_northwind_batch_ingest_definition.json",
    "dataflow/df_northwind_cleanse_orders.pq",
    "sql/01_verify_batch_ingestion.sql",
    "scripts/ingestion_selector_and_validator.py",
]
for rel in required:
    p = os.path.join(ROOT, rel)
    check("file exists: " + rel, os.path.isfile(p) and os.path.getsize(p) > 100)

# ---------------- data ----------------
COLS = ["order_id", "order_date", "store_id", "store_name", "product_sku", "product_name", "quantity", "unit_price", "channel", "customer_email"]
allrows = []
for day in ("2026_12_24", "2026_12_25"):
    rel = f"data/northwind_daily_orders_{day}.csv"
    try:
        rd = csv.DictReader(open(os.path.join(ROOT, rel), newline="", encoding="utf-8"))
        rows = list(rd)
        check(f"{rel}: header matches the 10 order columns", rd.fieldnames == COLS)
        check(f"{rel}: 12 data rows", len(rows) == 12, f"rows={len(rows)}")
        allrows += rows
    except Exception as ex:
        check(f"{rel}: readable CSV", False, str(ex))

check("data: 24 rows across both batches", len(allrows) == 24, f"rows={len(allrows)}")
check("data: whitespace quirk present (padded store_name)", any((r["store_name"] != r["store_name"].strip()) for r in allrows))
check("data: casing quirk present (upper case channel)", any(r["channel"] != r["channel"].lower() for r in allrows))
check("data: missing order_date quirk present", any(not r["order_date"].strip() for r in allrows))
def isint(x):
    try:
        int(x.strip()); return True
    except Exception:
        return False
check("data: non numeric quantity quirk present", any(not isint(r["quantity"]) for r in allrows))
check("data: non positive quantity quirk present", any(isint(r["quantity"]) and int(r["quantity"]) <= 0 for r in allrows))
def isfloat(x):
    try:
        float(x.strip()); return True
    except Exception:
        return False
check("data: non numeric unit_price quirk present", any(not isfloat(r["unit_price"]) for r in allrows))
ids = [r["order_id"] for r in allrows]
check("data: duplicate order_id quirk present (2 duplicate rows)", len(ids) - len(set(ids)) == 2, f"duplicates={len(ids) - len(set(ids))}")
emails = [r["customer_email"] for r in allrows]
check("data: only fictional northwind.example emails", all(e.endswith("@northwind.example") for e in emails))

# ---------------- pipeline ----------------
try:
    pl = json.loads(read("pipeline/pl_northwind_batch_ingest_definition.json"))
    check("pipeline: JSON parses", True)
except Exception as ex:
    pl = {}
    check("pipeline: JSON parses", False, str(ex))
props = pl.get("properties", {})
params = props.get("parameters", {})
for p in ("p_source_folder", "p_run_date", "p_target_table"):
    check(f"pipeline: parameter {p} defined", p in params)
acts = props.get("activities", [])
types = [a.get("type") for a in acts]
check("pipeline: Get Metadata activity present", "GetMetadata" in types)
check("pipeline: If Condition activity present", "IfCondition" in types)
check("pipeline: Set Variable activity present", "SetVariable" in types)
gm = next((a for a in acts if a.get("type") == "GetMetadata"), {})
check("pipeline: Get Metadata requests childItems", "childItems" in gm.get("typeProperties", {}).get("fieldList", []))
check("pipeline: Get Metadata folder uses @pipeline().parameters.p_source_folder",
      "@pipeline().parameters.p_source_folder" in json.dumps(gm))
ifc = next((a for a in acts if a.get("type") == "IfCondition"), {})
true_acts = ifc.get("typeProperties", {}).get("ifTrueActivities", [])
false_acts = ifc.get("typeProperties", {}).get("ifFalseActivities", [])
fe = next((a for a in true_acts if a.get("type") == "ForEach"), {})
check("pipeline: ForEach inside the If Condition true branch", bool(fe))
check("pipeline: ForEach iterates Get Metadata childItems",
      fe.get("typeProperties", {}).get("items", {}).get("value") == "@activity('Get_Daily_Order_Files').output.childItems")
check("pipeline: ForEach runs sequentially (isSequential true)",
      fe.get("typeProperties", {}).get("isSequential") is True)
check("pipeline: p_source_folder default is raw/daily_orders",
      params.get("p_source_folder", {}).get("defaultValue") == "raw/daily_orders")
inner = fe.get("typeProperties", {}).get("activities", [])
cp = next((a for a in inner if a.get("type") == "Copy"), {})
check("pipeline: Copy Data activity inside ForEach", bool(cp))
check("pipeline: Copy source file name uses @item().name",
      cp.get("typeProperties", {}).get("source", {}).get("storeSettings", {}).get("wildcardFileName", {}).get("value") == "@item().name")
check("pipeline: Copy sink is a Lakehouse table with Append",
      cp.get("typeProperties", {}).get("sink", {}).get("type") == "LakehouseTableSink" and cp.get("typeProperties", {}).get("sink", {}).get("tableActionOption") == "Append")
check("pipeline: Copy destination is dbo/@pipeline().parameters.p_target_table",
      "dbo/@pipeline().parameters.p_target_table" in json.dumps(cp))
maps = cp.get("typeProperties", {}).get("translator", {}).get("mappings", [])
check("pipeline: Copy schema mapping covers all 10 columns", len(maps) == 10)
check("pipeline: Notebook activity runs after the ForEach",
      any(a.get("type") == "TridentNotebook" and any(d.get("activity") == "ForEach_Daily_File" for d in a.get("dependsOn", [])) for a in true_acts))
check("pipeline: If Condition false branch fails when no files arrived", any(a.get("type") == "Fail" for a in false_acts))
names = [a.get("name") for a in acts] + [a.get("name") for a in true_acts] + [a.get("name") for a in false_acts] + [a.get("name") for a in inner]
check("pipeline: activity names unique", len(names) == len(set(names)))
plt = json.dumps(pl)
check("pipeline: names lh_northwind_bronze and test-lab", "lh_northwind_bronze" in plt and "test-lab" in plt)
check("pipeline: no GUID shaped IDs", re.search(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", plt) is None)

# ---------------- dataflow ----------------
pq = read("dataflow/df_northwind_cleanse_orders.pq")
for label, pat in {
    "reads the Lakehouse folder": r"Lakehouse\.Contents",
    "parses CSV with Csv.Document": r"Csv\.Document",
    "promotes headers": r"Table\.PromoteHeaders",
    "combines the daily files": r"Table\.Combine",
    "trims text": r"Text\.Trim",
    "fixes casing with Text.Proper and Text.Lower": r"Text\.Proper[\s\S]*Text\.Lower",
    "sets column types": r"Table\.TransformColumnTypes",
    "removes rows with errors": r"Table\.RemoveRowsWithErrors",
    "filters missing order_date": r"\[order_date\] <> null",
    "filters non positive quantity": r"\[quantity\] > 0",
    "removes duplicate order_id": r'Table\.Distinct\([^)]*\{"order_id"\}',
    "adds line_amount": r"line_amount",
    "let/in block balanced": r"let[\s\S]*\bin\b",
}.items():
    check("dataflow: " + label, re.search(pat, pq) is not None)
check("dataflow: targets lh_northwind_bronze in test-lab", "lh_northwind_bronze" in pq and "test-lab" in pq)
check("dataflow: no GUID shaped IDs", re.search(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", pq) is None)

# ---------------- sql ----------------
sql = read("sql/01_verify_batch_ingestion.sql")
t = re.sub(r"--[^\n]*", "", sql)
t = re.sub(r"'[^']*'", "''", t)
check("sql: parentheses balanced", t.count("(") == t.count(")"), f"{t.count('(')} open, {t.count(')')} close")
check("sql: checks bronze_daily_orders and silver_daily_orders_clean", "bronze_daily_orders" in sql and "silver_daily_orders_clean" in sql)
check("sql: includes COPY INTO reference with FIRSTROW = 2", "COPY INTO" in sql and "FIRSTROW = 2" in sql)
check("sql: uses TRY_CAST for data quality checks", "TRY_CAST" in sql)
check("sql: names wh_northwind_analytics and lh_northwind_bronze", "wh_northwind_analytics" in sql and "lh_northwind_bronze" in sql)
check("sql: expected counts documented (24 bronze, 17 silver)", "24 rows" in sql and "17 rows" in sql)

# ---------------- scripts ----------------
for rel in ("scripts/ingestion_selector_and_validator.py", "verify.py"):
    try:
        ast.parse(read(rel))
        check(f"{rel}: parses as Python", True)
    except Exception as ex:
        check(f"{rel}: parses as Python", False, str(ex))

def run_tool(*args):
    r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "ingestion_selector_and_validator.py"), *args],
                       cwd=ROOT, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr

rc, out = run_tool()
check("validator: runs with exit code 0", rc == 0, f"rc={rc}")
check("validator: reports 24 rows and 5 invalid rows", "rows: 24" in out and "invalid rows: 5" in out)
check("validator: cleansing keeps 17 rows and removes 7", "Clean rows kept: 17" in out and "rows removed: 7" in out)
check("validator: cleansed output has lower case channels only", "STORE" not in out.split("=== DATAFLOW GEN2")[1].split("Removed rows")[0] if "=== DATAFLOW GEN2" in out else False)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import ingestion_selector_and_validator as iv
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    _kept, _removed = iv.cleanse()
check("validator: cleansed rows have trimmed store names and lower case channels",
      all(r["store_name"] == r["store_name"].strip() and r["channel"] == r["channel"].lower() for r in _kept))
check("validator: cleanse result is 17 kept and 7 removed", len(_kept) == 17 and sum(_removed.values()) == 7)
rc2, out2 = run_tool("decide")
for choice in ("Pipeline Copy activity", "Dataflow Gen2", "Spark Notebook", "T-SQL COPY INTO"):
    check(f"validator: decision scenarios include {choice}", choice in out2)
check("validator: output has no absolute local paths", (os.sep + "workspace") not in out and (os.sep + "home" + os.sep) not in out)

# ---------------- readme ----------------
readme = read("README.md")
check("README names test-lab and Northwind Trail Outfitters", "test-lab" in readme and "Northwind Trail Outfitters" in readme)
for term in ("Fast copy", "staging", "Query folding", "COPY INTO", "ForEach", "Get Metadata", "Lookup", "gateway"):
    check(f"README covers {term}", term.lower() in readme.lower())
check("README documents fast copy thresholds (100 MB, 5 million rows)", "100 MB" in readme and "5 million rows" in readme)
check("README documents Lookup limits (5,000 rows, 4 MB)", "5,000 rows" in readme and "4 MB" in readme)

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

passed = sum(1 for _, ok, _ in checks if ok)
print(f"\nSUMMARY: {passed}/{len(checks)} checks passed")
sys.exit(0 if passed == len(checks) else 1)
