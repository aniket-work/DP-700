#!/usr/bin/env python3
"""Open Mirroring landing zone demo and contract validator for DP-700 Episode 09.

Northwind Trail Outfitters scenario. Builds a local copy of an Open Mirroring landing zone
(Files/LandingZone/<schema>.<table>/), validates it against the published landing zone contract,
and replays the change files into a local table so you can see how __rowMarker__ drives
inserts, updates, deletes and upserts.

Standard library only. If pyarrow is installed, the data files are written as Parquet;
otherwise the same rows are written as CSV, which Open Mirroring also accepts.

Usage:
  python3 scripts/open_mirroring_landing_zone_demo.py            build, validate and replay
  python3 scripts/open_mirroring_landing_zone_demo.py build      write the landing zone only
  python3 scripts/open_mirroring_landing_zone_demo.py validate   validate the landing zone only
  python3 scripts/open_mirroring_landing_zone_demo.py replay     replay change files only
  python3 scripts/open_mirroring_landing_zone_demo.py broken     show contract violations being caught
"""
import csv
import json
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LZ = os.path.join(ROOT, "open_mirroring_sample", "Files", "LandingZone")
BROKEN = os.path.join(ROOT, "open_mirroring_sample", "broken_examples")

try:
    import pyarrow as pa
    import pyarrow.parquet as pq
    HAVE_PARQUET = True
except Exception:
    HAVE_PARQUET = False

EXT = "parquet" if HAVE_PARQUET else "csv"

COLUMNS = ["order_id", "store_id", "quantity", "sales_amount", "status"]
KEY = ["order_id"]

# Initial load: __rowMarker__ is optional and not recommended for the initial load.
INITIAL = [
    dict(order_id=5001, store_id=1, quantity=1, sales_amount=249.00, status="Completed"),
    dict(order_id=5002, store_id=2, quantity=2, sales_amount=158.00, status="Completed"),
    dict(order_id=5003, store_id=3, quantity=1, sales_amount=219.00, status="Completed"),
    dict(order_id=5004, store_id=1, quantity=3, sales_amount=89.70, status="Completed"),
]

# Incremental change files. __rowMarker__: 0 insert, 1 update, 2 delete, 4 upsert.
CHANGES = [
    [
        dict(order_id=5005, store_id=4, quantity=2, sales_amount=318.00, status="Completed", __rowMarker__=0),
        dict(order_id=5003, store_id=3, quantity=1, sales_amount=219.00, status="Cancelled", __rowMarker__=1),
    ],
    [
        dict(order_id=5002, store_id=2, quantity=0, sales_amount=0.00, status="Deleted", __rowMarker__=2),
        dict(order_id=5004, store_id=1, quantity=3, sales_amount=79.70, status="Completed", __rowMarker__=4),
        dict(order_id=5006, store_id=2, quantity=1, sales_amount=399.00, status="Completed", __rowMarker__=4),
    ],
]

MARKERS = {0: "Insert", 1: "Update", 2: "Delete", 4: "Upsert"}


def fname(n):
    return f"{n:020d}.{EXT}"


def write_rows(path, rows, cols):
    if HAVE_PARQUET:
        data = {c: [r.get(c) for r in rows] for c in cols}
        pq.write_table(pa.table(data), path, compression="snappy")
    else:
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            for r in rows:
                w.writerow({c: r.get(c) for c in cols})


def read_rows(path):
    if path.endswith(".parquet"):
        if not HAVE_PARQUET:
            raise RuntimeError("Parquet file found but pyarrow is not installed")
        t = pq.read_table(path)
        cols = list(t.column_names)
        return cols, [dict(zip(cols, vals)) for vals in zip(*[t.column(c).to_pylist() for c in cols])] if t.num_rows else []
    with open(path, newline="", encoding="utf-8") as f:
        rd = csv.DictReader(f)
        cols = list(rd.fieldnames or [])
        rows = []
        for r in rd:
            out = {}
            for c in cols:
                v = r[c]
                if c in ("order_id", "store_id", "quantity", "__rowMarker__") and v not in ("", None):
                    v = int(v)
                elif c == "sales_amount" and v not in ("", None):
                    v = float(v)
                out[c] = v
            rows.append(out)
        return cols, rows


def build():
    if os.path.isdir(os.path.join(ROOT, "open_mirroring_sample")):
        shutil.rmtree(os.path.join(ROOT, "open_mirroring_sample"))
    table_dir = os.path.join(LZ, "dbo.online_orders")
    os.makedirs(table_dir)
    with open(os.path.join(table_dir, "_metadata.json"), "w", encoding="utf-8") as f:
        json.dump({"keyColumns": KEY}, f, indent=2)
        f.write("\n")
    # Optional partner events file lives at the landing zone level, not per table.
    with open(os.path.join(LZ, "_partnerEvents.json"), "w", encoding="utf-8") as f:
        json.dump({"partnerName": "NorthwindTrailOutfitters", "sourceInfo": {"sourceType": "OnlineStoreApp", "sourceVersion": "2026.12"}}, f, indent=2)
        f.write("\n")
    write_rows(os.path.join(table_dir, fname(1)), INITIAL, COLUMNS)
    for i, rows in enumerate(CHANGES, start=2):
        write_rows(os.path.join(table_dir, fname(i)), rows, COLUMNS + ["__rowMarker__"])
    print("=== BUILD: Open Mirroring landing zone ===")
    print(f"Data file format : {EXT.upper()}" + ("" if HAVE_PARQUET else " (pyarrow not installed, CSV fallback)"))
    for dirpath, _, files in os.walk(os.path.join(ROOT, "open_mirroring_sample")):
        for fn in sorted(files):
            rel = os.path.relpath(os.path.join(dirpath, fn), os.path.join(ROOT, "open_mirroring_sample"))
            print("  " + rel.replace(os.sep, "/"))
    print("  _metadata.json : " + json.dumps({"keyColumns": KEY}))


def validate_table(table_dir, label):
    problems = []
    notes = []
    folder = os.path.basename(table_dir)
    meta_path = os.path.join(table_dir, "_metadata.json")
    keys = None
    if os.path.isfile(meta_path):
        try:
            meta = json.load(open(meta_path, encoding="utf-8"))
        except Exception:
            meta = None
            problems.append("_metadata.json is not valid JSON")
        if isinstance(meta, dict):
            keys = meta.get("keyColumns", meta.get("KeyColumns"))
            if keys is None:
                notes.append("_metadata.json has no keyColumns: updates and deletes are not possible")
            elif not isinstance(keys, list) or not all(isinstance(k, str) for k in keys):
                problems.append("keyColumns must be a list of column names")
    else:
        notes.append("no _metadata.json: updates and deletes are not possible")

    data_files = sorted(f for f in os.listdir(table_dir) if f != "_metadata.json" and not f.startswith("_"))
    seq = []
    for fn in data_files:
        stem, ext = os.path.splitext(fn)
        if ext.lower() not in (".parquet", ".csv", ".txt"):
            problems.append(f"{fn}: unsupported file type")
            continue
        if len(stem) != 20 or not stem.isdigit():
            problems.append(f"{fn}: file name must be 20 digits, for example 00000000000000000001{ext}")
        else:
            seq.append(int(stem))
        try:
            cols, rows = read_rows(os.path.join(table_dir, fn))
        except Exception as ex:
            problems.append(f"{fn}: cannot read ({type(ex).__name__})")
            continue
        if "__rowMarker__" in cols:
            if cols[-1] != "__rowMarker__":
                problems.append(f"{fn}: __rowMarker__ must be the final column")
            bad = sorted({r["__rowMarker__"] for r in rows if r.get("__rowMarker__") not in MARKERS})
            if bad:
                problems.append(f"{fn}: unsupported __rowMarker__ values {bad} (allowed 0, 1, 2, 4)")
            needs_key = any(r.get("__rowMarker__") in (1, 2, 4) for r in rows)
            if needs_key and not keys:
                problems.append(f"{fn}: update, delete or upsert rows need keyColumns in _metadata.json")
            if keys:
                missing = [k for k in keys if k not in cols]
                if missing:
                    problems.append(f"{fn}: key columns missing from file: {missing}")
        if ext.lower() in (".csv", ".txt") and not cols:
            problems.append(f"{fn}: delimited text needs a header row")
    if seq and seq != list(range(seq[0], seq[0] + len(seq))):
        problems.append(f"file numbers are not continuous: {seq}")
    if keys:
        notes.append("keyColumns = " + ", ".join(keys) + " (cannot be changed once added)")
    print(f"--- {label}: {folder} ({len(data_files)} data files)")
    for n in notes:
        print("    note: " + n)
    for p in problems:
        print("    [VIOLATION] " + p)
    if not problems:
        print("    [PASS] landing zone contract satisfied")
    return problems


def validate():
    print("=== VALIDATE: landing zone contract ===")
    total = []
    for d in sorted(os.listdir(LZ)):
        p = os.path.join(LZ, d)
        if os.path.isdir(p):
            total += validate_table(p, "sample")
    return total


def replay(verbose=True):
    table_dir = os.path.join(LZ, "dbo.online_orders")
    keys = json.load(open(os.path.join(table_dir, "_metadata.json"), encoding="utf-8"))["keyColumns"]
    state = {}
    order = []
    print("=== REPLAY: replicator applies change files in order ===")
    files = sorted(f for f in os.listdir(table_dir) if f[:1].isdigit())
    for fn in files:
        cols, rows = read_rows(os.path.join(table_dir, fn))
        counts = {"inserted": 0, "updated": 0, "deleted": 0, "skipped": 0}
        log = []
        for r in rows:
            k = tuple(r[c] for c in keys)
            m = r.get("__rowMarker__", 0) if "__rowMarker__" in cols else 0
            exists = k in state
            clean = {c: r.get(c) for c in COLUMNS}
            if m == 0:
                if not exists:
                    order.append(k)
                state[k] = clean
                counts["inserted"] += 1
                log.append(f"insert {k[0]}")
            elif m == 1:
                if exists:
                    state[k] = clean
                    counts["updated"] += 1
                    log.append(f"update {k[0]}")
                else:
                    order.append(k)
                    state[k] = clean
                    counts["inserted"] += 1
                    log.append(f"update {k[0]} -> insert (row did not exist)")
            elif m == 2:
                if exists:
                    del state[k]
                    order.remove(k)
                    counts["deleted"] += 1
                    log.append(f"delete {k[0]}")
                else:
                    counts["skipped"] += 1
                    log.append(f"delete {k[0]} -> no change (row did not exist)")
            elif m == 4:
                if exists:
                    state[k] = clean
                    counts["updated"] += 1
                    log.append(f"upsert {k[0]} -> update")
                else:
                    order.append(k)
                    state[k] = clean
                    counts["inserted"] += 1
                    log.append(f"upsert {k[0]} -> insert")
        kind = "initial load" if "__rowMarker__" not in cols else "incremental changes"
        print(f"--- {fn} ({kind}): " + ", ".join(f"{v} {k}" for k, v in counts.items()))
        if verbose:
            for line in log:
                print("    " + line)
        print(f"    mirrored Delta table rows: {len(state)}")
    print("--- Mirrored table dbo.online_orders (read-only replica in OneLake) ---")
    print("    " + "  ".join(f"{c:<13}" for c in COLUMNS))
    for k in order:
        r = state[k]
        vals = [r[c] if c != "sales_amount" else f"{float(r[c]):.2f}" for c in COLUMNS]
        print("    " + "  ".join(f"{str(v):<13}" for v in vals))
    return state


def broken():
    print("=== BROKEN EXAMPLES: the validator catches contract violations ===")
    if os.path.isdir(BROKEN):
        shutil.rmtree(BROKEN)
    cases = {}

    # Case 1: __rowMarker__ is not the final column.
    d = os.path.join(BROKEN, "dbo.marker_not_last")
    os.makedirs(d)
    json.dump({"keyColumns": KEY}, open(os.path.join(d, "_metadata.json"), "w"))
    write_rows(os.path.join(d, fname(1)), [dict(r, __rowMarker__=4) for r in INITIAL[:2]], ["__rowMarker__"] + COLUMNS)
    cases[d] = 1

    # Case 2: file name is not 20 digits, and numbering skips a value.
    d = os.path.join(BROKEN, "dbo.bad_file_names")
    os.makedirs(d)
    json.dump({"keyColumns": KEY}, open(os.path.join(d, "_metadata.json"), "w"))
    write_rows(os.path.join(d, f"1.{EXT}"), INITIAL[:1], COLUMNS)
    write_rows(os.path.join(d, fname(3)), [dict(INITIAL[1], __rowMarker__=0)], COLUMNS + ["__rowMarker__"])
    cases[d] = 2

    # Case 3: updates without keyColumns.
    d = os.path.join(BROKEN, "dbo.updates_without_key")
    os.makedirs(d)
    json.dump({}, open(os.path.join(d, "_metadata.json"), "w"))
    write_rows(os.path.join(d, fname(1)), [dict(INITIAL[0], status="Cancelled", __rowMarker__=1)], COLUMNS + ["__rowMarker__"])
    cases[d] = 3

    # Case 4: unsupported row marker value 3.
    d = os.path.join(BROKEN, "dbo.unknown_marker")
    os.makedirs(d)
    json.dump({"keyColumns": KEY}, open(os.path.join(d, "_metadata.json"), "w"))
    write_rows(os.path.join(d, fname(1)), [dict(INITIAL[0], __rowMarker__=3)], COLUMNS + ["__rowMarker__"])
    cases[d] = 4

    caught = 0
    for d in cases:
        if validate_table(d, "broken"):
            caught += 1
    print(f"Broken examples caught: {caught} of {len(cases)}")
    return caught, len(cases)


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd in ("all", "build"):
        build()
    if cmd in ("all", "validate"):
        if not os.path.isdir(LZ):
            build()
        validate()
    if cmd in ("all", "replay"):
        if not os.path.isdir(LZ):
            build()
        replay()
    if cmd in ("all", "broken"):
        broken()
    if cmd not in ("all", "build", "validate", "replay", "broken"):
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
