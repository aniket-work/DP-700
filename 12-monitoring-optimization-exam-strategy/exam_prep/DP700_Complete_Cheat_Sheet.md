# DP-700 Complete Cheat Sheet (Episodes 01 to 12)

Original study notes for Microsoft Fabric Data Engineer Associate, aligned to the skills measured as of October 19, 2026.
Scenario used across the series: Northwind Trail Outfitters in workspace `test-lab`.

## Exam logistics

| Item | What to know |
| --- | --- |
| Questions | Most Microsoft certification exams have 40 to 60 questions. The exact count can vary. |
| Time | Associate role-based exams without labs: 100 minutes of exam time. |
| Passing score | 700 or greater on a scale of 1 to 1000. The score is scaled, not a simple percentage. |
| Microsoft Learn | Available during associate exams from the left pane, split screen. The timer keeps running. Q&A, practice assessments and your profile are not available. Use it for a specific lookup, not every question. |
| Breaks | The clock continues during a break. After a break you cannot return to questions you already saw. |
| Question sets | Some sets, such as a series of Yes or No statements about one scenario, cannot be revisited once you leave them. Read every statement before you move on. |
| Case studies | One scenario with several questions. You can move between the questions of a case study, but not back to it after a break. |
| Renewal | Associate certifications expire yearly and can be renewed with a free online assessment. |

## Domain weights

| Domain | Weight | Episodes |
| --- | --- | --- |
| Implement and manage an analytics solution | 30 to 35% | 02, 04, 05, 06, 10 |
| Ingest and transform data | 30 to 35% | 03, 07, 08, 09, 11 |
| Monitor and optimize an analytics solution | 30 to 35% | 12 |

## Domain 3 skills

- Monitor Fabric items: monitor data ingestion, monitor data transformation, monitor semantic model refresh, configure alerts.
- Identify and resolve errors: pipeline, Dataflow Gen2, notebook, Eventhouse, Eventstream, T-SQL, OneLake shortcut.
- Optimize performance: Lakehouse table, pipeline, data warehouse, Eventstream and Eventhouse, Spark performance, query performance.

## Monitoring decision table

| Question | Where to look |
| --- | --- |
| Did a pipeline, notebook, dataflow or semantic model refresh succeed, and how long did it take? | Monitoring hub: status, start time, duration, error details. Filter by item type, status, time and workspace. Retry or cancel a run. |
| Why is a Spark job slow? | Spark UI from the notebook or Monitoring hub: jobs, stages, tasks, DAG, skew, spill, shuffle read and write, executor usage. |
| Which warehouse queries were slow or frequent in the last 30 days? | `queryinsights.exec_requests_history`, `queryinsights.long_running_queries`, `queryinsights.frequently_run_queries`. |
| What is running in the warehouse right now? | `sys.dm_exec_requests`, `sys.dm_exec_sessions`. A workspace Admin can run `KILL <session_id>`. |
| Which KQL queries were slow or failed? | `.show queries`, `.show running queries`. |
| Did Eventhouse ingestion fail? | `.show ingestion failures` (kept for 14 days). |
| How large is a KQL table and how much is cached? | `.show table <table> details`, `.show table <table> policy caching`, retention policy. |
| Is the capacity overloaded? | Capacity Metrics app (admin or capacity view; conceptual for this series). |
| Logs across items in a workspace | Workspace monitoring: logs and metrics stored in an Eventhouse, queried with KQL. |

## Capacity concepts (conceptual)

- Bursting lets an operation temporarily use more compute than the SKU provides.
- Smoothing spreads CU usage over future time. Interactive operations are smoothed over 5 to 64 minutes. Background operations are smoothed over 24 hours.
- Throttling stages, measured by future capacity consumed:
  - Up to 10 minutes: overage protection, no throttling.
  - More than 10 and up to 60 minutes: interactive delay, new interactive operations wait 20 seconds.
  - More than 60 minutes and up to 24 hours: interactive rejection. Background operations can still run.
  - More than 24 hours: background rejection. All new requests are rejected.

## Troubleshooting table

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| Pipeline activity failed | Bad expression, missing parameter, source or sink error | Open the activity error details and output. Check dynamic expressions such as `@activity('Lookup').output`. Use a Failed path to log or alert. |
| Dataflow Gen2 refresh failed | Data type change, missing column, gateway or credential issue | Open refresh history details, check column types and the data source connection. |
| Notebook failed with out of memory | Too much data collected to the driver, skew, large broadcast | Avoid `collect()` on large data, fix skew, check executor memory, reduce partition size. |
| Spark stage has one slow task | Data skew | Enable AQE skew join handling, salt the key, or broadcast the small side. |
| Many tiny files, slow reads | Frequent small writes or streaming micro batches | `OPTIMIZE` to compact. |
| `ConcurrentAppendException` or another concurrency exception | Two writers changed the same Delta files | Retry, serialize writers, or separate writers by partition. |
| Warehouse query waits or times out | Blocking or lock conflict | Check `sys.dm_exec_requests`; an Admin can `KILL` the blocking session. |
| KQL ingestion fails | Mapping does not match the table schema, bad format | Check `.show ingestion failures`, fix the ingestion mapping or the data format. |
| Update policy target stays empty | Policy applies only to new rows, or the function output schema does not match the target | Backfill existing rows; make the function output match the target table schema. |
| Shortcut query fails | Target moved, deleted, or permission missing | Check the shortcut target path and permissions. |

## Optimization decision table

| Goal | Choice |
| --- | --- |
| Compact small Delta files | `OPTIMIZE` |
| Faster reads across Fabric engines | V-Order (`OPTIMIZE ... VORDER`). Writes can be about 15% slower. Disabled by default for new workspaces. |
| Faster filters on high cardinality columns | Z-Order: `OPTIMIZE t ZORDER BY (col)` |
| Clustering that can change later and run incrementally | Liquid clustering: `CLUSTER BY`, applied by `OPTIMIZE` |
| Remove old unreferenced files | `VACUUM`. Default retention 7 days (168 hours). Shorter retention reduces time travel. Use `DRY RUN` first. |
| Join a large table to a small table | `broadcast()` the small table |
| Runtime tuning of joins and partitions | Adaptive Query Execution (AQE) |
| Faster Spark on Parquet and Delta | Native execution engine (`spark.native.enabled`) |
| Share one Spark session across notebooks | High concurrency mode |
| Load warehouse tables fast | `COPY INTO` or CTAS instead of row by row inserts |
| Warehouse query plans | Automatic statistics; create or update statistics after large changes |
| Repeated identical warehouse queries | Result set caching |
| Warehouse model | Star schema and the smallest suitable data types |
| KQL query speed | Filter on time first, prefer `has` over `contains`, use materialized views |
| KQL storage cost and speed | Hot cache for recent data, retention for how long data stays queryable |
| Eventhouse ingestion latency | Streaming ingestion for seconds, batching ingestion for throughput |

## End-to-end decision tree

1. Where does the data come from? Files or databases in batch: pipeline, Copy job or Dataflow Gen2. Continuous events: Eventstream or Spark Structured Streaming. Existing external data without copies: shortcut or mirroring.
2. Where should it land? Lakehouse for Spark and open Delta. Warehouse for T-SQL and multi-table transactions. Eventhouse for time series and logs.
3. How is it shaped? PySpark or Spark SQL in notebooks, T-SQL in the warehouse, KQL in the Eventhouse, Power Query in Dataflow Gen2.
4. How is it orchestrated? Pipeline schedules and triggers, notebook activities, parameters and dynamic expressions.
5. Who can see it? Workspace roles, item permissions, OneLake security, RLS, CLS, OLS, dynamic data masking.
6. How is it promoted? Git integration, deployment pipelines, database projects.
7. How is it watched and tuned? Monitoring hub, Spark UI, Query Insights, KQL diagnostics, then OPTIMIZE, statistics and query rewrites.

## 10 practice questions

### Question 1
A Delta table in `lh_northwind_bronze` has thousands of small files after frequent appends. Reads are slow. What should you run first?

- A. `VACUUM`
- B. `OPTIMIZE`
- C. `DROP TABLE`
- D. `REFRESH TABLE`

**Answer: B.** `OPTIMIZE` compacts small files into larger files. `VACUUM` only removes unreferenced files and does not compact.

### Question 2
You run `VACUUM sales RETAIN 24 HOURS` and disable the retention safety check. What is the main risk?

- A. The table schema changes.
- B. Time travel to versions older than 24 hours can fail, and concurrent readers can fail.
- C. V-Order is removed.
- D. The table becomes read only.

**Answer: B.** VACUUM deletes files older than the retention window. The default is 7 days (168 hours). Going below it risks time travel and readers that still need those files.

### Question 3
A warehouse query has been running for 40 minutes and blocks other loads. Who can stop its session with `KILL`?

- A. Any Viewer
- B. Any Contributor
- C. A workspace Admin
- D. Any user who can open the Monitoring hub

**Answer: C.** Only a workspace Admin can run `KILL`. Members, Contributors and Viewers can see only their own sessions in `sys.dm_exec_sessions` and `sys.dm_exec_requests`.

### Question 4
You need to find warehouse queries that ran many times last week, grouped by query shape. Which view fits best?

- A. `queryinsights.frequently_run_queries`
- B. `sys.dm_exec_requests`
- C. `.show queries`
- D. `sys.dm_exec_sessions`

**Answer: A.** `frequently_run_queries` aggregates completed queries by shape over the Query Insights history. DMVs show only current activity.

### Question 5
A KQL query searches for the term `pos` in `SourceSystem`. Which operator is usually faster?

- A. `contains`
- B. `has`
- C. `startswith` used with a leading wildcard
- D. `matches regex` with `.*`

**Answer: B.** `has` matches a whole term and can use the term index. `contains` scans for a substring.

### Question 6
Two notebooks run `MERGE` on the same Delta table at the same time and touch the same files. One fails with a concurrency exception. What is the best design change?

- A. Turn off Delta logging.
- B. Separate the writers by partition and filter each MERGE to its own partition.
- C. Run VACUUM before each MERGE.
- D. Disable optimistic concurrency.

**Answer: B.** Delta uses optimistic concurrency control. Writers that touch different files or partitions do not conflict.

### Question 7
A capacity has consumed more than 60 minutes, but less than 24 hours, of future capacity. What happens to new interactive operations?

- A. Nothing.
- B. They are delayed by 20 seconds.
- C. They are rejected. Background operations can still run.
- D. All operations, including background operations, are rejected.

**Answer: C.** Interactive rejection applies between 60 minutes and 24 hours. Background rejection starts after 24 hours.

### Question 8
Northwind joins a 2 billion row orders table to a 12 row store table in Spark. Which change most likely reduces shuffle?

- A. Repartition the store table into 200 partitions.
- B. Broadcast the store table.
- C. Run VACUUM on the orders table.
- D. Increase the retention period.

**Answer: B.** Broadcasting sends the small table to each executor, so the large table does not need to be shuffled by the join key.

### Question 9
An Eventhouse table receives data that must be queryable within seconds. Which ingestion mode fits?

- A. Batching ingestion with a 5 minute batching span
- B. Streaming ingestion
- C. A daily pipeline copy
- D. VACUUM

**Answer: B.** Streaming ingestion is designed for low latency of seconds. Batching improves throughput but adds latency.

### Question 10
During the exam you reach a series of Yes or No statements about one scenario. What is the best approach?

- A. Answer quickly and return later to review.
- B. Read every statement carefully before moving on, because you may not be able to return to the series.
- C. Skip the series and use Microsoft Learn for each statement.
- D. Leave the statements blank to save time.

**Answer: B.** Some question series cannot be revisited. Microsoft Learn is available, but the timer keeps running, so use it only for a specific lookup.
