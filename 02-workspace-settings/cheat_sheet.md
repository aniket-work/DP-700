# DP-700 Episode 02 Cheat Sheet: Workspace Settings

Skills measured as of October 19, 2026, Domain 1: *Configure Spark workspace settings, Configure domain workspace settings, Configure OneLake workspace settings, Configure Apache Airflow workspace settings.*

## 1. Spark workspace settings

Changing Spark settings needs the **workspace Admin** role.

| Setting | Key facts |
|---|---|
| Starter Pool | Created automatically with the workspace, Medium nodes, pre-warmed (best effort), fast session start. Autoscale and dynamic executor allocation are on by default. Max nodes depend on the capacity SKU |
| Custom Spark pool | Choose node size (single node clusters supported), autoscale and dynamic allocation. Needs *Customized workspace pools* enabled at capacity level (on by default). Switching the default pool to a custom pool can mean about 3 minutes session start |
| Custom live pools | Pre-warmed custom pools with an active window, about 5 second starts, libraries preinstalled in Full mode (preview for Runtime 2.0) |
| Customize compute configurations for items | When off, the default pool and its compute settings apply to all Environments in the workspace |
| Runtime | New workspaces use **Runtime 2.0** (Spark 4.1, Python 3.13, Delta Lake 4.2). Runtime 1.3 (Spark 3.5, Python 3.11, Delta Lake 3.2) remains for compatibility. Set in Spark settings > Environment tab. Applies from the next session |
| Default Environment | Spark settings > Environment tab > **Set default environment**. Notebooks using *Workspace default* inherit its compute and libraries. Only workspace admins can edit the default Environment |
| Jobs | Optimistic job admission on by default; *Reserve maximum cores for active Spark jobs* turns it off. Interactive session timeout default 20 minutes. *Set maximum job lifetime* stops runaway user submitted jobs |
| High concurrency | Notebooks or pipeline activities share one Spark session. Requirements: same user, same default Lakehouse, same Spark compute settings. Default up to 5 notebooks per session; `spark.highConcurrency.max` (2 to 50) in an Environment. Only the initiating item is billed |
| Autologging | Automatically logs ML model parameters, metrics and outputs |

### Decision table: which Spark compute?

| Requirement | Choose |
|---|---|
| Quick start, general notebooks, no special sizing | Starter Pool |
| Specific node size, larger or smaller nodes, control over autoscale | Custom Spark pool |
| Predictable start of about 5 seconds for scheduled jobs | Custom live pool |
| Same libraries and Spark properties for many notebooks | Environment (optionally as workspace default) |
| Many notebooks by one user, same Lakehouse, less startup time and cost | High concurrency mode |
| Stop runaway jobs | Set maximum job lifetime |

## 2. OneLake workspace settings

| Setting | Key facts |
|---|---|
| OneLake diagnostics | Workspace settings > OneLake > **Add diagnostic events to a lakehouse**. Streams JSON access events into a Lakehouse in the **same capacity**. Up to one hour before events arrive. Captures UI, API, pipeline and engine access, and cross-workspace shortcuts (logged in the source workspace) |
| Immutable diagnostic logs | Write once, read many retention; cannot be changed once applied; set on the workspace that holds the diagnostics Lakehouse |
| Retention | Clean up with a scheduled notebook or pipeline over `Files/DiagnosticLogs/...` |
| Shortcut cache | Workspace settings > OneLake > cache toggle and retention period **1 to 28 days**, reset on each access. Supports GCS, S3, S3 compatible and on-premises gateway shortcuts. Files larger than 1 GB are not cached. **Reset cache** clears it |
| OneLake security | Item level roles grant folder, table, column or row level access enforced across engines (covered in Episode 05) |
| Azure Storage Explorer | Version 1.29.0 or later; connect as ADLS Gen2 container or directory with `https://onelake.dfs.fabric.microsoft.com/{workspace}/{item.itemType}/` |
| OneLake file explorer | Windows app that shows OneLake in Windows File Explorer; drag and drop upload; syncs placeholders, double-click to download |

## 3. Domain workspace settings

| Concept | Key facts |
|---|---|
| Domain | Logical grouping of workspaces by business area (data mesh). Helps discovery in the OneLake catalog. **Does not change access or visibility** |
| Subdomain | Up to 100 per domain; managed by the parent domain's admins |
| Fabric admin | Creates and deletes domains, names them, assigns domain admins |
| Domain admin | Edits description and image, sets contributors, assigns workspaces; cannot rename or delete the domain or add domain admins |
| Domain contributor | Workspace admin allowed to assign **their own workspaces** to the domain from the workspace settings |
| Assign workspaces | By workspace name, by workspace admin, or by capacity |
| Default domain | For listed users or groups: their unassigned workspaces and new workspaces are assigned automatically. Existing assignments are preserved |
| Delegated settings | Tenant settings that domain admins may override, for example a domain level default sensitivity label |
| Override tenant setting | *Allow tenant and domain admins to override workspace assignments* (preview), enabled by default |

## 4. Apache Airflow workspace settings

Workspace settings > Data Factory > **Apache Airflow Runtime Settings**.

| Property | Starter Pool (default) | Custom pool |
|---|---|---|
| Size | Large compute node | Small or Large, extra nodes, autoscale |
| Startup | Instantaneous | Starts in stopped stage |
| Uptime | Shuts down after 20 minutes of inactivity | Always on until manually paused |
| Suggested for | Development | Production |

- Extra nodes let the pool run more DAGs at once; each extra node adds capacity for three more workers.
- Supported versions: Apache Airflow 2.10.5, Python 3.12. The Airflow version of an existing job cannot be changed; create a new job instead.
- Requirements: public packages, or private packages uploaded to `plugins/libs` or referenced from a Git repository. Restart the job after changing requirements.
- DAG storage: Fabric managed storage, or **Git sync** (Settings > File Storage > Git-sync) with GitHub, Azure DevOps, GitLab or Bitbucket. Only the `dags` and `plugins` folders are synchronized; the built-in editor is disabled with Git sync.
- Private networks and virtual networks are not supported for Apache Airflow jobs.

## Common traps

1. Thinking a domain assignment grants or restricts access. It does not.
2. Expecting a runtime change to affect a running session. It applies from the next session.
3. Expecting high concurrency to share sessions across different users. Sharing stays within one user.
4. Mixing up Spark pools and Airflow pools. The Spark Starter Pool is pre-warmed for fast session starts; the Airflow Starter Pool shuts down after 20 minutes of inactivity, while an Airflow custom pool stays on until paused.
5. Choosing the Airflow Starter Pool for always-on production scheduling when a custom pool is the suggested production choice.
