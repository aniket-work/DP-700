# DP-700 Episode 03: Practice Questions

Five original scenario questions about Lakehouse Delta tables, PySpark cleansing and SQL. Try each one before reading the answer. All companies are fictional.

---

## Question 1

Northwind Trail Outfitters receives a daily website clickstream CSV. A retry in the export job sometimes writes the same `event_id` twice, and the second copy can arrive with a **later** `event_time`. The Silver table must keep exactly one row per `event_id`, and it must be the **latest** copy. Which approach meets the requirement?

- A. `df.dropDuplicates(["event_id"])`
- B. `df.distinct()`
- C. `row_number()` over a window partitioned by `event_id` and ordered by `event_time` descending, then keep rows where the row number is 1
- D. `df.dropna(subset=["event_id"])`

**Answer: C**

- **C is correct.** The window orders the copies of each `event_id` by time, so row number 1 is the latest copy. This lets you choose which duplicate survives.
- **A is wrong.** `dropDuplicates` on a key keeps one arbitrary row, so it cannot guarantee the latest copy.
- **B is wrong.** `distinct` removes only fully identical rows. The late copy has a different `event_time`, so both rows stay.
- **D is wrong.** `dropna` removes rows with missing values; it does not remove duplicates.

---

## Question 2

A nightly notebook appends product data to the Delta table `bronze_products`. A supplier adds a new column, `warranty_months`, to the source file. The append now fails with a schema mismatch error. Northwind wants the new column to be **added** to the table automatically, while keeping the existing rows. What should you do?

- A. Write with `mode("overwrite")` and `overwriteSchema` set to true
- B. Write with `mode("append")` and `mergeSchema` set to true
- C. Write with `mode("append")` and `overwriteSchema` set to true
- D. Change the read mode to `FAILFAST`

**Answer: B**

- **B is correct.** `mergeSchema` allows schema evolution on append: new columns are added to the table, and existing rows get null in the new column.
- **A is wrong.** Overwriting replaces the table contents, which loses the existing rows, and `overwriteSchema` replaces the schema rather than merging it.
- **C is wrong.** `overwriteSchema` is only supported with overwrite, not with append.
- **D is wrong.** `FAILFAST` controls how unreadable source records are handled when reading files, not schema changes on write.

---

## Question 3

An analyst needs to query the Gold tables of `lh_northwind_bronze` with **T-SQL**, create a **view** for a Power BI report, and must **not** be able to change the Lakehouse data. Which engine should the analyst use?

- A. A Spark SQL notebook attached to the Lakehouse
- B. The Lakehouse SQL analytics endpoint
- C. A Spark job definition
- D. The Lakehouse file download in OneLake file explorer

**Answer: B**

- **B is correct.** The SQL analytics endpoint gives read only T-SQL over the Lakehouse Delta tables, syncs metadata automatically, and allows views, functions and stored procedures.
- **A is wrong.** Spark SQL uses the Spark SQL dialect, not T-SQL, and it can write to tables.
- **C is wrong.** Spark job definitions run Spark code and can write data.
- **D is wrong.** Downloading files is not a query engine.

---

## Question 4

After a bad update, a data engineer wants to **check** what `silver_web_events` looked like at version 4, without changing the current table. Later, if the check confirms the problem, the engineer wants version 4 to become the current state again. Which pair of commands is correct?

- A. Check: `SELECT * FROM silver_web_events VERSION AS OF 4`. Restore: `RESTORE TABLE silver_web_events TO VERSION AS OF 4`
- B. Check: `RESTORE TABLE silver_web_events TO VERSION AS OF 4`. Restore: `VACUUM silver_web_events`
- C. Check: `DESCRIBE DETAIL silver_web_events`. Restore: `OPTIMIZE silver_web_events`
- D. Check: `SELECT * FROM silver_web_events TIMESTAMP AS OF 4`. Restore: `DROP TABLE silver_web_events`

**Answer: A**

- **A is correct.** `VERSION AS OF` reads an earlier version without changing the table. `RESTORE TABLE ... TO VERSION AS OF` makes that version current by writing a new version.
- **B is wrong.** `RESTORE` changes the table, so it is not a read only check, and `VACUUM` deletes old files.
- **C is wrong.** `DESCRIBE DETAIL` shows table metadata such as location and file count, and `OPTIMIZE` compacts files.
- **D is wrong.** `TIMESTAMP AS OF` expects a timestamp, not a version number, and dropping the table deletes it.

---

## Question 5

Northwind uploads `northwind_returns.parquet` to `Files/raw/ep03/` in the Lakehouse. A report author opens the **SQL analytics endpoint** and cannot find the returns data. What is the reason, and what fixes it?

- A. The endpoint is still syncing; wait and refresh. Parquet files in Files appear after sync.
- B. Only Delta tables in Tables appear in the endpoint. Load the Parquet file into a Delta table, for example with `saveAsTable`.
- C. The endpoint only supports CSV files. Convert the Parquet file to CSV.
- D. The file must be moved to a Warehouse before any SQL engine can read it.

**Answer: B**

- **B is correct.** The SQL analytics endpoint exposes only Delta tables registered in the Tables area. Files in Files, including Parquet, CSV and JSON, are not exposed. Saving the data as a Delta table makes it appear automatically.
- **A is wrong.** Metadata sync applies to Delta tables, not to loose files in Files.
- **C is wrong.** The endpoint does not query CSV files either.
- **D is wrong.** Spark can read the Parquet file directly, and a Lakehouse Delta table is enough for T-SQL through the endpoint.
