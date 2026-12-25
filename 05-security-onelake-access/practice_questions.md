# DP-700 Practice Questions — Workspace, Item & OneLake Security

### Question 1
Northwind Trail Outfitters wants `liam_chen` (a regional store analyst) to read only `Tables/orders` and `Tables/stores` in `lh_northwind_bronze` using Spark, and never see `Tables/customers_pii` or `Files/hr_payroll`. Liam is currently a **Contributor** in `test-lab`. You create a OneLake security role `StoreAnalystsRead` scoped only to `Tables/orders` and `Tables/stores` and add Liam to it. When Liam runs a Spark notebook, he can still read `Files/hr_payroll`. Why?

- A. OneLake security does not apply to `Files/` folders.
- B. Workspace **Contributor** bypasses OneLake security.
- C. `StoreAnalystsRead` requires `ReadWrite` permission to restrict folders.
- D. Spark does not enforce OneLake security.

**Answer: B.** Workspace Admin, Member, and Contributor roles have full access to OneLake data and bypass OneLake security. To enforce OneLake security on Liam, change his workspace role to **Viewer** (or remove him from the workspace and grant item-level `Read` without `ReadAll`), ensure he is not in `DefaultReader`, and assign him to `StoreAnalystsRead`.

---

### Question 2
You share `wh_northwind_analytics` with `maya_patel` (an external auditor) using the Share dialog and leave all optional permission checkboxes unchecked. Maya connects to the SQL connection string successfully, but receives a permission error when running `SELECT * FROM dbo.v_store_sales`. What is the cause?

- A. Unchecked sharing grants only **Read** (`CONNECT` permission), not `ReadData` or `SELECT`.
- B. External users require Workspace **Member** to query a Warehouse.
- C. Views require `ReadAll` permission in a Fabric Warehouse.
- D. Dynamic Data Masking blocks `SELECT` statements.

**Answer: A.** Sharing a Warehouse with no extra checkboxes grants only `Read` (equivalent to SQL `CONNECT`). To query specific views only, keep `Read` and run `GRANT SELECT ON dbo.v_store_sales TO [maya_patel]` in T-SQL; or grant `ReadData` if she should read all SQL objects.

---

### Question 3
Which combination of OneLake security role settings is **invalid** in Microsoft Fabric?

- A. Role name `StoreAnalystsRead`, permission `Read`, scope `Selected data`, with Row-Level Security on `Tables/orders`.
- B. Role name `PartnerIngestWrite`, permission `ReadWrite`, scope `Selected data` (`Files/partner_feeds`), with Column-Level Security on `Tables/orders`.
- C. Role name `AuditorFiles01`, permission `Read`, scope `Selected data` (`Files/partner_feeds`).
- D. Role name `AllDataReader`, permission `Read`, scope `All data`.

**Answer: B.** Row-level security (RLS) and column-level security (CLS) inside OneLake security are available **only** on roles that grant `Read` permission. They are unavailable on `ReadWrite` roles.

---

### Question 4
A data engineer enables **OneLake security** on `lh_northwind_bronze` and creates `StoreAnalystsRead` for `Tables/orders`. A user with item-level `Read` and `ReadAll` permissions (not in `StoreAnalystsRead`) can still read `Tables/customers_pii`. What should you do?

- A. Create a `DenyCustomersPii` role in OneLake security.
- B. Remove the user's `ReadAll` permission or remove them from the built-in `DefaultReader` role, and assign them only to `StoreAnalystsRead`.
- C. Switch the user to Workspace Contributor.
- D. Grant `Build` permission on the default semantic model.

**Answer: B.** OneLake security supports only **Grant** roles (no Deny roles). The built-in `DefaultReader` role grants `Read` on all data to users with `ReadAll`. Removing `ReadAll` / updating `DefaultReader` ensures only explicit OneLake roles grant access.

---

### Question 5
You want SQL queries executed against the Lakehouse **SQL analytics endpoint** to automatically enforce the calling user's OneLake security roles (including folder/table scopes and OneLake RLS/CLS). Which SQL analytics endpoint access mode must be configured?

- A. Delegated identity mode
- B. User's identity mode
- C. Anonymous read mode
- D. Service principal fallback mode

**Answer: B.** **User's identity mode** evaluates OneLake security roles using the calling user's identity. Delegated identity mode accesses OneLake under the item or workspace owner's identity and falls back to T-SQL permissions.

---

### Question 6
Northwind enables **Workspace Outbound Access Protection** on a production Fabric workspace. Immediately, both a Spark notebook reading an external ADLS Gen2 account and a Data Factory pipeline reading an Azure SQL Database fail. Which two mechanisms allow controlled outbound exceptions?

- A. Managed Private Endpoints (for Spark/OneLake) and Data Connection Rules (for Data Factory/Mirroring).
- B. Sensitivity Labels and Endorsement.
- C. Workspace Viewer role and `ReadData`.
- D. Git Integration and Deployment Rules.

**Answer: A.** Outbound access protection blocks all outbound traffic by default. Exceptions use **Managed Private Endpoints** for Data Engineering / OneLake workloads and **Data Connection Rules** for Data Factory / Mirroring workloads.

---

### Question 7
Which Workspace role is the **minimum** role required to add a new **Contributor** to a workspace without being able to delete the workspace or add new Admins?

- A. Viewer
- B. Contributor
- C. Member
- D. Admin

**Answer: C.** **Member** can add Members, Contributors, and Viewers and publish workspace apps, while only **Admin** can add/remove Admins, update/delete the workspace, or manage capacity assignment.

---

### Question 8
Which feature provides an automatically managed Microsoft Entra service principal scoped to a Fabric workspace so OneLake shortcuts and pipelines can authenticate to Azure storage without storing client secrets?

- A. Workspace Identity
- B. DefaultReader role
- C. Reshare permission
- D. Deployment Pipeline rule

**Answer: A.** **Workspace Identity** creates an Entra service principal tied to the workspace for secret-free authentication to supported Azure services.
