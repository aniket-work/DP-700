#!/usr/bin/env python3
"""Validate the Episode 02 files: notebook JSON and content, Environment spec, Airflow DAG,
documentation, and that no private identifier from the private block list appears anywhere
in the repository.

Usage: python verify.py
The private block list lives outside the repository. Its location is taken from the
DP700_BLOCKLIST environment variable, or from the default location beside the series folder.
If no block list is found, the privacy scan falls back to generic patterns (email addresses
and subscription style GUIDs).
"""
import ast, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
results = []

def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))

def read(rel):
    p = os.path.join(HERE, rel)
    return open(p, encoding="utf-8").read() if os.path.exists(p) else ""

# ---------------------------------------------------------------- notebook
nbp = os.path.join(HERE, "notebooks", "02_spark_settings_and_high_concurrency.ipynb")
try:
    nb = json.load(open(nbp, encoding="utf-8"))
    check("notebook is valid JSON", True)
    check("notebook nbformat 4", nb.get("nbformat") == 4)
    cells = nb.get("cells", [])
    check("notebook has at least 12 cells", len(cells) >= 12, f"{len(cells)} cells")
    check("notebook cells well formed", all(c.get("cell_type") in ("code", "markdown") and "source" in c for c in cells))
    check("code cells have outputs and execution_count",
          all("outputs" in c and "execution_count" in c for c in cells if c.get("cell_type") == "code"))
    src = "\n".join("".join(c["source"]) if isinstance(c["source"], list) else c["source"] for c in cells)
    code = "\n".join("".join(c["source"]) for c in cells if c.get("cell_type") == "code")
    for needle in ["spark.version", "spark.conf.get", "spark.driver.memory", "spark.executor.cores",
                   "spark.dynamicAllocation.enabled", "spark.sql.parquet.vorder.enabled",
                   "spark.microsoft.delta.optimizeWrite.enabled", "bronze_orders", "bronze_products",
                   "silver_order_lines", ".join(", "dropDuplicates", "saveAsTable", "DESCRIBE HISTORY",
                   "DESCRIBE DETAIL", "lh_northwind_bronze"]:
        check(f"notebook contains {needle}", needle in src)
    try:
        ast.parse(code)
        check("notebook code cells parse as Python", True)
    except SyntaxError as ex:
        check("notebook code cells parse as Python", False, str(ex))
    try:
        import nbformat
        nbformat.validate(nbformat.read(nbp, as_version=4))
        check("notebook passes nbformat validation", True)
    except ImportError:
        pass
    except Exception as ex:
        check("notebook passes nbformat validation", False, str(ex)[:120])
except Exception as ex:
    check("notebook is valid JSON", False, str(ex)[:120])

# ---------------------------------------------------------------- environment spec
env = read("environment/env_northwind_spark.yml")
check("environment spec exists", bool(env))
for needle in ["env_northwind_spark", "runtime_version", "spark.sql.parquet.vorder.enabled",
               "spark.microsoft.delta.optimizeWrite.enabled", "spark.highConcurrency.max", "libraries", "Publish"]:
    check(f"environment spec contains {needle}", needle in env)
try:
    import yaml
    d = yaml.safe_load(env)["environment"]
    check("environment spec parses as YAML", True)
    check("environment spec runtime 2.0", str(d.get("runtime_version")) == "2.0")
    check("environment spec enables V-Order and optimize write",
          d["spark_properties"].get("spark.sql.parquet.vorder.enabled") == "true"
          and d["spark_properties"].get("spark.microsoft.delta.optimizeWrite.enabled") == "true")
except ImportError:
    pass
except Exception as ex:
    check("environment spec parses as YAML", False, str(ex)[:120])

# ---------------------------------------------------------------- Airflow DAG
dag = read("airflow/northwind_daily_dag.py")
check("Airflow DAG exists", bool(dag))
try:
    tree = ast.parse(dag)
    check("Airflow DAG parses as Python", True)
    imports = [n for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))]
    check("Airflow DAG imports airflow and the Microsoft Fabric provider",
          "from airflow import DAG" in dag and "airflow.providers.microsoft.fabric" in dag)
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
    names = [getattr(c.func, "id", getattr(c.func, "attr", "")) for c in calls]
    check("Airflow DAG defines a DAG", "DAG" in names)
    check("Airflow DAG runs two Fabric jobs", names.count("MSFabricRunJobOperator") == 2)
except SyntaxError as ex:
    check("Airflow DAG parses as Python", False, str(ex))
for needle in ["northwind_daily_silver_refresh", "RunNotebook", "fabric_default", "load_bronze >> build_silver", "schedule="]:
    check(f"Airflow DAG contains {needle}", needle in dag)

# ---------------------------------------------------------------- docs
for fn in ["README.md", "cheat_sheet.md", "practice_questions.md"]:
    check(f"{fn} exists", os.path.exists(os.path.join(HERE, fn)))
readme = read("README.md")
for needle in ["Configure Spark workspace settings", "Configure OneLake workspace settings",
               "Configure domain workspace settings", "Configure Apache Airflow workspace settings", "test-lab"]:
    check(f"README mentions {needle}", needle in readme)
cs = read("cheat_sheet.md")
for needle in ["Starter Pool", "High concurrency", "OneLake diagnostics", "Shortcut cache", "Default domain",
               "Delegated settings", "Git sync", "custom pool"]:
    check(f"cheat sheet mentions {needle}", needle.lower() in cs.lower())
pq = read("practice_questions.md")
check("practice questions: 5 questions", len(re.findall(r"^## Question \d", pq, re.M)) == 5)
check("practice questions: 5 answers", len(re.findall(r"^\*\*Answer: [A-D]\*\*", pq, re.M)) == 5)

# ---------------------------------------------------------------- privacy
cands = [os.environ.get("DP700_BLOCKLIST", ""),
         os.path.join(os.path.dirname(REPO), "..", "dp700_series", ".private_blocklist.txt")]
block = []
for c in cands:
    if c and os.path.exists(c):
        block = [l.strip() for l in open(c, encoding="utf-8") if l.strip()]
        break
ALLOW = ["github.com/" + "ani" + "ket-work/DP-700", "ani" + "ket-work/DP-700"]
generic = [("email address", r"[\w.+-]+@[\w-]+\.[\w.]+"),
           ("GUID", r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b"),
           ("local path", r"/(workspace|home/box)/")]
hits = []
scanned = 0
for root, dirs, files in os.walk(REPO):
    dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
    for fn in files:
        fp = os.path.join(root, fn)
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
        for name, pat in generic:
            if re.search(pat, low):
                hits.append((os.path.relpath(fp, REPO), name))
check(f"privacy scan: {scanned} files, block list {'loaded (' + str(len(block)) + ' entries)' if block else 'not found, generic patterns only'}",
      not hits, "; ".join(f"{f}: {k}" for f, k in hits[:10]))

# ---------------------------------------------------------------- report
passed = sum(1 for _, ok, _ in results if ok)
for name, ok, detail in results:
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail and not ok else ""))
print(f"\n{passed}/{len(results)} checks passed")
sys.exit(0 if passed == len(results) else 1)
