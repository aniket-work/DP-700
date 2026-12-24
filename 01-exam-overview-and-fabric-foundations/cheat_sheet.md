# DP-700 Foundations Cheat Sheet (Episode 01)

Exam: DP-700, Implementing Data Engineering Solutions Using Microsoft Fabric.
Skills measured as of October 19, 2026. Passing score: 700 (scaled). Time: 100 minutes.

## 1. Exam domains

| Domain | Weight |
|---|---|
| Implement and manage an analytics solution | 30 to 35% |
| Ingest and transform data | 30 to 35% |
| Monitor and optimize an analytics solution | 30 to 35% |

## 2. OneLake vs Azure Data Lake Storage Gen2

| | OneLake | Azure Data Lake Storage Gen2 |
|---|---|---|
| What it is | The single, tenant-wide, logical data lake built into Microsoft Fabric | A general purpose Azure storage account with a hierarchical namespace |
| Provisioning | Created automatically with the Fabric tenant; no storage account to create | You create and manage storage accounts |
| Organization | Tenant > workspace > item (Lakehouse, Warehouse, Eventhouse...) > Files and Tables | Storage account > container > folders and files |
| Table format | Delta Parquet by default for Lakehouse and Warehouse tables | Any format you write |
| Access | OneLake file APIs are compatible with ADLS Gen2 APIs and tools; OneLake shortcuts can point to ADLS Gen2, Amazon S3, Google Cloud Storage and Dataverse | ADLS Gen2 APIs, SDKs |
| Copies of data | Designed so every engine works on one copy of the data | Often copied or moved between systems |

Exam tip: OneLake is built on ADLS Gen2, so tools that use ADLS Gen2 APIs can usually work with OneLake.

## 3. Capacities, F SKUs, bursting and smoothing

| Concept | Remember |
|---|---|
| Capacity | A pool of compute (capacity units) shared by the workspaces assigned to it |
| F SKU | Fabric capacity sizes such as F2, F4, F8, up to F2048; larger SKU means more capacity units |
| Bursting | A job can temporarily use more compute than the SKU base, so it finishes faster |
| Smoothing | Capacity usage is averaged over time: interactive jobs over minutes, background jobs over 24 hours |
| Throttling | If smoothed usage stays above the limit, Fabric delays or rejects new work |

Exam tip: bursting makes jobs faster; smoothing protects the capacity from short spikes; throttling starts only when usage stays high after smoothing.

## 4. Choosing a data store

| Store | Best for | Main language | Writes | Exam clue words |
|---|---|---|---|---|
| Lakehouse | Big data engineering, semi-structured and unstructured files, Spark workloads, medallion layers | PySpark, Spark SQL; T-SQL read only through the SQL analytics endpoint | Spark, notebooks, pipelines, Dataflows | "PySpark", "files", "bronze, silver, gold" |
| Warehouse | Relational modeling, star schemas, full T-SQL development, multi-table transactions | T-SQL (read and write) | T-SQL DDL and DML | "T-SQL developers", "stored procedures", "dimensional model" |
| Eventhouse | Real-time, streaming, time series and log data | KQL (also T-SQL subset for queries) | Streaming ingestion, KQL | "real time", "telemetry", "KQL", "low latency" |
| SQL database in Fabric | Operational (OLTP) workloads, transactional apps | T-SQL | Full transactional T-SQL | "operational app", "OLTP", "transactions"; automatically mirrored into OneLake |

Key facts:
- Every Lakehouse and Warehouse gets a SQL analytics endpoint automatically.
- The Lakehouse SQL analytics endpoint is **read only**. The Warehouse supports full T-SQL read and write.
- Lakehouse, Warehouse and the SQL analytics endpoint all store table data as Delta Parquet in OneLake.
- The default semantic model is created automatically for Lakehouses and Warehouses.

## 5. Workspace roles

| Role | Can do |
|---|---|
| Admin | Everything, including managing access, settings and deleting the workspace |
| Member | Add members or lower roles, create, edit and share items |
| Contributor | Create, edit and delete items in the workspace; cannot manage access |
| Viewer | View and read items only |

Exam tip: least privilege. A user who only builds content needs Contributor; a user who must grant access needs Member or Admin.

## 6. Lakehouse building blocks

| Area | Contains |
|---|---|
| `Files/` | Unmanaged files of any format (CSV, JSON, Parquet, images) |
| `Tables/` | Managed Delta tables (folders with Parquet files and `_delta_log`) |
| Managed table | Created by `saveAsTable`; dropping the table deletes the data |
| External table or shortcut | Points to data stored elsewhere |

## 7. Delta Lake quick facts

- Delta = Parquet data files + `_delta_log` transaction log (JSON and checkpoint files).
- ACID transactions, schema enforcement, `UPDATE`, `DELETE`, `MERGE`, time travel.
- `DESCRIBE HISTORY table` lists versions and operations.
- Time travel: `SELECT * FROM table VERSION AS OF 3` (Spark SQL) or `TIMESTAMP AS OF`.
