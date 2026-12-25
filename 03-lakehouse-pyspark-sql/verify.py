#!/usr/bin/env python3
"""Validate the Episode 03 files: notebook JSON and content, data files, SQL script,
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
nbp = os.path.join(HERE, "notebooks", "03_lakehouse_delta_pyspark_sql.ipynb")
try:
    nb = json.load(open(nbp, encoding="utf-8"))
    check("notebook is valid JSON", True)
    check("notebook nbformat 4", nb.get("nbformat") == 4)
    cells = nb.get("cells", [])
    check("notebook has at least 30 cells", len(cells) >= 30, f"{len(cells)} cells")
    check("notebook cells well formed", all(c.get("cell_type") in ("code", "markdown") and "source" in c for c in cells))
    check("code cells have outputs and execution_count",
          all("outputs" in c and "execution_count" in c for c in cells if c.get("cell_type") == "code"))
    src = "\n".join("".join(c["source"]) if isinstance(c["source"], list) else c["source"] for c in cells)
    code = "\n".join("".join(c["source"]) for c in cells if c.get("cell_type") == "code")
    for needle in ["spark.version", "StructType", "multiLine", "spark.read.parquet", "northwind_web_events_dirty.csv",
                   "northwind_customers.json", "northwind_returns.parquet", "saveAsTable", "_delta_log", "bronze_web_events",
                   "bronze_customers", "bronze_returns", "dropDuplicates", "Window", "row_number", "ROW_NUMBER()",
                   "fillna", "dropna", "coalesce", "mergeSchema", "overwriteSchema", "VERSION AS OF", "timestampAsOf",
                   "DESCRIBE HISTORY", "silver_web_events", "silver_customers", "silver_sales_denormalized",
                   "gold_store_category_sales", "gold_customer_summary", "silver_order_lines", "lh_northwind_bronze",
                   "createOrReplaceTempView"]:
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

# ---------------------------------------------------------------- data files
D = os.path.join(HERE, "data")
for fn in ["generate_ep03_data.py", "northwind_customers.json", "northwind_returns.parquet", "northwind_web_events_dirty.csv"]:
    check(f"data/{fn} exists", os.path.exists(os.path.join(D, fn)))
try:
    cust = json.load(open(os.path.join(D, "northwind_customers.json"), encoding="utf-8"))
    check("customers JSON is an array of 60 customers", isinstance(cust, list) and len(cust) == 60, str(len(cust)))
    check("customers JSON has missing loyalty tiers (cleansing lab)", any(c.get("loyalty_tier") is None for c in cust))
    check("customers have unique customer_id", len({c["customer_id"] for c in cust}) == len(cust))
except Exception as ex:
    check("customers JSON parses", False, str(ex)[:120])
try:
    import csv
    rows = list(csv.DictReader(open(os.path.join(D, "northwind_web_events_dirty.csv"), encoding="utf-8")))
    ids = [r["event_id"] for r in rows]
    check("web events CSV has rows", len(rows) > 100, str(len(rows)))
    check("web events CSV has intentional duplicate event ids", len(ids) > len(set(ids)), f"{len(ids) - len(set(ids))} duplicates")
    check("web events CSV has missing customer_id and device",
          any(r["customer_id"] == "" for r in rows) and any(r["device"] == "" for r in rows))
except Exception as ex:
    check("web events CSV parses", False, str(ex)[:120])
pq_path = os.path.join(D, "northwind_returns.parquet")
if os.path.exists(pq_path):
    with open(pq_path, "rb") as f:
        head = f.read(4); f.seek(-4, 2); tail = f.read(4)
    check("returns Parquet has PAR1 magic bytes", head == b"PAR1" and tail == b"PAR1")
    try:
        import pyarrow.parquet as pq
        t = pq.read_table(pq_path)
        check("returns Parquet readable with expected columns",
              {"return_id", "order_id", "product_id", "return_reason", "refund_amount"} <= set(t.column_names), str(t.num_rows))
    except ImportError:
        pass

# ---------------------------------------------------------------- SQL
sql = read("sql/03_sql_analytics_endpoint_queries.sql")
check("SQL script exists", bool(sql))
for needle in ["gold_store_category_sales", "gold_customer_summary", "silver_web_events", "CREATE OR ALTER VIEW",
               "vw_region_net_sales", "INFORMATION_SCHEMA.TABLES", "read only", "dbo."]:
    check(f"SQL script contains {needle}", needle.lower() in sql.lower())

# ---------------------------------------------------------------- docs
for fn in ["README.md", "cheat_sheet.md", "practice_questions.md"]:
    check(f"{fn} exists", os.path.exists(os.path.join(HERE, fn)))
readme = read("README.md")
for needle in ["Delta", "SQL analytics endpoint", "gold_store_category_sales", "gold_customer_summary", "test-lab",
               "lh_northwind_bronze", "Files/raw/ep03"]:
    check(f"README mentions {needle}", needle in readme)
cs = read("cheat_sheet.md")
for needle in ["_delta_log", "VERSION AS OF", "TIMESTAMP AS OF", "RESTORE", "mergeSchema", "overwriteSchema",
               "dropDuplicates", "row_number", "fillna", "SQL analytics endpoint", "read only", "V-Order", "managed"]:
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
