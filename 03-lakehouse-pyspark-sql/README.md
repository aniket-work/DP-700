# DP-700 Episode 03: Lakehouse Essentials: Delta Tables, PySpark and SQL

Hands-on lab files for Episode 03 of the DP-700 exam prep series. The scenario continues from Episodes 01 and 02: **Northwind Trail Outfitters** (a fictional outdoor retailer) works in the lab workspace **`test-lab`**, inside the Lakehouse **`lh_northwind_bronze`**, which already holds `bronze_orders`, `bronze_products`, `bronze_stores` (Episode 01) and `silver_order_lines` (Episode 02).

## Learning objectives

By the end of this episode you can:

1. Explain Lakehouse architecture: the `Files` and `Tables` areas, managed Delta tables, the `_delta_log` transaction log, ACID guarantees and time travel (`VERSION AS OF`, `TIMESTAMP AS OF`, `RESTORE`).
2. Load CSV, JSON and Parquet files into a Lakehouse with PySpark, using explicit `StructType` schemas, and save them as managed Delta tables with `saveAsTable`.
3. Clean data in PySpark and Spark SQL: remove duplicates with `dropDuplicates` or `Window` plus `ROW_NUMBER()`, and handle missing values with `fillna`, `dropna` and `coalesce`.
4. Explain schema enforcement and schema evolution (`mergeSchema`, `overwriteSchema`).
5. Denormalize, group and aggregate data through the Bronze, Silver and Gold layers.
6. Compare Spark SQL with the Lakehouse SQL analytics endpoint: read only T-SQL, automatic metadata sync, views, and when the exam expects Spark SQL, T-SQL on the endpoint, or a Warehouse.

## Exam skills touched

Domain 2, **Ingest and transform data** (30 to 35%), skill group **Ingest and transform batch data** (skills measured as of October 19, 2026):

| Skill | Where in this episode |
|---|---|
| Transform data by using PySpark, SQL, and KQL | Notebook: PySpark and Spark SQL; SQL script: T-SQL on the SQL analytics endpoint |
| Denormalize data | `silver_sales_denormalized` joins order lines, stores and returns |
| Group and aggregate data | `gold_store_category_sales`, `gold_customer_summary` |
| Handle duplicate, missing, and late-arriving data | Dirty clickstream: duplicates removed, missing customers and devices filled |

## Architecture

```
Files/raw/ep03/
  northwind_web_events_dirty.csv   northwind_customers.json   northwind_returns.parquet
        |                                   |                          |
        v                                   v                          v
Bronze (managed Delta)   bronze_web_events        bronze_customers       bronze_returns
        |                                   |                          |
        v                                   v                          |
Silver  silver_web_events (deduplicated,    silver_customers           |
        missing values handled)                                        |
        |                                                              |
        |            silver_order_lines + bronze_stores + bronze_returns
        |                                   |
        |                                   v
        |            silver_sales_denormalized (wide table, refunds, net sales)
        v                                   v
Gold    gold_customer_summary        gold_store_category_sales
        |                                   |
        +-------- SQL analytics endpoint (read only T-SQL, views) --------+
```

## Data

| File | Format | Rows | What it contains |
|---|---|---|---|
| `data/northwind_customers.json` | JSON array | 60 | Customers with loyalty tier, home store and region; some missing tiers and emails |
| `data/northwind_returns.parquet` | Parquet | 28 | Returns that reference Episode 01 order ids, with refund amounts and some missing reasons |
| `data/northwind_web_events_dirty.csv` | CSV | 456 | Website events for March 2026, with 36 replayed duplicate rows and missing customer ids and devices |

`data/generate_ep03_data.py` recreates the three files deterministically (needs `pyarrow` for Parquet).

## Lab guide: step by step in Microsoft Fabric

### Step 1: Check the starting point
1. Open the workspace `test-lab` and then the Lakehouse `lh_northwind_bronze`.
2. Confirm that `bronze_orders`, `bronze_products`, `bronze_stores` and `silver_order_lines` are listed under **Tables**.

### Step 2: Upload the new source files
1. In the Lakehouse explorer, hover over **Files**, select **...** > **New subfolder**, and create `raw/ep03` (create `raw` first if needed).
2. Hover over `ep03`, select **...** > **Upload** > **Upload files**, and upload the three files from `data/`.
3. Notice that files in **Files** are not tables: they do not appear under **Tables** and cannot be queried from the SQL analytics endpoint.

### Step 3: Import and run the notebook
1. Go back to the workspace, select **Import** > **Notebook**, and choose `notebooks/03_lakehouse_delta_pyspark_sql.ipynb`.
2. Open the notebook and attach `lh_northwind_bronze` as the default Lakehouse.
3. Select **Run all**. The notebook:
   - prints the Spark, Python and Delta versions (Runtime 2.0: Spark 4.1, Delta Lake 4.2);
   - lists the uploaded files, reads the CSV with an explicit schema, the JSON with `multiLine=true`, and the Parquet file;
   - saves `bronze_web_events`, `bronze_customers` and `bronze_returns`, and lists the `_delta_log` files;
   - finds and removes duplicates with `dropDuplicates`, `Window` + `ROW_NUMBER()` and Spark SQL;
   - handles missing values with `fillna`, `dropna` and `coalesce`, and writes `silver_web_events` and `silver_customers`;
   - shows schema enforcement blocking a mismatched append, then `mergeSchema` adding the new column;
   - reads earlier versions with `VERSION AS OF` and `TIMESTAMP AS OF`;
   - builds `silver_sales_denormalized`, `gold_store_category_sales` and `gold_customer_summary`;
   - runs Spark SQL on the Gold tables and shows `DESCRIBE HISTORY`.
4. Refresh the Lakehouse explorer and confirm the new tables appear under **Tables**.

### Step 4: Query with the SQL analytics endpoint
1. In the Lakehouse, use the dropdown in the top right to switch from **Lakehouse** to **SQL analytics endpoint**.
2. Select **New SQL query** and run the statements in `sql/03_sql_analytics_endpoint_queries.sql`.
3. Confirm the new Delta tables appear automatically, run the Gold summaries, and create the view `dbo.vw_region_net_sales`.
4. Remember: the endpoint is read only for table data. Change data with Spark, or use a Warehouse when T-SQL must write.

## Files in this folder

| File | Purpose |
|---|---|
| `notebooks/03_lakehouse_delta_pyspark_sql.ipynb` | PySpark notebook: load CSV, JSON and Parquet, Delta log, cleansing, schema enforcement and evolution, time travel, Silver and Gold tables, Spark SQL, `DESCRIBE HISTORY` |
| `sql/03_sql_analytics_endpoint_queries.sql` | T-SQL queries and a view for the SQL analytics endpoint, plus read only notes |
| `data/` | Synthetic sample data and its generator |
| `cheat_sheet.md` | Exam cheat sheet with decision tables |
| `practice_questions.md` | 5 original DP-700 style questions with explained answers |
| `verify.py` | Checks the files in this folder and scans the repository for private identifiers |

## Verify locally

```bash
python verify.py
```
