# DP-700 Exam Cheat Sheet — Workspace, Item & OneLake Security

## 1. Workspace Roles (Coarsest Layer)

| Capability | Admin | Member | Contributor | Viewer |
|---|:---:|:---:|:---:|:---:|
| Update / delete workspace, assign capacity, add/remove Admins | Yes | No | No | No |
| Add Members, Contributors, Viewers; publish/update Workspace App | Yes | Yes | No | No |
| Configure Git integration & workspace settings | Yes | No* | No | No |
| Create, edit, delete, run Lakehouses, Warehouses, Pipelines, Notebooks | Yes | Yes | Yes | No |
| Share items (Reshare) | Yes | Yes | Only if granted Reshare | No |
| Query Warehouse / SQL analytics endpoint (read SQL data) | Yes | Yes | Yes | Yes |
| Read raw OneLake files via Spark / OneLake APIs | Yes | Yes | Yes | **No** (needs `ReadAll` or OneLake role) |
| **Bypasses OneLake security?** | **Yes** | **Yes** | **Yes** | **No** |

*Exam tip: Workspace Admins configure Git integration and workspace settings. Contributors can build and run items, but cannot manage workspace membership or workspace apps.*

## 2. Item-Level Permissions (Share / Manage Permissions)

| Permission | What It Grants | Key Exam Distinction |
|---|---|---|
| **Read** (default when sharing with no boxes checked) | Connect to the item / SQL analytics endpoint (`CONNECT` only) | Alone, `Read` does **not** let a user query Warehouse tables! Requires `ReadData` or T-SQL `GRANT SELECT`. |
| **ReadData** | Query tables and views through the **SQL analytics endpoint** or **Warehouse** | Equivalent to `db_datareader` on SQL endpoint. Does **not** grant Spark or raw OneLake file access. |
| **ReadAll** | Read **all** raw OneLake files and Delta tables via Spark, OneLake APIs, shortcuts | Automatically maps to OneLake `DefaultReader`! Remove `ReadAll` / edit `DefaultReader` to enforce granular OneLake security. |
| **Build** | Create Power BI reports / semantic models on top of the default semantic model | Needed for self-service BI creators. |
| **Reshare** | Share the item with other users | Not granted to Contributors by default. |
| **Write** | Edit item metadata / write data | Required (or Reshare) to manage OneLake security roles. |

## 3. OneLake Security (Folder, File & Table Layer)

- **Role type**: Only **Grant** roles exist (additive least-privilege; no Deny roles).
- **Role naming rules**: Alphanumeric only, starts with a letter, case-insensitive unique, max 128 characters (no spaces, hyphens, or underscores in OneLake UI role names).
- **Permissions**: `Read` or `ReadWrite`.
  - **RLS and CLS inside OneLake security** are supported **only on `Read` roles**, never on `ReadWrite` roles.
- **Scope**: `All data` (includes future folders/tables) or `Selected data` (specific `Tables/` and `Files/` paths).
- **`DefaultReader` trap**: Built-in role granting `Read` on all data to anyone with `ReadAll`. If you leave a user in `DefaultReader` (or give them Workspace Contributor), your granular OneLake role has zero restrictive effect!
- **SQL Analytics Endpoint Identity Modes**:
  - **User's identity mode**: Evaluates the calling user's OneLake security roles directly on SQL queries.
  - **Delegated identity mode**: Runs under the item or workspace owner's identity and relies on T-SQL permissions instead of OneLake roles.

## 4. Workspace Network & Identity Concepts (Conceptual Exam Scope)

- **Inbound access protection**: Tenant-level or workspace-level **Private Links** restrict incoming traffic to private VNets.
- **Outbound access protection**: When enabled on a workspace, **all outbound connections are blocked by default**. Admins create exceptions with:
  1. **Managed Private Endpoints** — for Data Engineering (Spark) and OneLake workloads (including cross-workspace Private Link).
  2. **Data Connection Rules** — allow/block specific connectors for Data Factory pipelines, mirrored databases, and mirrored catalogs.
- **Workspace Identity**: An automatically managed Microsoft Entra service principal tied to a workspace, used to authenticate cleanly to Azure resources (ADLS Gen2 shortcuts, pipelines, Key Vault) without storing client secrets.
