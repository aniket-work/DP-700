#!/usr/bin/env python3
"""Offline simulator for DP-700 Episode 08: Loading Patterns, Dimensional Models and SCD.

Northwind Trail Outfitters scenario. Standard library only, no network, no secrets.

Usage:
  python3 scripts/scd_and_watermark_simulator.py              run every demonstration
  python3 scripts/scd_and_watermark_simulator.py watermark    full vs watermark incremental loads
  python3 scripts/scd_and_watermark_simulator.py scd          SCD Type 1, 2 and 3 row evolution
  python3 scripts/scd_and_watermark_simulator.py pit          point in time revenue verification
  python3 scripts/scd_and_watermark_simulator.py exam         DP-700 exam scenarios
"""
import copy
import hashlib
import sys

START_WATERMARK = "1900-01-01 00:00:00"
OPEN_END = "9999-12-31"

# Source extract. Batch 2 changes two existing lines and adds four new lines.
SOURCE = [
    dict(order_id=1001, order_line=1, store_id=1, qty=1, amount=249.00, status="Completed", ts="2026-12-23 09:05:00", batch=1),
    dict(order_id=1001, order_line=2, store_id=1, qty=2, amount=78.00, status="Completed", ts="2026-12-23 09:05:00", batch=1),
    dict(order_id=1002, order_line=1, store_id=2, qty=1, amount=189.50, status="Completed", ts="2026-12-23 14:20:00", batch=1),
    dict(order_id=1003, order_line=1, store_id=3, qty=1, amount=219.00, status="Completed", ts="2026-12-24 10:15:00", batch=1),
    dict(order_id=1004, order_line=1, store_id=1, qty=2, amount=318.00, status="Completed", ts="2026-12-24 11:40:00", batch=1),
    dict(order_id=1005, order_line=1, store_id=4, qty=3, amount=89.70, status="Completed", ts="2026-12-24 15:02:00", batch=1),
    dict(order_id=1006, order_line=1, store_id=2, qty=4, amount=39.60, status="Completed", ts="2026-12-24 16:30:00", batch=1),
    dict(order_id=1006, order_line=2, store_id=2, qty=1, amount=24.00, status="Completed", ts="2026-12-24 16:30:00", batch=1),
    dict(order_id=1003, order_line=1, store_id=3, qty=2, amount=438.00, status="Completed", ts="2026-12-25 08:10:00", batch=2),
    dict(order_id=1005, order_line=1, store_id=4, qty=3, amount=89.70, status="Cancelled", ts="2026-12-25 08:45:00", batch=2),
    dict(order_id=1007, order_line=1, store_id=1, qty=2, amount=379.00, status="Completed", ts="2026-12-25 09:30:00", batch=2),
    dict(order_id=1008, order_line=1, store_id=3, qty=1, amount=399.00, status="Completed", ts="2026-12-25 12:05:00", batch=2),
    dict(order_id=1008, order_line=2, store_id=3, qty=2, amount=258.00, status="Completed", ts="2026-12-25 12:05:00", batch=2),
    dict(order_id=1009, order_line=1, store_id=5, qty=3, amount=134.70, status="Completed", ts="2026-12-25 17:25:00", batch=2),
]

STORES_INITIAL = [
    dict(store_id=1, store_name="Banff Trailhead", region="Mountain", tier="Flagship"),
    dict(store_id=2, store_name="Canmore Riverside", region="Mountain", tier="Standard"),
    dict(store_id=3, store_name="Calgary Downtown", region="West", tier="Flagship"),
    dict(store_id=4, store_name="Edmonton North", region="North", tier="Standard"),
    dict(store_id=5, store_name="Kelowna Lak", region="Interior", tier="Standard"),
    dict(store_id=6, store_name="Vancouver Harbour", region="West", tier="Standard"),
]

SALES = [
    (1, "2026-06-15", 1, 4200.00), (2, "2026-09-10", 1, 3800.00), (3, "2026-11-20", 1, 5100.00),
    (4, "2026-12-05", 1, 2900.00), (5, "2026-12-19", 1, 1500.00), (6, "2026-12-20", 1, 1800.00),
    (7, "2026-12-22", 1, 2200.00), (8, "2026-12-24", 1, 2600.00), (9, "2026-11-20", 2, 1700.00),
    (10, "2026-12-22", 3, 3300.00), (11, "2026-12-23", 5, 900.00), (12, "2026-12-24", 9, 450.00),
]


def row_hash(r):
    text = f"{r['store_id']}|{r['qty']}|{r['amount']:.2f}|{r['status']}"
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def latest_versions(rows):
    best = {}
    for r in rows:
        k = (r["order_id"], r["order_line"])
        if k not in best or r["ts"] > best[k]["ts"]:
            best[k] = r
    return [best[k] for k in sorted(best)]


def upsert(fact, staged, batch):
    updated = inserted = 0
    for s in staged:
        k = (s["order_id"], s["order_line"])
        if k in fact:
            if fact[k]["hash"] != row_hash(s):
                fact[k] = dict(s, hash=row_hash(s), loaded_batch=batch)
                updated += 1
        else:
            fact[k] = dict(s, hash=row_hash(s), loaded_batch=batch)
            inserted += 1
    return updated, inserted


def demo_watermark():
    print("=== FULL LOAD VS WATERMARK INCREMENTAL LOAD ===")
    full_rows = len(latest_versions(SOURCE))
    print(f"Full load each night: truncate and reload every current line -> {full_rows} rows read on every run.")
    print("Incremental load: read only rows newer than the stored high watermark.\n")

    wm = START_WATERMARK
    fact = {}
    runs = [
        (1, "Batch 1 first load", 1, None),
        (2, "Batch 2 incremental load", 2, None),
        (3, "Batch 2 re-run (idempotent)", 2, None),
        (4, "Forced replay of Batch 2", 2, "2026-12-24 16:30:00"),
    ]
    results = []
    print(f"{'run':<4}{'label':<30}{'watermark_from':<21}{'staged':>7}{'updated':>9}{'inserted':>10}{'fact':>6}  watermark_to")
    for run_no, label, max_batch, forced_from in runs:
        wm_from = forced_from or wm
        delta = [r for r in SOURCE if r["ts"] > wm_from and r["batch"] <= max_batch]
        staged = latest_versions(delta)
        updated, inserted = upsert(fact, staged, run_no)
        if staged and forced_from is None:
            wm = max(s["ts"] for s in staged)
        results.append(dict(run=run_no, staged=len(staged), updated=updated, inserted=inserted, fact=len(fact), wm=wm))
        print(f"{run_no:<4}{label:<30}{wm_from:<21}{len(staged):>7}{updated:>9}{inserted:>10}{len(fact):>6}  {wm}")
    dup = len(fact) - len(set(fact))
    print(f"\nDuplicate business keys in fact_orders_incremental: {dup}")
    changed = fact[(1003, 1)]
    print(f"Order 1003 line 1 after Batch 2: qty {changed['qty']}, amount {changed['amount']:.2f}")
    print(f"Order 1005 line 1 after Batch 2: status {fact[(1005, 1)]['status']}")
    print("Rows processed by the incremental runs:", sum(r["staged"] for r in results[:2]),
          "vs full reloads of both nights:", 8 + full_rows)
    return results


def build_dimension():
    dim = [dict(store_sk=-1, store_id=-1, store_name="Unknown", region="Unknown", tier="Unknown",
                effective_from="1900-01-01", effective_to=OPEN_END, is_current=1, previous_region=None)]
    for i, s in enumerate(sorted(STORES_INITIAL, key=lambda x: x["store_id"]), start=1):
        dim.append(dict(s, store_sk=i, effective_from="2025-01-01", effective_to=OPEN_END, is_current=1, previous_region=None))
    return dim


def current_row(dim, store_id):
    return next(d for d in dim if d["store_id"] == store_id and d["is_current"] == 1)


def apply_type1(dim, store_id, **attrs):
    row = current_row(dim, store_id)
    changed = any(row[k] != v for k, v in attrs.items())
    row.update(attrs)
    return changed


def apply_type2(dim, store_id, change_date, **attrs):
    row = current_row(dim, store_id)
    if all(row[k] == v for k, v in attrs.items()):
        return False
    row["effective_to"] = change_date
    row["is_current"] = 0
    new = dict(row)
    new.update(attrs)
    new.update(store_sk=max(d["store_sk"] for d in dim) + 1, effective_from=change_date,
               effective_to=OPEN_END, is_current=1)
    dim.append(new)
    return True


def apply_type3(dim, store_id, new_region):
    row = current_row(dim, store_id)
    if row["region"] == new_region:
        return False
    row["previous_region"] = row["region"]
    row["region"] = new_region
    return True


def print_dim(dim, store_ids):
    print(f"  {'sk':>3} {'store_id':>8}  {'store_name':<18}{'region':<10}{'prev_region':<12}{'from':<12}{'to':<12}{'current'}")
    for d in sorted(dim, key=lambda x: (x["store_id"], x["effective_from"])):
        if d["store_id"] in store_ids:
            prev = d["previous_region"] or ""
            print(f"  {d['store_sk']:>3} {d['store_id']:>8}  {d['store_name']:<18}{d['region']:<10}{prev:<12}"
                  f"{d['effective_from']:<12}{d['effective_to']:<12}{d['is_current']}")


def demo_scd():
    print("=== SCD TYPE 1, TYPE 2 AND TYPE 3 ROW EVOLUTION ===")
    dim = build_dimension()
    print("Initial load (surrogate keys from ROW_NUMBER, Unknown member sk -1):")
    print_dim(dim, {1, 5})

    apply_type1(dim, 5, store_name="Kelowna Lake")
    print("\nSCD Type 1: spelling fix for store 5 overwrites in place, same surrogate key, no history:")
    print_dim(dim, {5})

    apply_type2(dim, 1, "2026-12-20", region="West")
    print("\nSCD Type 2: Banff Trailhead moves Mountain -> West on 2026-12-20.")
    print("Old row expired (effective_to 2026-12-20, is_current 0); new row gets a new surrogate key:")
    print_dim(dim, {1})

    before = len(dim)
    apply_type1(dim, 5, store_name="Kelowna Lake")
    apply_type2(dim, 1, "2026-12-20", region="West")
    print(f"\nRe-run of both changes: dimension rows before {before}, after {len(dim)} (idempotent).")

    dim3 = build_dimension()
    apply_type3(dim3, 1, "West")
    print("\nSCD Type 3: keeps only the previous value in an extra column, one row per store:")
    print_dim(dim3, {1})
    print("\nOther types: Type 0 never changes (original value kept). Type 6 = 1 + 2 + 3:"
          " Type 2 rows plus a current value column on every version.")
    return dim


def version_at(dim, store_id, day):
    for d in dim:
        if d["store_id"] == store_id and d["effective_from"] <= day < d["effective_to"]:
            return d
    return next(d for d in dim if d["store_sk"] == -1)


def demo_pit():
    print("=== POINT IN TIME REVENUE VERIFICATION ===")
    dim = build_dimension()
    apply_type1(dim, 5, store_name="Kelowna Lake")
    apply_type2(dim, 1, "2026-12-20", region="West")

    print(f"{'sale':>4}  {'sale_date':<11}{'store':>6}{'sk':>4}  {'region_at_sale_date':<20}{'amount':>9}")
    pit = {}
    for sale_id, day, store_id, amount in SALES:
        v = version_at(dim, store_id, day)
        pit[v["region"]] = pit.get(v["region"], 0.0) + amount
        print(f"{sale_id:>4}  {day:<11}{store_id:>6}{v['store_sk']:>4}  {v['region']:<20}{amount:>9.2f}")

    cur = {}
    for _, _, store_id, amount in SALES:
        rows = [d for d in dim if d["store_id"] == store_id and d["is_current"] == 1]
        region = rows[0]["region"] if rows else "Unknown"
        cur[region] = cur.get(region, 0.0) + amount

    print("\nRevenue by region, point in time (SCD Type 2):")
    for k in sorted(pit):
        print(f"  {k:<10}{pit[k]:>10.2f}")
    print("Revenue by region, current row only (what SCD Type 1 would show):")
    for k in sorted(cur):
        print(f"  {k:<10}{cur[k]:>10.2f}")
    banff_mountain = sum(a for _, d, s, a in SALES if s == 1 and d < "2026-12-20")
    banff_west = sum(a for _, d, s, a in SALES if s == 1 and d >= "2026-12-20")
    print(f"\nBanff Trailhead: Mountain {banff_mountain:.2f} before the move, West {banff_west:.2f} from the move date.")
    print("With SCD Type 1 the whole", f"{banff_mountain + banff_west:.2f}", "would be reported under West.")
    unknown = sum(a for _, _, s, a in SALES if not any(d["store_id"] == s for d in dim))
    print(f"Sales attached to the Unknown member (-1): {unknown:.2f} (store 9 arrived before its dimension row).")
    return pit, cur


SCENARIOS = [
    ("A nightly load must process only orders changed since the last successful run.",
     "Store the high watermark in a control table, read rows newer than it, and advance it only after the load succeeds."),
    ("A pipeline run fails after copying data but before the watermark is saved, then runs again.",
     "The same delta is read again, so the write must be an idempotent upsert (MERGE or UPDATE plus INSERT) on the business key."),
    ("A product description typo is corrected and history of the typo is not needed.",
     "SCD Type 1: overwrite the attribute in place."),
    ("A store changes region and reports must show revenue under the region at the time of each sale.",
     "SCD Type 2: expire the old row, insert a new row with a new surrogate key, effective_from, effective_to and is_current."),
    ("Analysts need only the current and immediately previous value of an attribute.",
     "SCD Type 3: add a previous value column."),
    ("A fact row arrives for a customer that does not exist in the dimension yet.",
     "Late arriving dimension: use the Unknown member (-1) or insert an inferred member, then fix it when details arrive."),
    ("A Lakehouse silver table must process only inserted, updated and deleted rows since the last version.",
     "Enable Delta Lake Change Data Feed and read table_changes() from the last processed version."),
    ("Surrogate keys are needed for a dimension in Fabric Data Warehouse.",
     "IDENTITY columns are supported, or generate keys with ROW_NUMBER(); IDENTITY values can have gaps."),
]


def demo_exam():
    print("=== DP-700 EXAM SCENARIOS ===")
    for i, (q, a) in enumerate(SCENARIOS, start=1):
        print(f"[{i}] {q}")
        print(f"    -> {a}")


def main(argv):
    choice = argv[1] if len(argv) > 1 else "all"
    if choice not in ("all", "watermark", "scd", "pit", "exam"):
        print(__doc__)
        return 2
    if choice in ("all", "watermark"):
        demo_watermark()
        print()
    if choice in ("all", "scd"):
        demo_scd()
        print()
    if choice in ("all", "pit"):
        demo_pit()
        print()
    if choice in ("all", "exam"):
        demo_exam()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
