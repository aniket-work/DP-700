-- DP-700 Episode 09: OneLake Shortcuts, Mirroring and Choosing Data Stores and Tools
-- Step 2: query the internal OneLake shortcuts from the gold hub.
-- Run in: SQL analytics endpoint of lakehouse lh_northwind_gold_hub (workspace test-lab).
--
-- Expected shortcuts in lh_northwind_gold_hub (Tables section):
--   bronze_stores        -> lh_northwind_bronze  Tables/stores   (or Tables/bronze_stores)
--   wh_dim_store         -> wh_northwind_analytics dbo.dim_store
--   wh_fact_sales        -> wh_northwind_analytics dbo.fact_sales
--   wh_shortcut_probe    -> wh_northwind_analytics dbo.ep09_shortcut_probe
--
-- If your lakehouse is schema-enabled, the shortcuts live under the dbo schema and the
-- names below still work. If you chose different shortcut names, rename them here.
-- Live lab result: bronze_stores 12 rows, wh_dim_store 6 rows, wh_fact_sales 300 rows,
-- wh_shortcut_probe 3 rows. The warehouse baseline returned 0 rows for dim_store and fact_sales
-- because Episode 06 warehouse T-SQL RLS (sec.StoreRegionPolicy) is enforced by the warehouse SQL
-- engine, not in the OneLake Delta files that these shortcuts read.
-- The SQL analytics endpoint is read-only: shortcuts are queried, never written, from T-SQL.

-- 2a. Which tables does the gold hub expose? Shortcut tables appear like any other table.
SELECT TABLE_SCHEMA, TABLE_NAME, TABLE_TYPE
FROM INFORMATION_SCHEMA.TABLES
ORDER BY TABLE_SCHEMA, TABLE_NAME;

-- 2b. Shortcut to a Lakehouse table (internal OneLake shortcut, lakehouse to lakehouse)
SELECT COUNT(*) AS bronze_stores_rows
FROM bronze_stores;

SELECT TOP (20) *
FROM bronze_stores;

-- 2c. Shortcuts to Warehouse tables (internal OneLake shortcut, lakehouse to warehouse)
SELECT COUNT(*) AS wh_dim_store_rows
FROM wh_dim_store;

SELECT store_key, store_id, store_name, city, region, store_format
FROM wh_dim_store
ORDER BY store_key;

SELECT COUNT(*) AS wh_fact_sales_rows
FROM wh_fact_sales;

-- 2d. Join two shortcuts that point to two different warehouse tables.
--     No data was copied into the gold hub: every row is read from the warehouse.
SELECT s.store_name,
       s.region,
       COUNT(*)                 AS sale_lines,
       SUM(f.quantity)          AS units,
       SUM(f.sales_amount)      AS revenue
FROM wh_fact_sales AS f
INNER JOIN wh_dim_store AS s
        ON s.store_key = f.store_key
GROUP BY s.store_name, s.region
ORDER BY revenue DESC, s.store_name;

-- 2e. The probe shortcut, before the delete test in Demo 3
SELECT probe_id, store_name, note
FROM wh_shortcut_probe
ORDER BY probe_id;
