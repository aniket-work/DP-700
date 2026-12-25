# Episode 06: Security and Governance Part 2: RLS, CLS, OLS, Dynamic Data Masking, Labels, Endorsement and Audit Logs

Hands-on lab for **DP-700 (Microsoft Certified: Fabric Data Engineer Associate)**, domain **Implement and manage an analytics solution**, skill area **Configure security and governance (Part 2)**:

- Implement **row-level, column-level and object-level** access controls in the Warehouse and SQL analytics endpoint
- Implement **dynamic data masking**
- Apply **sensitivity labels** to items
- **Endorse** items (Promoted, Certified, Master data)
- Implement and use Microsoft Fabric **audit logs**

Episode 05 covered workspace roles, item permissions and OneLake security. This episode goes inside the SQL engine and then up to tenant governance.

## Scenario: Northwind Trail Outfitters

All labs run in the lab workspace `test-lab`:

- Warehouse: `wh_northwind_analytics` (tables `dbo.dim_store`, `dbo.dim_product`, `dbo.fact_sales` from Episode 04)
- Lakehouse: `lh_northwind_bronze`

| Persona | Role at Northwind | Access path | What they should see |
|---|---|---|---|
| Priya Nair | Data Engineer | Workspace **Contributor** (CONTROL on the Warehouse) | Unmasked customer data, but RLS still filters her rows unless she is mapped |
| Liam Chen | West Region Store Manager | Workspace **Viewer**, item **Read**, SQL role `nw_store_analysts` | Only West stores and West sales; only `customer_key`, `loyalty_tier`, `home_region` |
| Sofia Martin | Marketing Analyst | Item share **Read** + **ReadData**, SQL role `nw_marketing_readers` | All customer rows, contact details **masked** |
| Maya Patel | External Retail Auditor | Item share **Read**, SQL role `nw_external_auditors` | Only `dbo.vw_customer_loyalty_summary`; **DENY** on the customer table |

## Exam objectives and rules to remember

1. **RLS** is built with `CREATE SECURITY POLICY` and a predicate written as an inline table-valued function `WITH SCHEMABINDING`. Fabric supports **FILTER** predicates. `WITH (STATE = ON)` turns the policy on.
2. **RLS applies to every user, including `dbo`.** Microsoft Learn states that if workspace Admin, Member or Contributor users must see all rows, the security policy itself has to allow it (for example with a mapping row).
3. **CLS**: `GRANT SELECT ON dbo.table (col1, col2) TO [principal];` A query that touches another column fails. `DENY SELECT` on a column overrides a GRANT.
4. **OLS**: `GRANT`, `REVOKE` and `DENY` on tables, views and schemas, for example `GRANT SELECT ON SCHEMA::dbo TO [role];` and `DENY SELECT ON OBJECT::dbo.table TO [role];`. **DENY overrides GRANT.**
5. **DDM**: `MASKED WITH (FUNCTION = 'default()')`, `'email()'`, `'partial(prefix,"padding",suffix)'`, `'random(start, end)'`. `GRANT UNMASK` lets a user read original values; `DENY UNMASK` blocks it.
6. **DDM is not encryption.** The stored data is unchanged, and a user who can query can infer masked values with `WHERE` clauses. Combine DDM with CLS and RLS.
7. **Workspace Admin, Member and Contributor have CONTROL** on every Warehouse. CONTROL includes UNMASK, so they see **unmasked** data, and they are not restricted by object or column grants. Granular SQL security is aimed at **Viewers** and users who were shared an item with **Read** or **ReadData**. RLS is the exception in point 2.
8. **Sensitivity labels** (Microsoft Purview Information Protection) classify items. New items inherit the label of the item they are created from, downstream inheritance never overwrites a manual label or a more restrictive label, and supported exports keep the label. **Default label** policies label new items automatically; **mandatory label** policies stop users saving unlabeled items (fully supported for Power BI items).
9. **Endorsement**: **Promoted** (any user with write permission on the item), **Certified** (only reviewers authorized by a Fabric admin), **Master data** (authorized reviewers; only items that contain data).
10. **Audit**: Microsoft Purview Audit log, the Admin monitoring workspace (Govern report), and the Activity Events REST API `GetActivityEvents`, which returns the last **28 days**, one UTC day per request. Purview Audit keeps **180 days** by default, and one year for E5 licensed users under the default Audit (Premium) policy.

## Folder contents

- `README.md`: this guide
- `sql/01_rls_northwind_warehouse.sql`: `sec` schema, `sec.store_manager_access`, `sec.fn_rls_store_filter`, `sec.StoreRegionPolicy`, verification and cleanup
- `sql/02_cls_ols_ddm_northwind.sql`: `dbo.dim_customer_protected` with masks, CLS, OLS, UNMASK, verification and cleanup
- `scripts/governance_policy_simulator.py`: offline simulator for RLS, CLS, OLS, DDM, the CONTROL gate, label inheritance and endorsement
- `scripts/audit_log_analyzer.py`: offline analyzer for sample Fabric activity events
- `data/sample_activity_events_test_lab.json`: synthetic activity events for `test-lab`
- `verify.py`: automated local checks

## Lab steps

### Step 1: Row-level security
1. Open `wh_northwind_analytics` in `test-lab` and start a new SQL query.
2. Run `sql/01_rls_northwind_warehouse.sql` section by section.
3. The mapping table gives Liam the West stores (1 and 2), Aisha the East stores (4 and 5), and Dana at head office every store (`store_key = 0`).
4. Because the signed-in account is a workspace Admin and is not in the mapping table, the query right after `STATE = ON` returns **0 rows**. This proves RLS filters admins too.
5. Preview each persona with session context:
   ```sql
   EXEC sys.sp_set_session_context @key = N'nw_persona', @value = 'liam_west_manager';
   SELECT store_key, store_name, region FROM dbo.dim_store ORDER BY store_key;
   ```
   Real users are matched by `USER_NAME()` against `login_name`. The session context only lets one signed-in account preview each persona.
6. `ALTER SECURITY POLICY sec.StoreRegionPolicy WITH (STATE = OFF);` shows all rows again. Turn it back on afterwards.

### Step 2: Column-level security, object-level security and masking
1. Run `sql/02_cls_ols_ddm_northwind.sql`.
2. `dbo.dim_customer_protected` masks `full_name` with `partial(1,"XXXX",1)`, `email` with `email()`, `phone` with `partial(0,"XXXXXX",4)`, `birth_date` with `default()`, and `loyalty_points` with `random(1, 500)`.
3. `sys.masked_columns` lists the masks.
4. The Admin account sees real values because CONTROL includes UNMASK. A Viewer without UNMASK would see `nXXX@XXXX.com`, `XXXXXX0142` and `1900-01-01`.
5. Review the permissions of the four custom SQL roles in `sys.database_permissions`.

### Step 3: Sensitivity labels and endorsement (item settings)
1. Open the settings of `wh_northwind_analytics` and find the **Sensitivity label** section. A label can also be set from the sensitivity indication in the item header.
2. In the same settings page, find **Endorsement** and note which badges your account can apply.

### Step 4: Offline simulators
```bash
python3 scripts/governance_policy_simulator.py
python3 scripts/audit_log_analyzer.py
python3 verify.py
```

## Cleanup

Both SQL files end with a commented cleanup block. Run it to remove the policy, function, mapping table, protected table, view and roles.
