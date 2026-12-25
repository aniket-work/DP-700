# DP-700 Episode 09: OneLake Shortcuts, Mirroring and Choosing Data Stores and Tools

Hands-on lab for **Northwind Trail Outfitters** in the workspace **test-lab**.
Lakehouse: `lh_northwind_bronze`. Warehouse: `wh_northwind_analytics`. New gold hub lakehouse: `lh_northwind_gold_hub`.

## Exam skills covered

From the DP-700 skills outline (skills measured as of October 19, 2026), domain **Ingest and transform data**, skill group **Ingest and transform batch data**:

- **Create and manage OneLake shortcuts**.
- **Implement mirroring**.
- **Choose an appropriate data store**.
- **Choose between Dataflows Gen2, notebooks, KQL, and T-SQL for data transformation**.

## Files

| File | Purpose |
|---|---|
| `sql/01_shortcut_source_baseline.sql` | Baseline row counts of the warehouse source tables, sales by store, and a disposable probe table `dbo.ep09_shortcut_probe` |
| `sql/02_query_shortcuts_gold_hub.sql` | Query the internal shortcuts from the SQL analytics endpoint of `lh_northwind_gold_hub`, including a join across two shortcuts |
| `sql/03_shortcut_delete_source_check.sql` | After a shortcut is deleted, prove the warehouse source table is untouched |
| `notebooks/04_pyspark_query_shortcuts.py` | Optional PySpark reads of the shortcut tables by name and by relative `Tables/` path |
| `scripts/open_mirroring_landing_zone_demo.py` | Builds an Open Mirroring landing zone (`_metadata.json`, `_partnerEvents.json`, numbered data files), validates the contract, replays `__rowMarker__` changes, and shows broken examples being caught |
| `scripts/store_and_tool_decision_simulator.py` | Decision matrices for data stores, shortcut vs mirroring vs copy, and ingestion tools; copy sprawl vs zero copy; exam scenarios |
| `open_mirroring_sample/` | Landing zone written by the demo script |
| `verify.py` | Local checks and private block list scan |

## Architecture

```text
  lh_northwind_bronze                 wh_northwind_analytics
  Tables/stores (Delta)               dbo.dim_store, dbo.fact_sales, dbo.ep09_shortcut_probe
          \                                   /
           \  internal OneLake shortcut      /  internal OneLake shortcuts
            v                               v
                 lh_northwind_gold_hub  (Tables section)
                 bronze_stores, wh_dim_store, wh_fact_sales, wh_shortcut_probe
                 queried by SQL analytics endpoint (T-SQL) and Spark, zero copies

  Online store app --> Open Mirroring landing zone --> mirrored Delta tables --> SQL analytics endpoint
                       Files/LandingZone/dbo.online_orders/
                       _metadata.json + 00000000000000000001.parquet ...
```

## Lab 1: Internal OneLake shortcuts in test-lab

No external cloud credentials and no tenant admin settings are needed. Everything stays inside **test-lab**.

1. **Baseline the sources.** In `wh_northwind_analytics`, run `sql/01_shortcut_source_baseline.sql`. Note the row counts of `dbo.dim_store`, `dbo.fact_sales` and the new probe table `dbo.ep09_shortcut_probe` (3 rows). If the Episode 06 warehouse row-level security policy `sec.StoreRegionPolicy` is still `STATE = ON`, `dim_store` and `fact_sales` return **0 rows** here, because warehouse T-SQL row-level security filters every caller that is not mapped in `sec.store_manager_access`, including workspace admins. The probe table has no policy and returns 3 rows.
2. **Create the gold hub.** In the test-lab item list choose **New item > Lakehouse**, name it `lh_northwind_gold_hub`. If the dialog offers **Lakehouse schemas**, leave the choice as it is and note it: in a schema-enabled lakehouse the shortcuts appear under `Tables/dbo`.
3. **Shortcut to a lakehouse table.** In `lh_northwind_gold_hub`, right-click **Tables** (or **Tables > dbo**) and choose **New shortcut** (or **New table shortcut**). Choose **Microsoft OneLake** under Internal sources, then `lh_northwind_bronze`, expand **Tables**, select `stores` (or `bronze_stores` if `stores` is not listed), and name the shortcut `bronze_stores`.
4. **Shortcuts to warehouse tables.** Repeat **New shortcut > Microsoft OneLake**, choose `wh_northwind_analytics`, expand the schema and select `dim_store`, `fact_sales` and `ep09_shortcut_probe`. Name them `wh_dim_store`, `wh_fact_sales` and `wh_shortcut_probe`. Keep the default **Pass-through** connection method.
5. **Query with zero copies.** Switch the lakehouse to its **SQL analytics endpoint** and run `sql/02_query_shortcuts_gold_hub.sql`. The shortcut tables appear in `INFORMATION_SCHEMA.TABLES`. Compare the counts with the baseline, and read the exam note below: in the recorded lab the warehouse baseline showed 0 rows for `dim_store` and `fact_sales`, while the shortcuts showed all 6 and 300 rows.
6. **Optional Spark read.** Attach a notebook with `notebooks/04_pyspark_query_shortcuts.py` to `lh_northwind_gold_hub` and run it.
7. **Delete a shortcut, keep the data.** In `lh_northwind_gold_hub`, open the **...** menu of `wh_shortcut_probe` and choose **Delete**. The shortcut disappears from the gold hub. Back in `wh_northwind_analytics`, run `sql/03_shortcut_delete_source_check.sql`: `dbo.ep09_shortcut_probe` still has 3 rows. `dim_store` and `fact_sales` still return 0 rows in the warehouse while the Episode 06 policy stays on.

### Live-verified results and exam takeaway: warehouse T-SQL RLS vs OneLake shortcuts

Recorded in `test-lab` on 2026-12-25.

| Query | Where it ran | Result |
|---|---|---|
| `dbo.dim_store` baseline | `wh_northwind_analytics` | 0 rows (filtered by Episode 06 `sec.StoreRegionPolicy`) |
| `dbo.fact_sales` baseline | `wh_northwind_analytics` | 0 rows (filtered by Episode 06 `sec.StoreRegionPolicy`) |
| `dbo.ep09_shortcut_probe` baseline | `wh_northwind_analytics` | 3 rows (no policy) |
| `INFORMATION_SCHEMA.TABLES` | SQL analytics endpoint of `lh_northwind_gold_hub` | all 4 shortcuts listed as `BASE TABLE` |
| `bronze_stores` | SQL analytics endpoint of `lh_northwind_gold_hub` | 12 rows |
| `wh_dim_store` | SQL analytics endpoint of `lh_northwind_gold_hub` | 6 rows: Banff, Vancouver, Toronto, Montreal, Halifax, Calgary |
| `wh_fact_sales` | SQL analytics endpoint of `lh_northwind_gold_hub` | 300 rows |
| Sales by store join across `wh_fact_sales` and `wh_dim_store` | SQL analytics endpoint of `lh_northwind_gold_hub` | 5 stores, 60 sale lines and 210 units each; revenue $39,712.20 (Banff, Toronto, Montreal) and $39,688.80 (Halifax, Vancouver) |
| `wh_shortcut_probe` | SQL analytics endpoint of `lh_northwind_gold_hub` | 3 rows |
| After deleting `wh_shortcut_probe`: `dbo.ep09_shortcut_probe` | `wh_northwind_analytics` | 3 rows (only the pointer was removed) |

**Why the warehouse returned 0 rows and the shortcuts returned every row.** Episode 06 created the warehouse security policy `sec.StoreRegionPolicy` with `STATE = ON` on `dim_store` and `fact_sales`. Warehouse T-SQL row-level security is enforced by the **warehouse SQL engine** when a query runs through the warehouse. It is not written into the underlying OneLake Delta files. The internal shortcuts in `lh_northwind_gold_hub` use the default passthrough identity and read those Delta files, and the SQL analytics endpoint of the lakehouse applies its own security, not the warehouse security policy. So the same tables that returned 0 rows in the warehouse returned 6 and 300 rows through the shortcuts.

**Exam takeaway.** Do not assume that a warehouse T-SQL security policy protects the same data when it is read through another engine or through a OneLake shortcut. Know which layer enforces which control: warehouse T-SQL row-level security, column-level security and dynamic data masking apply to T-SQL queries against the warehouse or SQL analytics endpoint, while OneLake security roles control access to files and tables in OneLake and can apply row and column rules for engines that honor them. If shortcut consumers must not see filtered rows, secure the data with OneLake security (or a delegated shortcut whose target is governed by OneLake security roles) instead of relying only on warehouse T-SQL RLS.

## Lab 2: Open Mirroring landing zone and decision simulator (offline)

Mirroring from Azure SQL Database, Snowflake or another operational database needs that external source. To show the mechanics without one, the lab reproduces the **Open Mirroring** landing zone contract locally.

```bash
python3 scripts/open_mirroring_landing_zone_demo.py
python3 scripts/store_and_tool_decision_simulator.py
python3 verify.py
```

With `pyarrow` installed the data files are Parquet; otherwise the script writes CSV, which Open Mirroring also accepts.

What the mirroring demo shows:

- `Files/LandingZone/dbo.online_orders/_metadata.json` declares `"keyColumns": ["order_id"]`.
- `_partnerEvents.json` is optional and sits at the landing zone level.
- Data files are numbered with 20 digits: `00000000000000000001.parquet`, `00000000000000000002.parquet`, and so on.
- File 1 is the initial load (4 rows, no `__rowMarker__`).
- File 2 inserts order 5005 (`0`) and updates order 5003 to Cancelled (`1`): 5 rows.
- File 3 deletes order 5002 (`2`), upserts order 5004 (`4`, update) and upserts order 5006 (`4`, insert): 5 rows.
- `__rowMarker__` must be the final column. Allowed values: 0 insert, 1 update, 2 delete, 4 upsert.
- Four broken examples are caught: marker not last, bad file name, updates without `keyColumns`, and an unknown marker value.

## OneLake shortcuts: exam notes

- A shortcut is a pointer in OneLake to another storage location. The **target path** is where the data lives; the **shortcut path** is where the shortcut appears.
- Shortcuts behave like symbolic links. **Deleting a shortcut deletes only the shortcut**; the target data is unaffected. If the target is moved, renamed or deleted, the shortcut can break.
- Deleting a file or folder **inside** a shortcut deletes it in the target too, if you have write permission there. Shortcuts do not support cascading deletes of the shortcut object itself.
- **Create shortcuts in lakehouses and KQL databases.** Internal targets include lakehouses, warehouses, KQL databases, mirrored databases, mirrored Azure Databricks catalogs, SQL databases and semantic models. Item types do not need to match: a lakehouse shortcut can point to a warehouse table.
- **External shortcut sources:** Azure Data Lake Storage Gen2, Azure Blob Storage, Amazon S3, S3 compatible storage, Google Cloud Storage, Dataverse, OneDrive and SharePoint, and Iceberg. On-premises or network restricted sources can use the on-premises data gateway.
- **Tables vs Files (lakehouse):** in **Tables**, shortcuts can be created only at the top level, not in subfolders, and a Delta target is recognized as a table with automatic schema sync. A shortcut name with a space is not recognized as a Delta table. In **Files**, shortcuts can sit at any folder level, any format is allowed, and no table discovery happens.
- **KQL database:** shortcuts appear in the Shortcuts folder and are queried as external tables with `external_table('name')`.
- **Caching:** shortcut caching reduces egress costs for external reads. It supports Google Cloud Storage, S3, S3 compatible and on-premises data gateway shortcuts. Files are cached in the workspace; retention is configurable from **1 to 28 days** and resets on each access; files larger than **1 GB** are not cached. Caching was a fixed 24 hours before retention became configurable. Enable it in **Workspace settings > OneLake**, and use **Reset cache** to clear it.
- **Security:** creating a shortcut needs Write on the item where it is created and Read on the target. When a shortcut is read, the most restrictive permission of the shortcut path and the target path applies.
- **Passthrough vs delegated:** same-tenant OneLake shortcuts use **passthrough** by default (the calling user's identity reaches the target); **delegated identity** is optional and uses a configured connection identity. Cross-tenant shortcuts and external shortcuts use **delegated** authentication only. OneLake security roles can be defined on delegated shortcuts.
- **Limits:** up to 100,000 shortcuts per item; up to 100 unique data source connections per item for external shortcuts (internal shortcuts do not count); up to 10 shortcuts on a single OneLake path; at most 5 direct shortcuts to shortcut links; names and paths cannot contain `%` or `+`; non-Latin characters are not supported; up to 50 subfolders can be selected in one creation; schema shortcuts need a schema-enabled lakehouse.

## Mirroring: exam notes

- Mirroring continuously replicates an operational database into OneLake as **Delta tables**, near real time, without building ETL pipelines.
- **Three approaches:** database mirroring (replicates data), metadata mirroring (synchronizes metadata and uses shortcuts, so data stays in place, for example Azure Databricks and Dremio catalogs), and **open mirroring** (your own application writes change data into a landing zone).
- **Sources** include Azure SQL Database, Azure SQL Managed Instance, SQL Server, Azure Cosmos DB, Snowflake, Azure Database for PostgreSQL flexible server, Azure Database for MySQL (preview), Oracle, Google BigQuery, SAP Datasphere, SharePoint List (preview), and SQL database in Fabric (mirrored automatically).
- A mirrored database gets a **SQL analytics endpoint**. Mirrored tables are a **read-only** replica: query them with T-SQL, but write changes at the source.
- Since September 5, 2025, default Power BI semantic models are **no longer created automatically** for new warehouses, lakehouses or mirrored databases. Create a semantic model explicitly when you need one.
- **Cost:** on provisioned capacities, mirrored storage is free up to 1 TB per capacity unit purchased (for example 64 TB on F64), and the background replication compute is free. Querying the data uses capacity as usual. A paused capacity stops replication.
- Changes can be published as fast as every 15 seconds. Default Delta retention is one day for mirrored databases created in the portal after mid June 2025.
- **Open Mirroring contract:** each table folder in `Files/LandingZone` holds `_metadata.json` with `keyColumns` (once added, `keyColumns` cannot be changed; without it updates and deletes are not possible). Data files are Parquet or delimited text, named with 20 monotonically increasing digits. `__rowMarker__` is the final column: 0 insert, 1 update, 2 delete, 4 upsert. Updated rows carry the full row; a key change is a delete plus an insert.

## Decision matrix: data stores

| Store | Choose it for | Writes | Transactions | Query languages |
|---|---|---|---|---|
| Lakehouse | Big data and machine learning; unstructured, semi-structured and structured data | Spark, PySpark, Spark SQL on Delta | Delta ACID per table | Spark; SQL analytics endpoint is read-only T-SQL |
| Warehouse | Enterprise data warehouse, star schema, SQL BI, OLAP | Full T-SQL DML and DDL, stored procedures | Multi-table ACID transactions | T-SQL |
| Eventhouse (KQL database) | High volume streaming, telemetry, time series, semi-structured JSON | KQL ingestion, update policies | Append oriented | KQL, T-SQL |
| SQL database in Fabric | Operational OLTP applications, enforced keys, high concurrency | T-SQL | Full OLTP ACID | T-SQL; mirrored to OneLake automatically |

All Fabric data stores are available in OneLake in open format by default, except a KQL database in an eventhouse, where OneLake availability is opt-in.

## Decision matrix: shortcut vs mirroring vs copy

| Need | Choose |
|---|---|
| Read data that is already in OneLake, or in ADLS Gen2, S3 or GCS, with no copy and no staleness | **Shortcut** |
| Keep an operational database continuously replicated into OneLake as Delta, with nothing to schedule | **Mirroring** |
| Bring data from many sources on a schedule, with control flow, retries, parameters, or light transformation | **Pipeline copy activity** (or Copy job for simple CDC ingestion) |
| Reference external data but avoid repeated cross-cloud egress charges | **Shortcut** with shortcut caching |

## Decision matrix: ingestion and transformation tools

| Tool | Style | Best for |
|---|---|---|
| Pipeline copy activity | No or low code | High throughput ingestion, orchestration and control flow, 50+ connectors |
| Dataflow Gen2 | Low code Power Query | Analysts and citizen developers, visual wrangling, staging, 300+ transformations |
| Spark notebook | Code (Python, Scala, Spark SQL, R) | Large scale complex transforms, machine learning, Delta tuning |
| T-SQL | Code | Warehouse transforms: `COPY INTO`, `CREATE TABLE AS SELECT`, stored procedures |
| KQL | Code | Eventhouse queries over real time and time series data |
| Eventstream | No or low code | Real time streaming ingestion, transformation and routing |
| Shortcut | No code | Zero copy reference to existing data |
| Mirroring | No code | Zero ETL continuous replication from operational databases |

## DP-700 exam takeaways

1. Shortcut deleted: target data stays. Target deleted, moved or renamed: shortcut breaks.
2. Tables section: shortcuts only at the top level. Files section: any level.
3. Shortcut caching applies to external sources such as GCS, S3 and S3 compatible storage; retention 1 to 28 days; files over 1 GB are not cached.
4. Passthrough is the default for same-tenant shortcuts; external and cross-tenant shortcuts are delegated.
5. Mirroring replicates; metadata mirroring and shortcuts reference data in place.
6. Mirrored tables are read-only through the SQL analytics endpoint.
7. Lakehouse for Spark and files, Warehouse for T-SQL writes and star schemas, Eventhouse for streaming, SQL database in Fabric for OLTP.
