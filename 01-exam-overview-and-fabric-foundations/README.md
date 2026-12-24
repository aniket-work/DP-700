# Episode 01: DP-700 Exam Overview and Microsoft Fabric Foundations

Series: DP-700 Exam Preparation. Target length: 20 to 22 minutes.

## Learning objectives

By the end of this episode you can:

1. Describe the DP-700 exam: three domains weighted 30 to 35% each, a passing score of 700, and 100 minutes.
2. Explain why Microsoft Fabric exists and how its SaaS model and OneLake remove data silos and copies.
3. Explain the core Fabric building blocks: capacities (F SKUs, bursting, smoothing), workspaces and workspace roles.
4. Choose between a Lakehouse, a Warehouse, an Eventhouse and a SQL database in Fabric.
5. Create a workspace and a Lakehouse, upload files to `Files/raw/`, and tell `Files/` apart from `Tables/`.
6. Use a PySpark notebook to create managed Delta tables and inspect `DESCRIBE HISTORY`.
7. Query Lakehouse tables with T-SQL in the SQL analytics endpoint and explain why that endpoint is read only.

## Exam skills touched

| Domain | Skills |
|---|---|
| Implement and manage | Workspace concepts and workspace-level access (roles overview) |
| Ingest and transform | Choose an appropriate data store; transform data by using PySpark and SQL; group and aggregate data |
| Monitor and optimize | Orientation only (covered in Episode 12) |

## Architecture summary

```
CSV files (data/)
   -> Lakehouse lh_northwind_bronze, Files/raw/
   -> Notebook 01_lakehouse_foundations (PySpark)
   -> Managed Delta tables in Tables/: bronze_orders, bronze_products, bronze_stores
   -> SQL analytics endpoint (read-only T-SQL)
   -> Reports and semantic models
```

All data lives once in OneLake as Delta Parquet. Spark writes it, and the SQL analytics endpoint reads the same files.

## Scenario and data

Northwind Trail Outfitters is a fictional outdoor gear retailer with physical stores and online channels.

| File | Rows | Description |
|---|---|---|
| `data/northwind_orders.csv` | 200 | Orders from January 2025 to March 2026, including the holiday peak |
| `data/northwind_products.csv` | 40 | Outdoor gear products in 7 categories |
| `data/northwind_stores.csv` | 12 | Retail stores, an outlet and e-commerce channels |

`data/generate_data.py` recreates the three files deterministically.

## Lab guide: step by step in Microsoft Fabric

### Step 1: Create the workspace
1. In Microsoft Fabric, select **Workspaces** > **New workspace**.
2. Name it `test-lab`.
3. Open **Advanced**, choose the Fabric capacity you are allowed to use, and select **Apply**.

### Step 2: Create the Lakehouse
1. In the workspace, select **New item** > **Lakehouse**.
2. Name it `lh_northwind_bronze` and select **Create**.
3. In the Lakehouse explorer, notice the two areas: **Tables** (managed Delta tables) and **Files** (any files).

### Step 3: Upload the raw files
1. Hover over **Files**, select **...** > **New subfolder**, and name it `raw`.
2. Hover over `raw`, select **...** > **Upload** > **Upload files**.
3. Upload `northwind_orders.csv`, `northwind_products.csv` and `northwind_stores.csv`.

### Step 4: Run the notebook
1. Go back to the workspace and select **Import** > **Notebook**, then choose `notebooks/01_lakehouse_foundations.ipynb`.
2. Open the notebook and attach `lh_northwind_bronze` as the default Lakehouse.
3. Select **Run all**. The notebook reads the CSVs, fixes data types, writes `bronze_orders`, `bronze_products` and `bronze_stores`, builds revenue summaries, and shows `DESCRIBE HISTORY bronze_orders`.
4. Refresh the Lakehouse explorer and confirm the three tables appear under **Tables**.

### Step 5: Query with the SQL analytics endpoint
1. In the Lakehouse, switch from **Lakehouse** to **SQL analytics endpoint** (top right).
2. Select **New SQL query**.
3. Run the queries in `sql/01_sql_analytics_endpoint_queries.sql`: revenue by category, top stores, revenue by channel, monthly revenue.
4. Remember: the SQL analytics endpoint is read only. Writes with T-SQL belong in a Warehouse.

## Files in this folder

| File | Purpose |
|---|---|
| `notebooks/01_lakehouse_foundations.ipynb` | PySpark notebook: load, clean, write Delta tables, join, summarize, history |
| `sql/01_sql_analytics_endpoint_queries.sql` | T-SQL queries for the SQL analytics endpoint and read-only exam notes |
| `data/` | Synthetic sample data and its generator |
| `cheat_sheet.md` | Exam-ready foundations cheat sheet |
| `practice_questions.md` | 5 scenario questions with answers and rationale |
| `verify.py` | Local checks for data, notebook, SQL and privacy |

## Verify locally

```bash
python verify.py
```
