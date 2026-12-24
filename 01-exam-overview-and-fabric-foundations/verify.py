#!/usr/bin/env python3
"""Validate the Episode 01 files: CSV row counts and schemas, notebook JSON, SQL file,
and that no private identifier from the private block list appears anywhere in the repository.

Usage: python verify.py
The private block list lives outside the repository. Its location is taken from the
DP700_BLOCKLIST environment variable, or from the default relative location two folders
above the repository root. If no block list is found, the privacy scan falls back to
generic patterns (email addresses and subscription style GUIDs).
"""
import csv, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
results = []

def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))

# ---------------------------------------------------------------- CSV files
EXPECTED = {
    "northwind_orders.csv": (200, ["order_id", "order_date", "store_id", "product_id", "quantity",
                                   "unit_price", "discount_pct", "sales_amount", "payment_method"]),
    "northwind_products.csv": (40, ["product_id", "product_name", "category", "unit_price", "unit_cost", "supplier"]),
    "northwind_stores.csv": (12, ["store_id", "store_name", "channel", "region", "city", "state"]),
}
tables = {}
for fn, (n, cols) in EXPECTED.items():
    p = os.path.join(HERE, "data", fn)
    if not os.path.exists(p):
        check(f"data/{fn} exists", False)
        continue
    with open(p, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
        f.seek(0)
        header = next(csv.reader(f))
    tables[fn] = rows
    check(f"data/{fn} has {n} rows", len(rows) == n, f"found {len(rows)}")
    check(f"data/{fn} schema", header == cols, ",".join(header))
    check(f"data/{fn} no empty values", all(all(v != "" for v in r.values()) for r in rows))

if len(tables) == 3:
    o, p, s = tables["northwind_orders.csv"], tables["northwind_products.csv"], tables["northwind_stores.csv"]
    pids = {r["product_id"] for r in p}
    sids = {r["store_id"] for r in s}
    check("orders reference existing products", all(r["product_id"] in pids for r in o))
    check("orders reference existing stores", all(r["store_id"] in sids for r in o))
    check("order ids unique", len({r["order_id"] for r in o}) == len(o))
    years = {r["order_date"][:4] for r in o}
    check("orders span 2025 and 2026", years == {"2025", "2026"}, ",".join(sorted(years)))
    check("order dates ISO format", all(re.fullmatch(r"\d{4}-\d{2}-\d{2}", r["order_date"]) for r in o))
    check("stores include retail and e-commerce channels",
          {"Retail Store", "E-commerce"} <= {r["channel"] for r in s})
    check("products have several categories", len({r["category"] for r in p}) >= 5)

# ---------------------------------------------------------------- notebook
nbp = os.path.join(HERE, "notebooks", "01_lakehouse_foundations.ipynb")
try:
    nb = json.load(open(nbp, encoding="utf-8"))
    check("notebook is valid JSON", True)
    check("notebook nbformat 4", nb.get("nbformat") == 4)
    cells = nb.get("cells", [])
    check("notebook has cells", len(cells) >= 6, f"{len(cells)} cells")
    check("notebook cells well formed", all(c.get("cell_type") in ("code", "markdown") and "source" in c for c in cells))
    check("code cells have outputs and execution_count",
          all("outputs" in c and "execution_count" in c for c in cells if c.get("cell_type") == "code"))
    src = "\n".join("".join(c["source"]) if isinstance(c["source"], list) else c["source"] for c in cells)
    for needle in ["Files/raw", "northwind_orders.csv", "northwind_products.csv", "northwind_stores.csv",
                   "bronze_orders", "bronze_products", "bronze_stores", "saveAsTable", ".join(",
                   "groupBy", "DESCRIBE HISTORY"]:
        check(f"notebook contains {needle}", needle in src)
    try:
        import nbformat  # optional
        nbformat.validate(nbformat.read(nbp, as_version=4))
        check("notebook passes nbformat validation", True)
    except ImportError:
        pass
    except Exception as ex:
        check("notebook passes nbformat validation", False, str(ex)[:120])
except Exception as ex:
    check("notebook is valid JSON", False, str(ex)[:120])

# ---------------------------------------------------------------- SQL
sp = os.path.join(HERE, "sql", "01_sql_analytics_endpoint_queries.sql")
sql = open(sp, encoding="utf-8").read() if os.path.exists(sp) else ""
check("SQL file exists", bool(sql))
for needle in ["bronze_orders", "bronze_products", "bronze_stores", "GROUP BY", "category", "store_name", "TOP 5", "READ ONLY"]:
    check(f"SQL contains {needle}", needle.lower() in sql.lower())
check("SQL statements end with semicolons", sql.rstrip().endswith(";"))

# ---------------------------------------------------------------- docs
for fn in ["README.md", "cheat_sheet.md", "practice_questions.md"]:
    check(f"{fn} exists", os.path.exists(os.path.join(HERE, fn)))
pq = open(os.path.join(HERE, "practice_questions.md"), encoding="utf-8").read()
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
# The public repository URL contains the GitHub owner name, which is public; allow it.
ALLOW = ["github.com/" + "ani" + "ket-work/DP-700", "ani" + "ket-work/DP-700"]
generic = [("email address", r"[\w.+-]+@[\w-]+\.[\w.]+"),
           ("GUID", r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b")]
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
