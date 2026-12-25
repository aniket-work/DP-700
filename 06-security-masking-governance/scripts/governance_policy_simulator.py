#!/usr/bin/env python3
"""Northwind Trail Outfitters: Fabric governance policy simulator (offline, no Fabric connection).

Shows, for four Northwind personas, how Microsoft Fabric decides what a SQL query returns:
  1. Workspace role gate (Admin, Member, Contributor hold CONTROL on the Warehouse)
  2. Object-Level Security (OLS): GRANT / DENY on tables, views and schemas; DENY overrides GRANT
  3. Column-Level Security (CLS): GRANT SELECT on a column list; DENY SELECT on sensitive columns
  4. Row-Level Security (RLS): security policy + inline TVF predicate (applies to every user, including dbo)
  5. Dynamic Data Masking (DDM): masks applied to query results unless the caller has UNMASK or CONTROL

Then it applies governance rules: sensitivity label inheritance and item endorsement.

Usage:
  python3 scripts/governance_policy_simulator.py            # all personas + governance rules
  python3 scripts/governance_policy_simulator.py --persona liam_chen
  python3 scripts/governance_policy_simulator.py --json     # machine readable output
"""
import argparse
import json
import sys

WORKSPACE = "test-lab"
WAREHOUSE = "wh_northwind_analytics"
CONTROL_ROLES = {"Admin", "Member", "Contributor"}

STORES = [
    (1, "Northwind Banff Trailhead", "West"),
    (2, "Northwind Vancouver Harbour", "West"),
    (3, "Northwind Toronto Queen", "Central"),
    (4, "Northwind Montreal Plateau", "East"),
    (5, "Northwind Halifax Waterfront", "East"),
]
SALES_ROWS = {1: 60, 2: 60, 3: 60, 4: 60, 5: 60}  # Episode 04 load: 300 rows across 5 stores

CUSTOMER_COLUMNS = ["customer_key", "full_name", "email", "phone", "birth_date",
                    "loyalty_points", "loyalty_tier", "home_region"]
MASKS = {
    "full_name": 'partial(1,"XXXX",1)',
    "email": "email()",
    "phone": 'partial(0,"XXXXXX",4)',
    "birth_date": "default()",
    "loyalty_points": "random(1, 500)",
}
SAMPLE_CUSTOMER = {
    "customer_key": "1", "full_name": "Nora Fielding", "email": "nora.fielding@example.com",
    "phone": "604-555-0142", "birth_date": "1988-04-12", "loyalty_points": "420",
    "loyalty_tier": "Gold", "home_region": "West",
}

# sec.store_manager_access: persona -> store keys (0 = every store)
RLS_MAP = {
    "liam_chen": {1, 2},
    "aisha_rahman": {4, 5},
    "dana_wu": {0},
}

PERSONAS = [
    dict(id="priya_nair", name="Priya Nair", job="Data Engineer", workspace_role="Contributor",
         item_permissions=set(), sql_roles=set(), rls_mapped=False),
    dict(id="liam_chen", name="Liam Chen", job="West Region Store Manager", workspace_role="Viewer",
         item_permissions={"Read"}, sql_roles={"nw_store_analysts"}, rls_mapped=True),
    dict(id="sofia_martin", name="Sofia Martin", job="Marketing Analyst", workspace_role=None,
         item_permissions={"Read", "ReadData"}, sql_roles={"nw_marketing_readers"}, rls_mapped=False),
    dict(id="maya_patel", name="Maya Patel", job="External Retail Auditor", workspace_role=None,
         item_permissions={"Read"}, sql_roles={"nw_external_auditors"}, rls_mapped=False),
]

# Explicit SQL permissions per custom role: (state, permission, object, column or None)
ROLE_PERMS = {
    "nw_store_analysts": [
        ("GRANT", "SELECT", "dbo.dim_customer_protected", "customer_key"),
        ("GRANT", "SELECT", "dbo.dim_customer_protected", "loyalty_tier"),
        ("GRANT", "SELECT", "dbo.dim_customer_protected", "home_region"),
        ("DENY", "SELECT", "dbo.dim_customer_protected", "email"),
        ("DENY", "SELECT", "dbo.dim_customer_protected", "phone"),
        ("DENY", "SELECT", "dbo.dim_customer_protected", "birth_date"),
        ("GRANT", "SELECT", "dbo.dim_store", None),
        ("GRANT", "SELECT", "dbo.fact_sales", None),
        ("GRANT", "SELECT", "dbo.vw_customer_loyalty_summary", None),
    ],
    "nw_marketing_readers": [
        ("GRANT", "SELECT", "dbo.dim_customer_protected", None),
    ],
    "nw_support_unmask": [
        ("GRANT", "SELECT", "dbo.dim_customer_protected", None),
        ("GRANT", "UNMASK", "dbo.dim_customer_protected", None),
    ],
    "nw_external_auditors": [
        ("GRANT", "SELECT", "SCHEMA::dbo", None),
        ("DENY", "SELECT", "dbo.dim_customer_protected", None),
        ("GRANT", "SELECT", "dbo.vw_customer_loyalty_summary", None),
    ],
}

LABEL_ORDER = ["Public", "General", "Confidential", "Highly Confidential"]


def mask_value(col, value):
    if col == "email":
        return value[0] + "XXX@XXXX.com"
    if col == "full_name":
        return value[0] + "XXXX" + value[-1]
    if col == "phone":
        return "XXXXXX" + value[-4:]
    if col == "birth_date":
        return "1900-01-01"
    if col == "loyalty_points":
        return "random 1..500"
    return value


def perms_for(persona):
    out = []
    for r in persona["sql_roles"]:
        out.extend(ROLE_PERMS[r])
    return out


def object_access(persona, obj):
    """OLS: returns (allowed, reason)."""
    if persona["workspace_role"] in CONTROL_ROLES:
        return True, "workspace %s has CONTROL: object permissions are not restrictive" % persona["workspace_role"]
    perms = perms_for(persona)
    schema = "SCHEMA::" + obj.split(".")[0]
    deny_obj = any(s == "DENY" and p == "SELECT" and o == obj and c is None for s, p, o, c in perms)
    if deny_obj:
        return False, "DENY SELECT ON %s overrides every GRANT (DENY wins)" % obj
    grant_obj = any(s == "GRANT" and p == "SELECT" and o in (obj, schema) and c is None for s, p, o, c in perms)
    grant_cols = any(s == "GRANT" and p == "SELECT" and o == obj and c is not None for s, p, o, c in perms)
    if grant_obj or grant_cols:
        return True, "GRANT SELECT on the object, its schema, or some of its columns"
    if "ReadData" in persona["item_permissions"]:
        return True, "item permission ReadData reads all tables and views (like db_datareader)"
    if "Read" in persona["item_permissions"]:
        return False, "item permission Read is CONNECT only: no SELECT without a T-SQL GRANT"
    return False, "no access path"


def column_access(persona, obj, col):
    """CLS: DENY on the column wins; otherwise column grant, table grant, or ReadData."""
    if persona["workspace_role"] in CONTROL_ROLES:
        return True
    perms = perms_for(persona)
    if any(s == "DENY" and p == "SELECT" and o == obj and c == col for s, p, o, c in perms):
        return False
    col_grants = [c for s, p, o, c in perms if s == "GRANT" and p == "SELECT" and o == obj and c is not None]
    table_grant = any(s == "GRANT" and p == "SELECT" and o in (obj, "SCHEMA::" + obj.split(".")[0]) and c is None
                      for s, p, o, c in perms)
    if table_grant or "ReadData" in persona["item_permissions"]:
        return True
    return col in col_grants


def has_unmask(persona):
    if persona["workspace_role"] in CONTROL_ROLES:
        return True
    perms = perms_for(persona)
    if any(s == "DENY" and p == "UNMASK" for s, p, o, c in perms):
        return False
    return any(s == "GRANT" and p == "UNMASK" for s, p, o, c in perms)


def rls_rows(persona, table):
    """RLS applies to every user, including dbo and workspace Admin/Member/Contributor."""
    keys = RLS_MAP.get(persona["id"], set()) if persona["rls_mapped"] or persona["id"] in RLS_MAP else set()
    if 0 in keys:
        visible = [s for s in STORES]
    else:
        visible = [s for s in STORES if s[0] in keys]
    if table == "dbo.dim_store":
        return len(visible), len(STORES), [s[1] for s in visible]
    rows = sum(SALES_ROWS[s[0]] for s in visible)
    return rows, sum(SALES_ROWS.values()), [s[1] for s in visible]


def evaluate(persona):
    res = {"persona": persona["id"], "name": persona["name"], "job": persona["job"],
           "workspace_role": persona["workspace_role"] or "none (item share only)",
           "item_permissions": sorted(persona["item_permissions"]), "sql_roles": sorted(persona["sql_roles"])}
    res["control"] = persona["workspace_role"] in CONTROL_ROLES
    # RLS on dim_store and fact_sales
    res["rls"] = {}
    for t in ("dbo.dim_store", "dbo.fact_sales"):
        ok, why = object_access(persona, t)
        if not ok:
            res["rls"][t] = {"select": False, "reason": why}
        else:
            seen, total, stores = rls_rows(persona, t)
            res["rls"][t] = {"select": True, "rows_visible": seen, "rows_total": total, "stores": stores,
                             "reason": "RLS policy sec.StoreRegionPolicy filters every user; mapping decides"}
    # Customer table: OLS + CLS + DDM
    ok, why = object_access(persona, "dbo.dim_customer_protected")
    cust = {"select": ok, "reason": why}
    if ok:
        cols = {}
        unmask = has_unmask(persona)
        for c in CUSTOMER_COLUMNS:
            if not column_access(persona, "dbo.dim_customer_protected", c):
                cols[c] = "DENIED (CLS)"
            elif c in MASKS and not unmask:
                cols[c] = "MASKED " + mask_value(c, SAMPLE_CUSTOMER[c])
            else:
                cols[c] = "VISIBLE " + SAMPLE_CUSTOMER[c]
        cust["columns"] = cols
        cust["unmask"] = unmask
    res["customer_table"] = cust
    ok2, why2 = object_access(persona, "dbo.vw_customer_loyalty_summary")
    res["summary_view"] = {"select": ok2, "reason": why2}
    return res


# ---------------------------------------------------------------- governance rules
LABEL_FLOW = [
    ("lh_northwind_bronze", "Confidential", "manual"),
    ("wh_northwind_analytics", "Confidential", "manual"),
    ("sm_northwind_sales (new semantic model on wh_northwind_analytics)", None, "inheritance upon creation"),
    ("rpt_northwind_regional (new report on sm_northwind_sales)", None, "inheritance upon creation"),
    ("rpt_northwind_regional exported to .xlsx", None, "export keeps the label"),
]

ENDORSEMENT = [
    ("Promoted", "Any user with write permission on the item", "Any item except Power BI dashboards",
     "Creator says: ready for sharing and reuse"),
    ("Certified", "Only reviewers authorized by a Fabric admin (can be delegated per domain)",
     "Any item except Power BI dashboards", "Authorized reviewer says: reliable, meets org standards"),
    ("Master data", "Only reviewers authorized by a Fabric admin", "Only items that contain data (lakehouse, warehouse, semantic model)",
     "Authoritative single source of truth"),
]


def label_inheritance():
    out = []
    parent = None
    for item, label, how in LABEL_FLOW:
        if label is None:
            label = parent
        out.append({"item": item, "label": label, "how": how})
        if "exported" not in item:
            parent = label
    return out


def downstream_change(existing_label, existing_manual, new_parent_label):
    """Downstream inheritance never overwrites manual labels and never applies a less restrictive label."""
    if existing_manual:
        return existing_label, "kept: downstream inheritance never overwrites a manually applied label"
    if existing_label and LABEL_ORDER.index(existing_label) >= LABEL_ORDER.index(new_parent_label):
        return existing_label, "kept: downstream inheritance never overwrites with a less restrictive label"
    return new_parent_label, "updated from parent"


def can_endorse(badge, write_permission, authorized_reviewer, item_contains_data=True, is_dashboard=False):
    if is_dashboard:
        return False, "Power BI dashboards cannot be endorsed"
    if badge == "Promoted":
        return (write_permission, "write permission on the item" if write_permission else "needs write permission")
    if badge == "Certified":
        return (authorized_reviewer, "authorized reviewer" if authorized_reviewer else "only Fabric admin authorized reviewers")
    if badge == "Master data":
        if not item_contains_data:
            return False, "Master data applies only to items that contain data"
        return (authorized_reviewer, "authorized reviewer" if authorized_reviewer else "only Fabric admin authorized reviewers")
    raise ValueError(badge)


def print_persona(res):
    print("=" * 78)
    print("Persona: %s (%s)" % (res["name"], res["job"]))
    print("  Workspace role: %s | Item permissions: %s | SQL roles: %s" % (
        res["workspace_role"], ", ".join(res["item_permissions"]) or "none", ", ".join(res["sql_roles"]) or "none"))
    print("  CONTROL on %s: %s" % (WAREHOUSE, "yes" if res["control"] else "no"))
    for t, r in res["rls"].items():
        if r["select"]:
            print("  RLS  %-18s sees %d of %d rows  (%s)" % (t, r["rows_visible"], r["rows_total"], ", ".join(r["stores"]) or "no mapped stores"))
        else:
            print("  OLS  %-18s SELECT blocked: %s" % (t, r["reason"]))
    c = res["customer_table"]
    if not c["select"]:
        print("  OLS  dbo.dim_customer_protected SELECT blocked: %s" % c["reason"])
    else:
        print("  dbo.dim_customer_protected (UNMASK: %s):" % ("yes" if c["unmask"] else "no"))
        for col, v in c["columns"].items():
            print("       %-15s %s" % (col, v))
    s = res["summary_view"]
    print("  dbo.vw_customer_loyalty_summary: %s" % ("SELECT allowed" if s["select"] else "blocked: " + s["reason"]))


def main():
    ap = argparse.ArgumentParser(description="Northwind Fabric governance policy simulator")
    ap.add_argument("--persona", choices=[p["id"] for p in PERSONAS])
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    personas = [p for p in PERSONAS if not a.persona or p["id"] == a.persona]
    results = [evaluate(p) for p in personas]
    gov = {
        "label_inheritance": label_inheritance(),
        "downstream_manual": downstream_change("General", True, "Confidential"),
        "downstream_less_restrictive": downstream_change("Highly Confidential", False, "Confidential"),
        "endorsement": [
            {"badge": b, "who": w, "items": i, "meaning": m} for b, w, i, m in ENDORSEMENT],
        "endorsement_checks": {
            "contributor_promotes": can_endorse("Promoted", True, False),
            "viewer_promotes": can_endorse("Promoted", False, False),
            "contributor_certifies": can_endorse("Certified", True, False),
            "reviewer_certifies": can_endorse("Certified", True, True),
            "reviewer_master_data_on_report": can_endorse("Master data", True, True, item_contains_data=False),
            "reviewer_master_data_on_lakehouse": can_endorse("Master data", True, True, item_contains_data=True),
        },
    }
    if a.json:
        print(json.dumps({"workspace": WORKSPACE, "warehouse": WAREHOUSE, "personas": results, "governance": gov}, indent=2))
        return 0
    print("Northwind Trail Outfitters: governance policy simulator")
    print("Workspace %s | Warehouse %s" % (WORKSPACE, WAREHOUSE))
    for r in results:
        print_persona(r)
    if not a.persona:
        print("=" * 78)
        print("Sensitivity label inheritance")
        for x in gov["label_inheritance"]:
            print("  %-62s %-20s %s" % (x["item"], x["label"], x["how"]))
        print("  downstream to a manually labeled General report, parent becomes Confidential: %s (%s)" % gov["downstream_manual"])
        print("  downstream to a Highly Confidential report, parent becomes Confidential: %s (%s)" % gov["downstream_less_restrictive"])
        print("-" * 78)
        print("Item endorsement")
        for e in gov["endorsement"]:
            print("  %-12s who: %-62s %s" % (e["badge"], e["who"], e["items"]))
        for k, (ok, why) in gov["endorsement_checks"].items():
            print("  check %-38s %s (%s)" % (k, "ALLOWED" if ok else "NOT ALLOWED", why))
    print("=" * 78)
    print("Exam reminder: RLS filters every user, including dbo. DDM is bypassed by CONTROL (Admin, Member, Contributor).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
