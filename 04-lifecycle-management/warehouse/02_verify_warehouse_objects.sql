/*
  DP-700 Episode 04: Lifecycle Management
  Step 2: verify the Warehouse objects in wh_northwind_analytics (workspace test-lab).
  Run each query separately or all at once in the SQL query editor.
*/

-- 1. Which tables and views exist?
SELECT TABLE_SCHEMA, TABLE_NAME, TABLE_TYPE
FROM INFORMATION_SCHEMA.TABLES
WHERE TABLE_SCHEMA = 'dbo'
ORDER BY TABLE_TYPE, TABLE_NAME;

-- 2. Columns of the fact table
SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_SCHEMA = 'dbo' AND TABLE_NAME = 'fact_sales'
ORDER BY ORDINAL_POSITION;

-- 3. Stored procedures in the warehouse
SELECT ROUTINE_SCHEMA, ROUTINE_NAME, ROUTINE_TYPE
FROM INFORMATION_SCHEMA.ROUTINES
WHERE ROUTINE_SCHEMA = 'dbo'
ORDER BY ROUTINE_NAME;

-- 4. Row counts
SELECT 'dim_store' AS table_name, COUNT_BIG(*) AS row_count FROM dbo.dim_store
UNION ALL
SELECT 'dim_product', COUNT_BIG(*) FROM dbo.dim_product
UNION ALL
SELECT 'fact_sales', COUNT_BIG(*) FROM dbo.fact_sales;

-- 5. The regional KPI view
SELECT region, store_count, transactions, net_sales
FROM dbo.vw_regional_kpi
ORDER BY net_sales DESC;

-- 6. Run the upsert twice: the store count must stay 5 (idempotent).
EXEC dbo.usp_load_dim_store 5, 'S005', 'Northwind Halifax Waterfront', 'Halifax', 'East', 'Outlet', '2021-11-05';
EXEC dbo.usp_load_dim_store 6, 'S006', 'Northwind Calgary Downtown',   'Calgary', 'West', 'Standard', '2022-04-08';
SELECT COUNT_BIG(*) AS store_count_after_upsert FROM dbo.dim_store;

-- 7. Sales by channel and region
SELECT s.region, f.channel, SUM(f.sales_amount) AS net_sales
FROM dbo.fact_sales AS f
INNER JOIN dbo.dim_store AS s ON f.store_key = s.store_key
GROUP BY s.region, f.channel
ORDER BY s.region, f.channel;
