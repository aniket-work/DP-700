# DP-700 Episode 11: Real-Time Intelligence: Eventstreams, Eventhouse, KQL and Streaming

Northwind Trail Outfitters lab for Microsoft Fabric Real-Time Intelligence.
Workspace used in the series recordings: **test-lab**.
Eventhouse and KQL database: **eh_northwind_telemetry**.
Eventstream: **es_northwind_orders_stream**.

Scenario: store POS sales, trail sensor readings and web clicks arrive continuously. The lab stores them in an Eventhouse, routes raw rows into a curated table with an update policy, keeps per minute aggregates in a materialized view, and analyzes windows and anomalies with KQL. An Eventstream with the built-in sample data shows the no code path into the same Eventhouse.

Everything in this lab is self-contained. No external connection, credential or subscription is needed.

## Live run verified on 2026-12-25

The recording used workspace `test-lab`.

- Created Eventhouse `eh_northwind_telemetry` with its KQL database.
- Retention was set with `.alter-merge table TelemetryRaw policy retention softdelete = 30d` (SoftDeletePeriod 30 days, recoverability enabled). Caching was set to 7 days. The batching policy was set to 30 seconds, 500 items and 1024 MB. The streaming ingestion policy showed `null`.
- 860 rows were ingested inline in 3 blocks: pos 379, trail_sensor 180, web 301, from 09:00:04 to 09:59:54.
- The update policy was set with `.alter-merge table TelemetryCurated policy update`. `TelemetryCurated | count` was 0 before the backfill, then 860 after `.set-or-append`. Three new rows at 10:00 were copied into `TelemetryCurated` automatically.
- Materialized views `TelemetryByStoreMinute` and `LatestSensorReading` were created. Creating them with `backfill=true` was rejected on Fabric Eventhouse, so the views cover rows ingested after creation. Direct queries on `TelemetryCurated` returned POS revenue S01 23,288, S02 23,125 and S03 16,735, and latest sensor readings T-LAKE -2.4 C, T-RIDGE 2.8 C and T-SUMMIT -3.5 C.
- The session window query groups by `SessionKey`, because reusing `SessionStart` causes a duplicate column name error. The `leftouter` join repeats the `let Stores` lookup, because a `let` statement applies only to the next query.
- POS anomaly detection flagged S02 from 09:40 to 09:44 (7 to 9 sales per minute against a baseline of about 2.6). Sensor anomaly detection flagged T-SUMMIT from 09:30 to 09:33 (14.4 to 16 C against a baseline of about -0.66 C).
- Eventstream `es_northwind_orders_stream`: Bicycles sample data, Filter (`BikepointID` not empty), Manage fields (all 7 fields), Eventhouse destination `northwind_eh_dest` with event processing before ingestion into table `SampleEvents`. `SampleEvents | count` returned 930.

## What the exam asks

Domain: Ingest and transform data (30 to 35%).

Ingest and transform streaming data:

- Choose an appropriate streaming engine.
- Choose between native tables and OneLake shortcuts in Real-Time Intelligence.
- Choose between Query acceleration for OneLake shortcuts and standard OneLake shortcuts in Real-Time Intelligence.
- Process data by using Eventstream.
- Process data by using Spark structured streaming.
- Process data by using KQL.
- Create windowing functions.

Design and implement loading patterns:

- Design and implement a loading pattern for streaming data.

Skills measured as of October 19, 2026.

## Architecture

```
Sources                 Eventstream                         Eventhouse (KQL database)            Consumers
-------                 -----------                         -------------------------            ---------
Sample data             Filter, Manage fields               TelemetryRaw (inline ingest)         KQL queryset
Azure Event Hubs        Aggregate, Group by                 Update policy -> TelemetryCurated    Real-Time Dashboard
Custom endpoint         Union, Expand, Join                 Materialized views                   Activator rules
CDC connectors          Windows: tumbling, hopping,         Hot cache vs cold storage            Lakehouse via OneLake
                        sliding, session, snapshot          OneLake availability (Delta)         Spark Structured Streaming
```

## Lab steps

### 1. Create the Eventhouse

1. In **test-lab**, create an **Eventhouse** named **eh_northwind_telemetry**. The KQL database with the same name is created inside it.
2. Open the KQL database queryset.

### 2. Schema, policies and inline ingestion

Run `kql/01_schema_and_ingest.kql` one command block at a time:

1. `.create table TelemetryRaw (...)`
2. Retention `softdelete = 30d` (with `.alter-merge`) and caching `hot = 7d`.
3. Show the ingestion batching policy, then set `MaximumBatchingTimeSpan` to 30 seconds.
4. `.ingest inline into table TelemetryRaw` with 860 synthetic events.
5. Count rows by `SourceSystem`.

### 3. Update policy and materialized views

Run `kql/02_update_policy_and_mv.kql`:

1. Create `TelemetryCurated` and the function `CurateTelemetry()`.
2. `.alter-merge table TelemetryCurated policy update` with source `TelemetryRaw`.
3. Backfill with `.set-or-append TelemetryCurated <| CurateTelemetry()`, because an update policy only processes rows ingested after it is created.
4. Ingest 3 new rows into `TelemetryRaw` and query `TelemetryCurated` to see them copied automatically.
5. Create `TelemetryByStoreMinute` and `LatestSensorReading` materialized views.

### 4. KQL analytics and windowing

Run `kql/03_kql_analytics_and_windowing.kql`: `where`, `project`, `extend`, `top`, `sort`, `summarize` with `bin()`, `dcount()`, `percentile()`, `arg_max()`, tumbling windows with `bin()`, hopping windows with `range()` and `mv-expand`, session windows with `row_window_session`, sliding windows, `join`, `union`, `parse_json()`, `mv-expand`, `render`, and `make-series` with `series_decompose_anomalies`.

Expected anomalies: the S02 POS burst from about 09:40 to 09:44, and the T-SUMMIT sensor spike from about 09:30 to 09:33.

### 5. Eventstream with sample data

1. Create an **Eventstream** named **es_northwind_orders_stream**.
2. Add source **Sample data** (for example Bicycles or Stock Market). No connection is needed.
3. Add **Filter** and **Manage fields** transformations.
4. Add an **Eventhouse** destination to **eh_northwind_telemetry**, using **Event processing before ingestion** because operators are applied first.
5. Publish, then query the destination table in the KQL database.

## Windowing functions

| Window | Behavior | Typical question |
|---|---|---|
| Tumbling | Fixed size, no overlap, each event in one window | Sales every 5 minutes |
| Hopping | Fixed size, fixed hop, windows can overlap | 5 minute sales updated every minute |
| Sliding | Emitted when an event enters or leaves the window, never empty | Average over the last 3 minutes when something changes |
| Session | Groups events until a timeout gap, limited by a maximum duration | Visitor sessions on the web store |
| Snapshot | Groups events with the same timestamp | Events that happened at exactly the same time |

## Eventhouse choices

- **Hot cache vs cold storage:** hot data is kept on local SSD. The caching policy sets how much recent data is hot. By default all data is hot.
- **Retention:** controls how long data is kept. The default soft delete period is very long, so set it deliberately.
- **Batching vs streaming ingestion:** queued ingestion batches by default up to 5 minutes. Streaming ingestion targets latency of less than a few seconds.
- **OneLake availability:** writes a Delta Parquet copy of KQL data to OneLake for lakehouses, warehouses, notebooks and Direct Lake.
- **Native tables vs shortcuts:** native tables ingest and index the data. OneLake shortcuts reference Delta data elsewhere and are queried with `external_table()`. Query acceleration caches shortcut data for faster queries.
- **Update policy:** runs a query when new data is written to a source table and appends the result to a target table in the same database.
- **Materialized view:** keeps an aggregation up to date; a query combines the materialized part with the not yet materialized delta.
- **KQL queryset vs SQL analytics endpoint:** KQL is the native query language. The SQL analytics endpoint is available when OneLake availability and schema synchronization are enabled.

## Spark Structured Streaming vs Eventstream

`spark/04_spark_structured_streaming_reference.py` shows `readStream`, `checkpointLocation`, `withWatermark`, tumbling `window`, `foreachBatch` with a Delta `MERGE`, and `trigger(availableNow=True)`.

- Choose Eventstream for no code ingestion, transformation and routing.
- Choose Spark Structured Streaming for code first logic, custom processing and Delta lakehouse sinks.
- Checkpoints store offsets and state so a query restarts where it stopped.
- Watermarks bound how late events can arrive and let aggregation state be cleaned up.

## Files

| Path | Purpose |
|---|---|
| `kql/01_schema_and_ingest.kql` | Table, retention, caching, batching policy and inline ingestion. |
| `kql/02_update_policy_and_mv.kql` | Curated table, update policy, backfill, materialized views. |
| `kql/03_kql_analytics_and_windowing.kql` | Core KQL, windowing and anomaly detection. |
| `spark/04_spark_structured_streaming_reference.py` | PySpark Structured Streaming reference. |
| `scripts/generate_telemetry.py` | Deterministic synthetic telemetry generator. |
| `scripts/streaming_simulator.py` | Offline simulator for windows, KQL operators, policies, anomalies and engine choices. |
| `data/northwind_telemetry.csv` | 860 synthetic events. |
| `data/northwind_telemetry.jsonl` | Same events as JSON lines. |
| `practice-questions.md` | Exam style practice questions with explanations. |
| `verify.py` | Local checks for every artifact and the private block list. |

## Run locally

```bash
python3 scripts/generate_telemetry.py
python3 scripts/streaming_simulator.py all
python3 verify.py
```
