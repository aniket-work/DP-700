# DP-700 Episode 12: Monitoring, Troubleshooting, Performance Optimization and Exam Strategy

Final episode (12 of 12) of the DP-700 exam prep series.
Scenario: **Northwind Trail Outfitters**. Workspace used in the recordings: **test-lab**.

Existing items reused:

- Lakehouse **lh_northwind_bronze** (tables `bronze_orders`, `bronze_stores`)
- Warehouse **wh_northwind_analytics** (tables `dbo.fact_store_sales`, `dbo.fact_orders_incremental`)
- Eventhouse **eh_northwind_telemetry** (tables `TelemetryRaw`, `TelemetryCurated`, materialized view `TelemetryByStoreMinute`)
- Pipeline **pl_northwind_orchestrate_medallion** and Eventstream **es_northwind_orders_stream** (seen in the Monitoring hub)

## What the exam asks

Domain: **Monitor and optimize an analytics solution (30 to 35%)**. Skills measured as of October 19, 2026.

Monitor Fabric items:

- Monitor data ingestion
- Monitor data transformation
- Monitor semantic model refresh
- Configure alerts

Identify and resolve errors:

- Identify and resolve pipeline errors
- Identify and resolve Dataflow Gen2 errors
- Identify and resolve notebook errors
- Identify and resolve Eventhouse errors
- Identify and resolve Eventstream errors
- Identify and resolve T-SQL errors
- Identify and resolve OneLake shortcut errors

Optimize performance:

- Optimize a Lakehouse table
- Optimize a pipeline
- Optimize a data warehouse
- Optimize Eventstream and Eventhouse
- Optimize Spark performance
- Optimize query performance

## Files

| File | Purpose |
| --- | --- |
| `sql/01_warehouse_query_insights_and_dmvs.sql` | Query Insights views, live DMVs, KILL notes, statistics |
| `notebooks/12_spark_delta_optimization_and_diagnostics.py` | Small files, DESCRIBE DETAIL, OPTIMIZE, V-Order, Z-Order, liquid clustering, VACUUM DRY RUN, broadcast join, skew |
| `kql/01_eventhouse_monitoring_and_tuning.kql` | `.show queries`, `.show ingestion failures`, table details, time filter, `has` vs `contains` |
| `scripts/monitoring_walkthrough.py` | Offline walkthrough of monitoring and tuning choices |
| `exam_prep/DP700_Complete_Cheat_Sheet.md` | Exam logistics, decision tables, 10 practice questions |
| `verify.py` | Local checks |

## Lab steps

### 1. Monitoring hub

1. Open **Monitor** in the left navigation and keep the view on **test-lab**.
2. Filter by item type (Pipeline, Notebook, Dataflow Gen2, Semantic model) and by status.
3. Open a run to see start time, duration and error details. Failed runs can be retried; running jobs can be canceled.
4. Configure alerts for job failures from the Monitoring hub alerts page when your role allows it.

### 2. Warehouse Query Insights and DMVs

1. Open **wh_northwind_analytics** and create a new SQL query.
2. Run the read only queries in `sql/01_warehouse_query_insights_and_dmvs.sql` to create history.
3. Query `queryinsights.exec_requests_history`, `queryinsights.long_running_queries` and `queryinsights.frequently_run_queries`. Completed queries can take up to 15 minutes to appear, and history is kept for 30 days.
4. Query `sys.dm_exec_sessions` and `sys.dm_exec_requests` for live activity.
5. Only a workspace Admin can query `sys.dm_exec_connections` and run `KILL <session_id>`.

The history queries avoid `dbo.dim_store` and `dbo.fact_sales`, which can be filtered by the Episode 06 row level security policy.

### 3. Spark and Delta optimization

1. Import `notebooks/12_spark_delta_optimization_and_diagnostics.py` as notebook **12_spark_delta_optimization_and_diagnostics** and attach **lh_northwind_bronze**.
2. Run all cells.
3. The notebook writes 12 small appends into `ep12_orders_small_files`, shows the file count with `DESCRIBE DETAIL`, then runs `OPTIMIZE`, `OPTIMIZE ... VORDER` and `OPTIMIZE ... ZORDER BY (store_id)`.
4. It creates `ep12_orders_clustered` with `CLUSTER BY (store_id)` (liquid clustering).
5. `VACUUM ... DRY RUN` lists files that would be removed. The default retention is 7 days (168 hours).
6. A broadcast join with `bronze_stores` shows `BroadcastHashJoin` in the formatted plan.

### 4. Eventhouse monitoring and tuning

1. Open the KQL queryset of **eh_northwind_telemetry**.
2. Run `.show queries`, `.show running queries`, `.show ingestion failures` and `.show table TelemetryRaw details`.
3. Compare `has` and `contains`, and put the `EventTime` filter first.

## Key facts

- `OPTIMIZE` compacts small files. `OPTIMIZE ... VORDER` also applies the V-Order layout. `ZORDER BY` colocates rows by filter columns.
- Liquid clustering replaces static partitioning and manual Z-Order maintenance. Clustering columns can change with `ALTER TABLE ... CLUSTER BY`.
- V-Order is disabled by default in new Fabric workspaces to favor write-heavy engineering. It helps read-heavy workloads.
- `VACUUM` default retention is 7 days (168 hours). It removes unreferenced files older than the retention window, which limits time travel.
- Delta Lake uses optimistic concurrency control. Concurrent writers that touch the same files can fail with a concurrency exception such as `ConcurrentAppendException`.
- Query Insights keeps 30 days of completed query history. DMVs show current sessions and requests.
- `.show ingestion failures` keeps failures for 14 days.
- Capacity throttling stages: overage protection up to 10 minutes of future capacity, interactive delay (20 seconds) up to 60 minutes, interactive rejection up to 24 hours, background rejection after 24 hours.

## Verify

```bash
python3 verify.py
```
