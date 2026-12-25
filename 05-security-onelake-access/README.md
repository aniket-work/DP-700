# Episode 05 — Security and Governance Part 1: Workspace, Item and OneLake Security

Hands-on lab for **DP-700 (Microsoft Certified: Fabric Data Engineer Associate)** covering **Implement and manage an analytics solution -> Configure security and governance (Part 1)**:

- Workspace-level access controls (**Admin**, **Member**, **Contributor**, **Viewer**)
- Item-level permissions (**Read**, **ReadData**, **ReadAll**, **Write**, **Reshare**, **Build**)
- **OneLake security** (Grant roles, `Read` vs `ReadWrite`, `All data` vs `Selected data`, `DefaultReader` trap, RLS/CLS inside `Read` roles, folder/file-level access, SQL analytics endpoint identity modes)
- Workspace-level network & identity concepts (**Inbound Private Links**, **Outbound Access Protection**, **Managed Private Endpoints**, **Data Connection Rules**, **Workspace Identity**)

## Scenario: Northwind Trail Outfitters

All labs run inside a single lab workspace (`test-lab`) with:
- Lakehouse: `lh_northwind_bronze` (tables: `orders`, `stores`, `products`, `customers_pii`; folders: `Files/raw_orders`, `Files/partner_feeds`, `Files/hr_payroll`)
- Warehouse: `wh_northwind_analytics` (views and curated tables for BI)

Fictional personas used in the permission model:
| Persona | Role at Northwind | Target Access |
|---|---|---|
| `carlos_vega` | Platform Admin | Workspace **Admin** (full control, manages workspace settings & OneLake security) |
| `priya_nair` | Data Engineer | Workspace **Contributor** (builds notebooks, pipelines, Lakehouse & Warehouse items; bypasses OneLake security) |
| `liam_chen` | Regional Store Analyst | Workspace **Viewer** (or item `Read`) + OneLake role `StoreAnalystsRead` (only `Tables/orders`, `Tables/stores`, `Tables/products`; no `customers_pii`, no `Files/hr_payroll`) |
| `maya_patel` | External Retail Auditor | No workspace role; item-level **Read** only + OneLake role `ExternalAuditorsFiles` (only `Files/partner_feeds` and `Tables/orders` with RLS/CLS) |

## Folder Contents

- `README.md` — Lab guide and step-by-step instructions
- `cheat_sheet.md` — DP-700 exam quick-reference tables and rules
- `practice_questions.md` — 8 exam-style multiple-choice questions with full explanations
- `policies/onelake_security_roles.json` — Declarative OneLake security role definitions (validated against Microsoft Fabric naming and RLS/CLS rules)
- `scripts/permission_evaluator.py` — Local Python simulator evaluating effective access across Workspace Role, Item Permission, `DefaultReader`, and OneLake Security roles
- `sql/01_verify_warehouse_item_permissions.sql` — T-SQL queries for `wh_northwind_analytics` and the Lakehouse SQL analytics endpoint
- `pyspark/02_verify_onelake_folder_table_access.py` — PySpark verification script for `lh_northwind_bronze` tables and folders
- `verify.py` — Automated local verification suite

## Quick Start (Local Verification)

```bash
python3 scripts/permission_evaluator.py
python3 verify.py
```
