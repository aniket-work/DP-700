# DP-700 Episode 11 Practice Questions

Original practice questions. Answers and explanations follow each question.

## Question 1

Northwind Trail Outfitters wants sales totals for every 5 minutes, refreshed every minute. Which window type fits?

- A. Tumbling window
- B. Hopping window
- C. Session window
- D. Snapshot window

**Answer: B.** A hopping window has a fixed size and a smaller hop, so windows overlap and results are emitted more often than the window size. A tumbling window would emit once every 5 minutes.

## Question 2

You create an update policy that copies rows from TelemetryRaw to TelemetryCurated. TelemetryRaw already contains 860 rows. What happens to those rows?

- A. They are copied to TelemetryCurated immediately.
- B. They are copied only after the next retention cycle.
- C. They are not processed by the update policy; only rows ingested after the policy is created are processed.
- D. They are deleted from TelemetryRaw.

**Answer: C.** An update policy runs on new ingestion into the source table. Backfill existing rows separately, for example with `.set-or-append`.

## Question 3

A dashboard must show sensor readings within a few seconds of arrival. Which ingestion option is designed for this?

- A. Queued ingestion with the default batching policy
- B. Streaming ingestion
- C. A daily pipeline copy
- D. A materialized view

**Answer: B.** Streaming ingestion targets latency of less than a few seconds. The default batching policy can delay queued ingestion by up to 5 minutes.

## Question 4

Analysts want to query Eventhouse data from a lakehouse and from Power BI Direct Lake without copying it manually. What should you enable?

- A. OneLake availability on the KQL database or table
- B. A session window
- C. The streaming ingestion policy
- D. Query acceleration on a shortcut

**Answer: A.** OneLake availability writes a Delta Parquet copy of the KQL data to OneLake that other Fabric engines can read.

## Question 5

A Spark Structured Streaming job must process all files that have arrived, then stop, while keeping checkpoint state between scheduled runs. Which trigger fits?

- A. `processingTime="0 seconds"`
- B. `availableNow=True`
- C. Real-time mode
- D. No checkpoint

**Answer: B.** The available now trigger processes the data available when the query starts and then stops. Reusing the checkpoint lets the next scheduled run continue from the saved offsets.
