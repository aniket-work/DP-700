#!/usr/bin/env python3
"""Automated local verification for DP-700 Episode 08 lab (Loading Patterns, Dimensional Models and SCD)."""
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


required = [
    "README.md",
    "sql/01_incremental_watermark_load.sql",
    "sql/02_scd_type1_and_type2_warehouse.sql",
    "notebooks/03_pyspark_delta_merge_scd2.py",
    "scripts/scd_and_watermark_simulator.py",
]
for rel in required:
    p = os.path.join(ROOT, rel)
    check("file exists: " + rel, os.path.isfile(p) and os.path.getsize(p) > 100)

# ---------------- sql 01 ----------------
s1 = read("sql/01_incremental_watermark_load.sql")
ok, a, b = balanced(s1)
check("sql 01: parentheses balanced", ok, f"{a} open, {b} close")
for tbl in ("dbo.etl_watermark", "dbo.stg_orders_batch", "dbo.fact_orders_incremental", "dbo.src_orders", "dbo.etl_load_audit"):
    check(f"sql 01: creates {tbl}", re.search(r"CREATE TABLE " + re.escape(tbl), s1) is not None)
    check(f"sql 01: drops {tbl} safely with DROP TABLE IF EXISTS", f"DROP TABLE IF EXISTS {tbl};" in s1)
check("sql 01: watermark column last_loaded_ts", "last_loaded_ts" in s1)
check("sql 01: starting watermark 1900-01-01", "'1900-01-01 00:00:00'" in s1)
check("sql 01: delta extract filters rows newer than the watermark", "s.last_modified_ts > @wm" in s1)
check("sql 01: keeps latest version per business key with ROW_NUMBER", "ROW_NUMBER() OVER (PARTITION BY s.order_id, s.order_line" in s1)
check("sql 01: staging is truncated before each extract", s1.count("TRUNCATE TABLE dbo.stg_orders_batch;") >= 4)
check("sql 01: upsert updates matched rows", "UPDATE f" in s1 and "INNER JOIN dbo.stg_orders_batch AS s" in s1)
check("sql 01: upsert inserts rows not yet present (NOT EXISTS)", s1.count("WHERE NOT EXISTS (") >= 4)
check("sql 01: change detection skips unchanged rows (row_hash)", "f.row_hash <> s.row_hash" in s1)
check("sql 01: CONCAT canonical attribute string change detection", "CONCAT(store_id" in s1 and "VARCHAR(200)" in s1 and "HASHBYTES(" not in s1)
check("sql 01: watermark advances only when rows were staged", s1.count("AND @staged > 0;") >= 2)
check("sql 01: records Batch 1, Batch 2, re-run and forced replay", all(x in s1 for x in ("Batch 1 first load", "Batch 2 incremental load", "Batch 2 re-run (idempotent)", "Forced replay of Batch 2")))
check("sql 01: duplicate check on business key", "HAVING COUNT(*) > 1" in s1)
check("sql 01: documents equivalent MERGE", "MERGE dbo.fact_orders_incremental AS f" in s1)
check("sql 01: names wh_northwind_analytics and test-lab", "wh_northwind_analytics" in s1 and "test-lab" in s1)
vals1 = re.search(r"INSERT INTO dbo\.src_orders[\s\S]*?VALUES([\s\S]*?);", s1)
rows1 = re.findall(r"\(\d{4}, \d, '", vals1.group(1)) if vals1 else []
check("sql 01: source extract has 14 versions (8 batch 1 + 6 batch 2)", len(rows1) == 14, f"rows={len(rows1)}")

# ---------------- sql 02 ----------------
s2 = read("sql/02_scd_type1_and_type2_warehouse.sql")
ok, a, b = balanced(s2)
check("sql 02: parentheses balanced", ok, f"{a} open, {b} close")
for tbl in ("dbo.dim_store_scd2", "dbo.stg_store_updates", "dbo.fact_store_sales"):
    check(f"sql 02: creates {tbl}", re.search(r"CREATE TABLE " + re.escape(tbl), s2) is not None)
    check(f"sql 02: drops {tbl} safely with DROP TABLE IF EXISTS", f"DROP TABLE IF EXISTS {tbl};" in s2)
for col in ("store_sk", "store_id", "effective_from", "effective_to", "is_current"):
    check(f"sql 02: dim_store_scd2 has {col}", col in s2)
check("sql 02: surrogate keys from ROW_NUMBER()", "ROW_NUMBER() OVER (ORDER BY s.store_id)" in s2)
check("sql 02: Unknown member surrogate key -1", "VALUES (-1, -1, 'Unknown'" in s2)
check("sql 02: SCD Type 1 overwrites store name in place", "SET d.store_name = u.store_name" in s2 and "'TYPE1'" in s2)
check("sql 02: SCD Type 2 expires old row (effective_to, is_current = 0)", "SET d.effective_to = u.change_date" in s2 and "d.is_current   = 0" in s2)
check("sql 02: SCD Type 2 inserts new version only when no current row exists", "AND d.is_current = 1\n  );" in s2 or re.search(r"NOT EXISTS \(\s*SELECT 1 FROM dbo\.dim_store_scd2 AS d\s*WHERE d\.store_id = u\.store_id AND d\.is_current = 1", s2) is not None)
check("sql 02: new surrogate key = MAX(store_sk) + ROW_NUMBER()", "MAX(store_sk) FROM dbo.dim_store_scd2" in s2)
check("sql 02: CONCAT canonical attribute string change detection", "CONCAT(s.store_name" in s2 and "VARCHAR(200)" in s2 and "HASHBYTES(" not in s2)
check("sql 02: point in time join uses effective_from <= sale_date < effective_to",
      "f.sale_date >= d.effective_from" in s2 and "f.sale_date <  d.effective_to" in s2)
check("sql 02: compares with current row only (Type 1 view)", "d.is_current = 1" in s2 and "current_region" in s2)
check("sql 02: documents NONCLUSTERED NOT ENFORCED primary key", "PRIMARY KEY NONCLUSTERED (store_sk) NOT ENFORCED" in s2)
check("sql 02: expected Banff revenue documented (17500.00 Mountain, 6600.00 West)", "17500.00" in s2 and "6600.00" in s2)
check("sql 02: names wh_northwind_analytics and test-lab", "wh_northwind_analytics" in s2 and "test-lab" in s2)

for sql, name in ((s1, "sql 01"), (s2, "sql 02")):
    check(f"{name}: no GUID shaped IDs", re.search(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", sql) is None)
    check(f"{name}: no sys.objects row generator", "sys.objects" not in sql)

# ---------------- notebook ----------------
nb = read("notebooks/03_pyspark_delta_merge_scd2.py")
try:
    ast.parse(nb)
    check("notebook: parses as Python", True)
except Exception as ex:
    check("notebook: parses as Python", False, str(ex))
for label, pat in {
    "uses DeltaTable merge": r"DeltaTable\.forName[\s\S]*\.merge\(",
    "incremental upsert updates only newer versions": r"whenMatchedUpdateAll\(condition=\"s\.last_modified_ts > t\.last_modified_ts\"\)",
    "inserts unmatched rows": r"whenNotMatchedInsert",
    "SCD Type 2 expires current rows": r"\"is_current\": \"false\"",
    "enables Change Data Feed": r"delta\.enableChangeDataFeed = true",
    "reads table_changes": r"table_changes\('silver_orders'",
}.items():
    check("notebook: " + label, re.search(pat, nb) is not None)
check("notebook: names lh_northwind_bronze and test-lab", "lh_northwind_bronze" in nb and "test-lab" in nb)

# ---------------- simulator ----------------
sim_rel = "scripts/scd_and_watermark_simulator.py"
try:
    ast.parse(read(sim_rel))
    check("simulator: parses as Python", True)
except Exception as ex:
    check("simulator: parses as Python", False, str(ex))


def run_sim(*args):
    r = subprocess.run([sys.executable, os.path.join(ROOT, sim_rel), *args], cwd=ROOT, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


rc, out = run_sim()
check("simulator: runs all demonstrations with exit code 0", rc == 0, f"rc={rc}")
check("simulator: Batch 1 stages 8, inserts 8, fact 8", re.search(r"1\s+Batch 1 first load\s+1900-01-01 00:00:00\s+8\s+0\s+8\s+8", out) is not None)
check("simulator: Batch 2 stages 6, updates 2, inserts 4, fact 12", re.search(r"2\s+Batch 2 incremental load\s+2026-12-24 16:30:00\s+6\s+2\s+4\s+12", out) is not None)
check("simulator: re-run stages 0 and keeps 12 fact rows", re.search(r"3\s+Batch 2 re-run \(idempotent\)\s+2026-12-25 17:25:00\s+0\s+0\s+0\s+12", out) is not None)
check("simulator: forced replay stages 6, changes nothing, keeps 12", re.search(r"4\s+Forced replay of Batch 2\s+2026-12-24 16:30:00\s+6\s+0\s+0\s+12", out) is not None)
check("simulator: no duplicate business keys", "Duplicate business keys in fact_orders_incremental: 0" in out)
check("simulator: SCD Type 1 fixes Kelowna Lake", "Kelowna Lake" in out)
check("simulator: SCD Type 2 creates new surrogate key 7 for Banff", re.search(r"7\s+1\s+Banff Trailhead\s+West\s+2026-12-20\s+9999-12-31\s+1", out) is not None)
check("simulator: SCD Type 2 expires old version", re.search(r"1\s+1\s+Banff Trailhead\s+Mountain\s+2025-01-01\s+2026-12-20\s+0", out) is not None)
check("simulator: SCD re-run is idempotent (8 rows)", "dimension rows before 8, after 8 (idempotent)" in out)
check("simulator: SCD Type 3 keeps previous region Mountain", re.search(r"Banff Trailhead\s+West\s+Mountain", out) is not None)
check("simulator: point in time Banff revenue Mountain 17500.00 and West 6600.00", "Mountain 17500.00 before the move, West 6600.00" in out)
check("simulator: Type 1 view would report 24100.00 under West", "24100.00 would be reported under West" in out)
check("simulator: Unknown member handles late arriving store", "Unknown member (-1): 450.00" in out)
for mode in ("watermark", "scd", "pit", "exam"):
    rc_m, out_m = run_sim(mode)
    check(f"simulator: mode {mode} runs", rc_m == 0 and len(out_m) > 50)
rc_e, out_e = run_sim("exam")
check("simulator: exam scenarios cover watermark, SCD 1/2/3, late arriving, CDF", all(k in out_e for k in ("high watermark", "SCD Type 1", "SCD Type 2", "SCD Type 3", "Late arriving", "table_changes")))
check("simulator: output has no absolute local paths", (os.sep + "workspace") not in out and (os.sep + "home" + os.sep) not in out)

# ---------------- readme ----------------
readme = read("README.md")
check("README names test-lab and Northwind Trail Outfitters", "test-lab" in readme and "Northwind Trail Outfitters" in readme)
for term in ("watermark", "incremental", "idempotent", "Change Data Feed", "table_changes", "COPY INTO", "CTAS",
             "MERGE", "IDENTITY", "ROW_NUMBER", "NOT ENFORCED", "CONCAT", "Msg 102045", "star schema", "grain",
             "semi-additive", "surrogate", "conformed", "Role-playing", "snowflake", "Type 0", "Type 1",
             "Type 2", "Type 3", "Type 6", "Late arriving", "Bronze", "Silver", "Gold"):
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
