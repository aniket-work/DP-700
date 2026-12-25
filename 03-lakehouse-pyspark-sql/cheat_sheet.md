# DP-700 Episode 03 Cheat Sheet: Lakehouse Essentials

Domain 2, Ingest and transform data (30 to 35%): *Transform data by using PySpark, SQL, and KQL; Denormalize data; Group and aggregate data; Handle duplicate, missing, and late-arriving data.*

## 1. Lakehouse layout and Delta tables

| Concept | Key facts |
|---|---|
| Files | Any format (CSV, JSON, Parquet, images). Read with Spark by path. Not visible in the SQL analytics endpoint |
| Tables | Managed Delta tables, registered automatically in the metastore. Visible to Spark SQL and the SQL analytics endpoint |
| Managed table | Created with `saveAsTable` or `CREATE TABLE`. Data lives under `Tables/`. Dropping the table deletes the data |
| Unmanaged (external) table | Created with a `LOCATION` pointing to files, often under `Files/`. Dropping the table keeps the data. External Delta tables created with Spark code are not visible in the SQL analytics endpoint unless exposed through a shortcut in Tables |
| `_delta_log` | Numbered JSON commits (and Parquet checkpoints) that record files added and removed. Readers see a consistent snapshot |
| ACID | Atomic commits, consistent snapshots, isolation between readers and writers, durable commits |
| Runtime 2.0 | Default for new workspaces: Apache Spark 4.1, Python 3.13, Delta Lake 4.2. Delta 4.x only features are experimental and Spark only |
| V-Order | Write time Parquet layout optimization for faster reads across Fabric engines. Disabled by default in newly created workspaces; enable for read heavy tables |

## 2. Time travel

| Task | Command |
|---|---|
| See versions | `DESCRIBE HISTORY table` |
| Read a version | `SELECT * FROM table VERSION AS OF 3` or `.option("versionAsOf", 3)` |
| Read at a time | `SELECT * FROM table TIMESTAMP AS OF '2026-03-01 08:00:00'` or `.option("timestampAsOf", ...)` |
| Make an old version current | `RESTORE TABLE table TO VERSION AS OF 3` (writes a new version) |
| Limit | `VACUUM` removes old files, so older versions may no longer be readable |

## 3. Loading files with PySpark

| Format | Read | Notes |
|---|---|---|
| CSV | `spark.read.option("header", True).schema(schema).csv(path)` | Without a schema, columns are strings unless `inferSchema` runs an extra pass |
| JSON | `spark.read.option("multiLine", True).json(path)` | Default expects one JSON object per line |
| Parquet | `spark.read.parquet(path)` | Schema stored in the file |

Bad record modes for CSV and JSON: `PERMISSIVE` (default, bad values become null), `DROPMALFORMED`, `FAILFAST`.

## 4. Cleansing

| Problem | Option | Behaviour |
|---|---|---|
| Exact duplicate rows | `dropDuplicates()` | Removes identical rows |
| Duplicates by key | `dropDuplicates(["event_id"])` | Keeps one arbitrary row per key |
| Duplicates by key, choose which survives | `Window.partitionBy("event_id").orderBy(desc("event_time"))` + `row_number()` = 1 | Keeps the latest (or earliest) row |
| Missing values, keep rows | `fillna({"device": "unknown"})` | Replaces nulls |
| Missing values, drop rows | `dropna(subset=["event_id"])` | Removes rows with nulls in those columns |
| First available value | `coalesce(col("a"), col("b"), lit("Unknown"))` | Returns the first non null |

## 5. Schema enforcement and evolution

| Situation | Result |
|---|---|
| Append data with an extra column | Fails: schema enforcement (`DELTA_METADATA_MISMATCH`) |
| Append and add new columns | `.option("mergeSchema", "true")` or `spark.databricks.delta.schema.autoMerge.enabled = true` |
| Replace the schema | `.mode("overwrite").option("overwriteSchema", "true")` |

## 6. Medallion layers

| Layer | Content |
|---|---|
| Bronze | Raw data as ingested, minimal changes |
| Silver | Cleaned, deduplicated, conformed, often denormalized (joined) |
| Gold | Grouped and aggregated business tables for reports |

Denormalizing joins related tables into one wide table so consumers avoid repeated joins. Grouping and aggregating reduces many rows to summary rows (`groupBy().agg()`, `GROUP BY`).

## 7. Spark SQL vs SQL analytics endpoint vs Warehouse

| | Spark SQL (notebook) | Lakehouse SQL analytics endpoint | Warehouse |
|---|---|---|---|
| Language | Spark SQL | T-SQL | T-SQL |
| Read Delta tables | Yes | Yes, only Delta tables | Yes (its own tables) |
| Write table data | Yes | No, read only | Yes |
| Views | Spark views | T-SQL views, functions, procedures | Yes |
| Metadata | Metastore | Synced automatically from the Delta logs | Native |
| Best for | Engineering transformations | Analysts, reporting, ad hoc T-SQL over a Lakehouse | SQL first teams that write with T-SQL |

Manual refresh of endpoint metadata: Fabric portal, REST API, or `sys.sp_dw_refresh_ext_table` (new metadata sync).
