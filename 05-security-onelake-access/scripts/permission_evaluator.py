#!/usr/bin/env python3
"""Northwind Trail Outfitters — Fabric Effective Access & OneLake Security Simulator.

Demonstrates how Microsoft Fabric evaluates the three access layers:
  1. Workspace Role (Admin, Member, Contributor bypass OneLake security; Viewer does not)
  2. Item Permissions (Read, ReadData, ReadAll, Build, Reshare, Write)
  3. OneLake Security Grant Roles (SelectedData / AllData, DefaultReader trap, RLS/CLS)
"""
import json
import os
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set

BYPASS_ROLES = {"Admin", "Member", "Contributor"}
ALL_PATHS = [
    "Tables/orders",
    "Tables/stores",
    "Tables/products",
    "Tables/customers_pii",
    "Files/raw_orders",
    "Files/partner_feeds",
    "Files/hr_payroll",
]


@dataclass
class UserContext:
    user_id: str
    display_role: str
    workspace_role: Optional[str]  # Admin | Member | Contributor | Viewer | None
    item_permissions: Set[str] = field(default_factory=set)  # Read, ReadData, ReadAll, Build, Reshare, Write


def validate_policy(policy: dict) -> List[str]:
    """Validate OneLake security role rules per Microsoft Fabric documentation."""
    errors: List[str] = []
    seen: Set[str] = set()
    for role in policy.get("roles", []):
        name = role["name"]
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]{0,127}", name):
            errors.append(f"Invalid OneLake role name '{name}': must start with a letter, alphanumeric only, <=128 chars.")
        low = name.lower()
        if low in seen:
            errors.append(f"Duplicate role name (case-insensitive): '{name}'")
        seen.add(low)
        if role.get("type") != "Grant":
            errors.append(f"Role '{name}' must have type 'Grant' (OneLake security has no Deny roles).")
        perm = role.get("permission")
        if perm not in {"Read", "ReadWrite"}:
            errors.append(f"Role '{name}' has unsupported permission '{perm}'.")
        if perm == "ReadWrite" and (role.get("rls") or role.get("cls")):
            errors.append(f"Role '{name}' grants ReadWrite and cannot configure RLS or CLS.")
    return errors


def evaluate_access(user: UserContext, policy: dict) -> Dict[str, object]:
    """Evaluate effective OneLake and SQL Analytics Endpoint access for a user."""
    if user.workspace_role in BYPASS_ROLES:
        return {
            "user": user.user_id,
            "bypasses_onelake_security": True,
            "onelake_readable_paths": list(ALL_PATHS),
            "sql_endpoint_access": "Full SQL read/write (Workspace role)",
            "applied_roles": [f"Workspace:{user.workspace_role}"],
            "rls_applied": False,
        }

    readable: Set[str] = set()
    applied_roles: List[str] = []
    rls_rules: Dict[str, str] = {}

    # Check DefaultReader trap
    default_reader = policy.get("default_reader_policy", {})
    if default_reader.get("virtual_membership_from_read_all", True) and "ReadAll" in user.item_permissions:
        readable.update(ALL_PATHS)
        applied_roles.append("DefaultReader(via ReadAll)")

    # Evaluate explicit OneLake Grant roles (requires Viewer or item Read)
    has_item_entry = user.workspace_role == "Viewer" or "Read" in user.item_permissions
    if has_item_entry:
        for role in policy.get("roles", []):
            if user.user_id in role.get("members", []):
                applied_roles.append(f"OneLake:{role['name']}({role['permission']})")
                if role["scope"] == "AllData":
                    readable.update(ALL_PATHS)
                else:
                    readable.update(role.get("paths", []))
                for tbl, pred in role.get("rls", {}).items():
                    rls_rules[tbl] = pred

    # SQL analytics endpoint access depends on identity mode
    sql_mode = policy.get("sql_analytics_endpoint_mode", "UsersIdentity")
    if sql_mode == "UsersIdentity":
        sql_tables = sorted(p for p in readable if p.startswith("Tables/"))
        sql_access = f"UsersIdentity -> {sql_tables}" if sql_tables else "CONNECT only / no readable tables"
    else:
        if user.workspace_role == "Viewer" or "ReadData" in user.item_permissions:
            sql_access = "DelegatedIdentity -> All SQL tables (T-SQL governed)"
        elif "Read" in user.item_permissions:
            sql_access = "DelegatedIdentity -> CONNECT only (needs T-SQL GRANT SELECT)"
        else:
            sql_access = "Denied"

    return {
        "user": user.user_id,
        "bypasses_onelake_security": False,
        "onelake_readable_paths": sorted(readable),
        "sql_endpoint_access": sql_access,
        "applied_roles": applied_roles,
        "rls_applied": bool(rls_rules),
        "rls_rules": rls_rules,
    }


def main() -> None:
    policy_path = os.path.join(os.path.dirname(__file__), "..", "policies", "onelake_security_roles.json")
    with open(policy_path, encoding="utf-8") as f:
        policy = json.load(f)

    errs = validate_policy(policy)
    assert not errs, f"Policy validation failed: {errs}"

    personas = [
        UserContext("carlos_vega", "Platform Admin", "Admin"),
        UserContext("priya_nair", "Data Engineer", "Contributor"),
        UserContext("liam_chen", "Regional Store Analyst", "Viewer", {"Read"}),
        UserContext("maya_patel", "External Retail Auditor", None, {"Read"}),
    ]

    print("=== Northwind Trail Outfitters: Effective Access Matrix (Least-Privilege) ===")
    for p in personas:
        res = evaluate_access(p, policy)
        print(f"\n[{p.user_id}] ({p.display_role}) | WS={p.workspace_role} | Item={sorted(p.item_permissions)}")
        print(f"  Bypasses OneLake Security : {res['bypasses_onelake_security']}")
        print(f"  Applied Roles             : {res['applied_roles']}")
        print(f"  OneLake Readable Paths    : {res['onelake_readable_paths']}")
        print(f"  SQL Analytics Endpoint    : {res['sql_endpoint_access']}")
        if res["rls_applied"]:
            print(f"  OneLake RLS Predicates    : {res['rls_rules']}")

    # Demonstrate the DefaultReader + ReadAll trap
    trap_policy = json.loads(json.dumps(policy))
    trap_policy["default_reader_policy"]["virtual_membership_from_read_all"] = True
    liam_with_readall = UserContext("liam_chen", "Regional Store Analyst (ReadAll Trap)", "Viewer", {"Read", "ReadAll"})
    trap_res = evaluate_access(liam_with_readall, trap_policy)
    print("\n=== EXAM TRAP DEMO: Liam with ReadAll + active DefaultReader ===")
    print(f"  Applied Roles          : {trap_res['applied_roles']}")
    print(f"  Exposed Sensitive Data : {'Files/hr_payroll' in trap_res['onelake_readable_paths'] and 'Tables/customers_pii' in trap_res['onelake_readable_paths']}")


if __name__ == "__main__":
    main()
