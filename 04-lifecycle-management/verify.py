#!/usr/bin/env python3
"""Validate the Episode 04 files: warehouse scripts, SQL database project, Git structure sample,
documentation, and that no private identifier from the private block list appears anywhere
in the repository.

Usage: python verify.py
The private block list lives outside the repository. Its location is taken from the
DP700_BLOCKLIST environment variable, or from the default location beside the series folder.
If no block list is found, the privacy scan falls back to generic patterns (email addresses
and subscription style GUIDs).
"""
import json, os, re, sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
results = []

def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))

def read(rel):
    p = os.path.join(HERE, rel)
    return open(p, encoding="utf-8").read() if os.path.exists(p) else ""

# ---------------------------------------------------------------- warehouse scripts
for fn in ["warehouse/01_create_northwind_warehouse.sql", "warehouse/02_verify_warehouse_objects.sql"]:
    check(f"{fn} exists", os.path.exists(os.path.join(HERE, fn)))
w1 = read("warehouse/01_create_northwind_warehouse.sql")
for needle in ["CREATE TABLE dbo.dim_store", "CREATE TABLE dbo.dim_product", "CREATE TABLE dbo.fact_sales",
               "CREATE PROCEDURE dbo.usp_load_dim_store", "CREATE VIEW dbo.vw_regional_kpi", "DROP TABLE IF EXISTS"]:
    check(f"warehouse create script contains {needle}", needle in w1)
w2 = read("warehouse/02_verify_warehouse_objects.sql")
for needle in ["INFORMATION_SCHEMA.TABLES", "INFORMATION_SCHEMA.ROUTINES", "dbo.vw_regional_kpi", "EXEC dbo.usp_load_dim_store"]:
    check(f"warehouse verify script contains {needle}", needle in w2)

# ---------------------------------------------------------------- SQL database project
proj = read("sql_project/NorthwindAnalytics.sqlproj")
try:
    root = ET.fromstring(proj)
    check("sqlproj is well formed XML", True)
    sdk = [e for e in root.iter("Sdk")]
    check("sqlproj uses Microsoft.Build.Sql SDK", any(e.get("Name") == "Microsoft.Build.Sql" for e in sdk))
    check("sqlproj targets Fabric Data Warehouse", "SqlDwUnifiedDatabaseSchemaProvider" in proj)
    check("sqlproj references Microsoft.SqlServer.Dacpacs.FabricDw", "Microsoft.SqlServer.Dacpacs.FabricDw" in proj)
    pre = [e.get("Include") for e in root.iter("PreDeploy")]
    post = [e.get("Include") for e in root.iter("PostDeploy")]
    check("sqlproj has PreDeploy script", pre == ["Scripts\\PreDeployment.sql"], str(pre))
    check("sqlproj has PostDeploy script", post == ["Scripts\\PostDeployment.sql"], str(post))
except Exception as ex:
    check("sqlproj is well formed XML", False, str(ex)[:120])
for fn, needle in [
    ("sql_project/dbo/Tables/dim_store.sql", "CREATE TABLE [dbo].[dim_store]"),
    ("sql_project/dbo/Tables/dim_product.sql", "CREATE TABLE [dbo].[dim_product]"),
    ("sql_project/dbo/Tables/fact_sales.sql", "CREATE TABLE [dbo].[fact_sales]"),
    ("sql_project/dbo/Views/vw_regional_kpi.sql", "CREATE VIEW [dbo].[vw_regional_kpi]"),
    ("sql_project/dbo/StoredProcedures/usp_upsert_dim_store.sql", "CREATE PROCEDURE [dbo].[usp_upsert_dim_store]"),
    ("sql_project/Scripts/PreDeployment.sql", "deployment_log"),
    ("sql_project/Scripts/PostDeployment.sql", "NOT EXISTS"),
]:
    txt = read(fn)
    check(f"{fn} exists and defines its object", needle in txt)
view = read("sql_project/dbo/Views/vw_regional_kpi.sql")
check("project view is version 2 (units_sold, avg_basket)", "units_sold" in view and "avg_basket" in view)

# ---------------------------------------------------------------- git structure
G = "git_structure/"
for fn in [G + "NorthwindSales.Notebook/.platform", G + "NorthwindSales.Notebook/definition/notebook-content.py",
           G + "pl_northwind_daily.DataPipeline/.platform", G + "pl_northwind_daily.DataPipeline/pipeline-content.json",
           G + "legacy_v1_example/item.metadata.json", G + "legacy_v1_example/item.config.json",
           G + "parameter.yml", G + "deploy.py"]:
    check(f"{fn} exists", os.path.exists(os.path.join(HERE, fn)))
for fn, typ in [(G + "NorthwindSales.Notebook/.platform", "Notebook"), (G + "pl_northwind_daily.DataPipeline/.platform", "DataPipeline")]:
    try:
        p = json.loads(read(fn))
        check(f"{fn} is version 2 with type {typ}", p["config"]["version"] == "2.0" and p["metadata"]["type"] == typ and "logicalId" in p["config"])
    except Exception as ex:
        check(f"{fn} parses", False, str(ex)[:120])
try:
    json.loads(read(G + "pl_northwind_daily.DataPipeline/pipeline-content.json"))
    check("pipeline-content.json parses", True)
except Exception as ex:
    check("pipeline-content.json parses", False, str(ex)[:120])
check("notebook definition is a Fabric notebook source", "# Fabric notebook source" in read(G + "NorthwindSales.Notebook/definition/notebook-content.py"))
try:
    import yaml
    prm = yaml.safe_load(read(G + "parameter.yml"))
    check("parameter.yml parses", True)
    fr = prm.get("find_replace", [])
    check("parameter.yml has find_replace rules for DEV, TEST, PROD",
          len(fr) >= 2 and all({"DEV", "TEST", "PROD"} <= set(r["replace_value"]) for r in fr))
    kv = prm.get("key_value_replace", [])
    check("parameter.yml has key_value_replace rules", len(kv) >= 2)
except ImportError:
    txt = read(G + "parameter.yml")
    check("parameter.yml has find_replace and key_value_replace", "find_replace:" in txt and "key_value_replace:" in txt)
except Exception as ex:
    check("parameter.yml parses", False, str(ex)[:120])
try:
    import ast
    ast.parse(read(G + "deploy.py"))
    check("deploy.py parses as Python", "FabricWorkspace" in read(G + "deploy.py"))
except SyntaxError as ex:
    check("deploy.py parses as Python", False, str(ex))

# ---------------------------------------------------------------- docs
for fn in ["README.md", "cheat_sheet.md", "practice_questions.md"]:
    check(f"{fn} exists", os.path.exists(os.path.join(HERE, fn)))
readme = read("README.md")
for needle in ["test-lab", "wh_northwind_analytics", "Microsoft.Build.Sql", "dacpac", "parameter.yml", "Branch out to new workspace"]:
    check(f"README mentions {needle}", needle in readme)
cs = read("cheat_sheet.md")
for needle in [".platform", "logicalId", "Branch out to new workspace", "Conflict", "deployment rules", "variable librar",
               "backward deployment", "dacpac", "SqlPackage", "Schema Compare", "Microsoft.Build.Sql", "fabric-cicd", "Decision table"]:
    check(f"cheat sheet mentions {needle}", needle.lower() in cs.lower())
pq = read("practice_questions.md")
check("practice questions: at least 5 questions", len(re.findall(r"^## Question \d", pq, re.M)) >= 5)
check("practice questions: every question has an answer",
      len(re.findall(r"^## Question \d", pq, re.M)) == len(re.findall(r"^\*\*Answer: [A-D]\*\*", pq, re.M)))

# ---------------------------------------------------------------- privacy
cands = [os.environ.get("DP700_BLOCKLIST", ""),
         os.path.join(os.path.dirname(REPO), "..", "dp700_series", ".private_blocklist.txt")]
block = []
for c in cands:
    if c and os.path.exists(c):
        block = [l.strip() for l in open(c, encoding="utf-8") if l.strip()]
        break
ALLOW = ["github.com/" + "ani" + "ket-work/DP-700", "ani" + "ket-work/DP-700"]
generic = [("email address", r"[\w.+-]+@[\w-]+\.[\w.]+")]
repo_generic = [("GUID", r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b"),
                ("local path", r"/(workspace|home/box)/")]
hits = []
scanned = 0
for root_, dirs, files in os.walk(REPO):
    dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
    for fn in files:
        fp = os.path.join(root_, fn)
        try:
            txt = open(fp, encoding="utf-8").read()
        except (UnicodeDecodeError, OSError):
            continue
        scanned += 1
        low = txt.lower()
        for a in ALLOW:
            low = low.replace(a.lower(), "")
        for b in block:
            if b.lower() in low:
                hits.append((os.path.relpath(fp, REPO), "blocklist entry #" + str(block.index(b) + 1)))
        for name, pat in generic + repo_generic:
            if re.search(pat, low):
                hits.append((os.path.relpath(fp, REPO), name))
check(f"privacy scan: {scanned} files, block list {'loaded (' + str(len(block)) + ' entries)' if block else 'not found, generic patterns only'}",
      not hits, "; ".join(f"{f}: {k}" for k, f in [(h[1], h[0]) for h in hits[:10]]))

# ---------------------------------------------------------------- report
passed = sum(1 for _, ok, _ in results if ok)
for name, ok, detail in results:
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail and not ok else ""))
print(f"\n{passed}/{len(results)} checks passed")
sys.exit(0 if passed == len(results) else 1)
