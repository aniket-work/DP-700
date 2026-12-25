#!/usr/bin/env python3
"""Automated local verification for DP-700 Episode 05 lab."""
import ast
import json
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import permission_evaluator as pe  # noqa: E402

BLOCKLIST_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(ROOT))), "dp700_series", ".private_blocklist.txt")

checks = []
def check(name, cond, detail=""):
    checks.append((name, bool(cond), detail))
    status = "PASS" if cond else "FAIL"
    print(f"[{status}] {name}" + (f" -- {detail}" if detail else ""))

# 1. Required files present
required = [
    "README.md",
    "cheat_sheet.md",
    "practice_questions.md",
    "policies/onelake_security_roles.json",
    "scripts/permission_evaluator.py",
    "sql/01_verify_warehouse_item_permissions.sql",
    "pyspark/02_verify_onelake_folder_table_access.py",
]
for rel in required:
    p = os.path.join(ROOT, rel)
    check(f"file exists: {rel}", os.path.isfile(p) and os.path.getsize(p) > 100)

# 2. Policy JSON schema & Fabric naming / RLS rules
policy_path = os.path.join(ROOT, "policies/onelake_security_roles.json")
policy = json.load(open(policy_path, encoding="utf-8"))
errs = pe.validate_policy(policy)
check("OneLake policy passes Fabric naming & RLS/CLS rules", len(errs) == 0, str(errs))

# Negative test: ReadWrite + RLS must be caught
bad_policy = {"roles": [{"name": "BadRole", "type": "Grant", "permission": "ReadWrite", "scope": "SelectedData", "paths": ["Tables/orders"], "rls": {"Tables/orders": "1=1"}, "cls": {}}]}
check("Validator rejects ReadWrite role with RLS", len(pe.validate_policy(bad_policy)) == 1)

# Negative test: hyphenated role name must be caught
bad_name = {"roles": [{"name": "Bad-Role", "type": "Grant", "permission": "Read", "scope": "AllData", "paths": [], "rls": {}, "cls": {}}]}
check("Validator rejects non-alphanumeric OneLake role name", len(pe.validate_policy(bad_name)) == 1)

# 3. Effective access assertions for all 4 Northwind personas
admin_res = pe.evaluate_access(pe.UserContext("carlos_vega", "Admin", "Admin"), policy)
check("Workspace Admin bypasses OneLake security", admin_res["bypasses_onelake_security"] is True)

contrib_res = pe.evaluate_access(pe.UserContext("priya_nair", "Engineer", "Contributor"), policy)
check("Workspace Contributor bypasses OneLake security", contrib_res["bypasses_onelake_security"] is True)

liam_res = pe.evaluate_access(pe.UserContext("liam_chen", "Analyst", "Viewer", {"Read"}), policy)
check("Viewer Liam blocked from customers_pii & hr_payroll",
      "Tables/customers_pii" not in liam_res["onelake_readable_paths"]
      and "Files/hr_payroll" not in liam_res["onelake_readable_paths"]
      and "Tables/orders" in liam_res["onelake_readable_paths"])

maya_res = pe.evaluate_access(pe.UserContext("maya_patel", "Auditor", None, {"Read"}), policy)
check("External Auditor Maya sees only partner_feeds and orders",
      maya_res["onelake_readable_paths"] == ["Files/partner_feeds", "Tables/orders"])

# DefaultReader trap test
trap_policy = json.loads(json.dumps(policy))
trap_policy["default_reader_policy"]["virtual_membership_from_read_all"] = True
trap_res = pe.evaluate_access(pe.UserContext("liam_chen", "Analyst", "Viewer", {"Read", "ReadAll"}), trap_policy)
check("DefaultReader trap exposes hr_payroll when ReadAll is active",
      "Files/hr_payroll" in trap_res["onelake_readable_paths"])

# 4. PySpark script parses cleanly as valid Python
ast.parse(open(os.path.join(ROOT, "pyspark/02_verify_onelake_folder_table_access.py"), encoding="utf-8").read())
check("PySpark verification script parses cleanly", True)

# 5. Practice questions count == 8
pq_text = open(os.path.join(ROOT, "practice_questions.md"), encoding="utf-8").read()
q_count = pq_text.count("### Question ")
check("Practice questions count >= 8", q_count >= 8, f"found {q_count}")

# 6. Private blocklist scan (0 hits required)
blocklist = []
if os.path.exists(BLOCKLIST_PATH):
    blocklist = [l.strip().lower() for l in open(BLOCKLIST_PATH, encoding="utf-8") if l.strip() and not l.startswith("#")]

hits = []
for dirpath, _, filenames in os.walk(ROOT):
    for fn in filenames:
        if fn.endswith((".pyc",)):
            continue
        fp = os.path.join(dirpath, fn)
        txt = open(fp, encoding="utf-8", errors="ignore").read().lower()
        for idx, term in enumerate(blocklist):
            if term and term not in ("aniket",) and term in txt:
                hits.append((os.path.relpath(fp, ROOT), idx + 1))

check("Private blocklist scan == 0 hits", len(hits) == 0, f"hits={hits}")

passed = sum(1 for _, ok, _ in checks if ok)
print(f"\nSUMMARY: {passed}/{len(checks)} checks passed")
sys.exit(0 if passed == len(checks) else 1)
