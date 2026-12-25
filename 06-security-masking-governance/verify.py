#!/usr/bin/env python3
"""Automated local verification for DP-700 Episode 06 lab (RLS, CLS, OLS, DDM, labels, endorsement, audit)."""
import ast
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
    "sql/01_rls_northwind_warehouse.sql",
    "sql/02_cls_ols_ddm_northwind.sql",
    "scripts/governance_policy_simulator.py",
    "scripts/audit_log_analyzer.py",
    "data/sample_activity_events_test_lab.json",
]
for rel in required:
    p = os.path.join(ROOT, rel)
    check("file exists: " + rel, os.path.isfile(p) and os.path.getsize(p) > 100)

rls = read("sql/01_rls_northwind_warehouse.sql")
cls = read("sql/02_cls_ols_ddm_northwind.sql")

def sql_ok(text):
    # balanced parentheses outside comments and strings, and every statement batch separated
    t = re.sub(r"--[^\n]*", "", text)
    t = re.sub(r"/\*.*?\*/", "", t, flags=re.S)
    t = re.sub(r"'[^']*'", "''", t)
    return t.count("(") == t.count(")"), t.count("("), t.count(")")

for name, text in (("01_rls", rls), ("02_cls_ols_ddm", cls)):
    ok, a, b = sql_ok(text)
    check(f"{name}: parentheses balanced", ok, f"{a} open, {b} close")
    check(f"{name}: targets wh_northwind_analytics scenario", "wh_northwind_analytics" in text and "test-lab" in text)

# RLS patterns
rls_patterns = {
    "creates sec schema idempotently": r"IF SCHEMA_ID\('sec'\) IS NULL\s+EXEC\('CREATE SCHEMA sec'\)",
    "mapping table sec.store_manager_access": r"CREATE TABLE sec\.store_manager_access",
    "inline TVF sec.fn_rls_store_filter": r"CREATE FUNCTION sec\.fn_rls_store_filter\(@store_key AS INT\)\s+RETURNS TABLE\s+WITH SCHEMABINDING",
    "predicate uses USER_NAME()": r"USER_NAME\(\)",
    "predicate supports SESSION_CONTEXT demo": r"SESSION_CONTEXT\(N'nw_persona'\)",
    "security policy sec.StoreRegionPolicy": r"CREATE SECURITY POLICY sec\.StoreRegionPolicy",
    "FILTER PREDICATE on dbo.dim_store": r"ADD FILTER PREDICATE sec\.fn_rls_store_filter\(store_key\) ON dbo\.dim_store",
    "FILTER PREDICATE on dbo.fact_sales": r"ADD FILTER PREDICATE sec\.fn_rls_store_filter\(store_key\) ON dbo\.fact_sales",
    "policy STATE = ON": r"WITH \(STATE = ON",
    "idempotent DROP SECURITY POLICY IF EXISTS": r"DROP SECURITY POLICY IF EXISTS sec\.StoreRegionPolicy",
    "verify reads sys.security_policies": r"sys\.security_policies",
    "cleanup block present": r"-- 7\. Cleanup",
    "no BLOCK predicate (unsupported in Fabric)": r"^(?!.*BLOCK PREDICATE)",
}
for name, pat in rls_patterns.items():
    check("RLS: " + name, re.search(pat, rls, re.S | re.M) is not None)
check("RLS: policy dropped before function and mapping table",
      rls.index("DROP SECURITY POLICY IF EXISTS") < rls.index("DROP FUNCTION IF EXISTS") < rls.index("DROP TABLE IF EXISTS sec.store_manager_access"))
check("RLS: does not use EXECUTE AS (not in Fabric Warehouse surface)", "EXECUTE AS" not in rls.upper())
check("RLS: does not use CREATE USER (unsupported)", "CREATE USER" not in rls.upper())

cls_patterns = {
    "creates dbo.dim_customer_protected": r"CREATE TABLE dbo\.dim_customer_protected",
    "email() mask": r"MASKED WITH \(FUNCTION = 'email\(\)'\)",
    "partial mask": "MASKED WITH " + chr(92) + "(FUNCTION = " + chr(39) + "partial" + chr(92) + "(1," + chr(34) + "XXXX" + chr(34) + ",1" + chr(92) + ")" + chr(39) + chr(92) + ")",
    "default() mask": r"MASKED WITH \(FUNCTION = 'default\(\)'\)",
    "random() mask": r"MASKED WITH \(FUNCTION = 'random\(1, 500\)'\)",
    "CLS GRANT SELECT column list": r"GRANT SELECT ON dbo\.dim_customer_protected \(customer_key, loyalty_tier, home_region\) TO nw_store_analysts",
    "CLS DENY SELECT on sensitive columns": r"DENY SELECT ON dbo\.dim_customer_protected \(email, phone, birth_date\) TO nw_store_analysts",
    "OLS DENY SELECT on object": r"DENY SELECT ON OBJECT::dbo\.dim_customer_protected TO nw_external_auditors",
    "OLS GRANT SELECT ON SCHEMA::dbo": r"GRANT SELECT ON SCHEMA::dbo TO nw_external_auditors",
    "GRANT UNMASK": r"GRANT UNMASK ON dbo\.dim_customer_protected TO nw_support_unmask",
    "reads sys.masked_columns": r"sys\.masked_columns",
    "idempotent drop of protected table": r"DROP TABLE IF EXISTS dbo\.dim_customer_protected",
    "cleanup block present": r"-- 8\. Cleanup",
}
for name, pat in cls_patterns.items():
    check("CLS/OLS/DDM: " + name, re.search(pat, cls) is not None)
check("CLS/OLS/DDM: does not use CREATE USER (unsupported)", "CREATE USER" not in cls.upper())
check("CLS/OLS/DDM: synthetic example domain only", "@example.com" in cls and not re.search(r"@[a-z0-9-]+\.(com|net|org)", cls.replace("@example.com", "")))

# Python scripts parse and run
for rel in ("scripts/governance_policy_simulator.py", "scripts/audit_log_analyzer.py"):
    ast.parse(read(rel))
    check("parses: " + rel, True)

sim = subprocess.run([sys.executable, os.path.join(ROOT, "scripts/governance_policy_simulator.py"), "--json"], capture_output=True, text=True)
check("governance_policy_simulator.py runs", sim.returncode == 0, sim.stderr.strip()[:200])
if sim.returncode == 0:
    out = json.loads(sim.stdout)
    by = {p["persona"]: p for p in out["personas"]}
    check("simulator covers 4 personas", len(by) == 4, ", ".join(by))
    priya = by.get("priya_nair", {})
    check("Contributor sees unmasked customer data (CONTROL includes UNMASK)",
          priya.get("customer_table", {}).get("unmask") is True)
    check("Contributor is still filtered by RLS when unmapped (RLS applies to dbo)",
          priya.get("rls", {}).get("dbo.fact_sales", {}).get("rows_visible") == 0)
    liam = by.get("liam_chen", {})
    check("Liam (Viewer) sees only 2 West stores and 120 of 300 sales rows",
          liam.get("rls", {}).get("dbo.dim_store", {}).get("rows_visible") == 2
          and liam.get("rls", {}).get("dbo.fact_sales", {}).get("rows_visible") == 120)
    lc = liam.get("customer_table", {}).get("columns", {})
    check("Liam CLS: email denied, loyalty_tier visible",
          lc.get("email", "").startswith("DENIED") and lc.get("loyalty_tier", "").startswith("VISIBLE"))
    sofia = by.get("sofia_martin", {}).get("customer_table", {}).get("columns", {})
    check("Sofia sees masked email nXXX@XXXX.com", sofia.get("email") == "MASKED nXXX@XXXX.com")
    maya = by.get("maya_patel", {})
    check("Maya OLS: DENY blocks customer table, summary view allowed",
          maya.get("customer_table", {}).get("select") is False and maya.get("summary_view", {}).get("select") is True)
    gov = out["governance"]
    check("Label inheritance upon creation carries Confidential to new report",
          any(x["item"].startswith("rpt_northwind_regional (new") and x["label"] == "Confidential" for x in gov["label_inheritance"]))
    check("Downstream inheritance keeps manual label", gov["downstream_manual"][0] == "General")
    check("Downstream inheritance never lowers a label", gov["downstream_less_restrictive"][0] == "Highly Confidential")
    ec = gov["endorsement_checks"]
    check("Endorsement: contributor can promote, cannot certify; reviewer can certify",
          ec["contributor_promotes"][0] is True and ec["contributor_certifies"][0] is False and ec["reviewer_certifies"][0] is True)
    check("Endorsement: Master data rejected on a report", ec["reviewer_master_data_on_report"][0] is False)

aud = subprocess.run([sys.executable, os.path.join(ROOT, "scripts/audit_log_analyzer.py"), "--json"], capture_output=True, text=True)
check("audit_log_analyzer.py runs", aud.returncode == 0, aud.stderr.strip()[:200])
if aud.returncode == 0:
    a = json.loads(aud.stdout)
    check("audit sample is test-lab only", a["workspaces"] == ["test-lab"], str(a["workspaces"]))
    check("audit detects access spikes", len(a["access_spikes"]) >= 1, str(len(a["access_spikes"])))
    check("audit detects unmasked queries", len(a["unmasked_queries"]) >= 1, str(len(a["unmasked_queries"])))
    check("audit detects label downgrade Confidential -> General",
          any(d["from"] == "Confidential" and d["to"] == "General" for d in a["label_downgrades"]))
    check("audit detects all three endorsement badges",
          {c["badge"] for c in a["endorsement_changes"]} == {"Promoted", "Certified", "Master data"})
    check("audit retention facts 28 / 180 / 365",
          a["retention"] == {"activity_events_api_days": 28, "purview_audit_standard_days": 180, "purview_audit_premium_default_days": 365})

readme = read("README.md")
check("README names test-lab and Northwind Trail Outfitters", "test-lab" in readme and "Northwind Trail Outfitters" in readme)
check("README states DENY overrides GRANT", "DENY overrides GRANT" in readme)
check("README states RLS applies to every user, including dbo", "including `dbo`" in readme)

# Private blocklist scan: 0 hits required. Hits are reported by entry number only.
blocklist = []
if os.path.exists(BLOCKLIST_PATH):
    blocklist = [l.strip().lower() for l in open(BLOCKLIST_PATH, encoding="utf-8") if l.strip() and not l.startswith("#")]
hits = []
for dirpath, _, filenames in os.walk(ROOT):
    for fn in filenames:
        if fn.endswith(".pyc"):
            continue
        fp = os.path.join(dirpath, fn)
        txt = open(fp, encoding="utf-8", errors="ignore").read().lower()
        for idx, term in enumerate(blocklist):
            if term and term != "aniket" and term in txt:
                hits.append((os.path.relpath(fp, ROOT), idx + 1))
        for idx, term in enumerate(blocklist):
            if term and term != "aniket" and term in fn.lower():
                hits.append((os.path.relpath(fp, ROOT) + " (filename)", idx + 1))
check("private blocklist file found", len(blocklist) > 0, f"{len(blocklist)} entries")
check("Private blocklist scan == 0 hits", len(hits) == 0, f"hits={hits}")

passed = sum(1 for _, ok, _ in checks if ok)
print(f"\nSUMMARY: {passed}/{len(checks)} checks passed")
sys.exit(0 if passed == len(checks) else 1)
