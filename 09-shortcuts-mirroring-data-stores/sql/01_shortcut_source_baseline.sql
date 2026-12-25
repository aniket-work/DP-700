-- DP-700 Episode 09: OneLake Shortcuts, Mirroring and Choosing Data Stores and Tools
-- Step 1: baseline of the SOURCE tables, before any shortcut is created.
-- Run in: warehouse wh_northwind_analytics (workspace test-lab), new SQL query.
--
-- These tables are the shortcut TARGETS for the gold hub lakehouse lh_northwind_gold_hub.
-- Record the row counts.
-- Live lab note: if the Episode 06 policy sec.StoreRegionPolicy is still STATE = ON, dim_store and
-- fact_sales return 0 rows here, because warehouse T-SQL RLS filters callers not mapped in
-- sec.store_manager_access. The shortcuts in 02 read the OneLake Delta files and returned 6 and 300 rows. After the shortcuts are created, and again after a shortcut is
-- deleted, the same counts must come back: a shortcut never copies or owns the data.

-- 1a. Warehouse source tables (Episode 04 star schema)
SELECT 'wh_northwind_analytics.dbo.dim_store' AS source_table, COUNT(*) AS row_count
FROM dbo.dim_store;

SELECT 'wh_northwind_analytics.dbo.fact_sales' AS source_table, COUNT(*) AS row_count
FROM dbo.fact_sales;

-- 1b. Store dimension as it stands today
SELECT store_key, store_id, store_name, city, region, store_format
FROM dbo.dim_store
ORDER BY store_key;

-- 1c. Sales by store, joined inside the warehouse (the same join will run
--     later through shortcuts in the gold hub, with zero data copies)
SELECT s.store_name,
       s.region,
       COUNT(*)                 AS sale_lines,
       SUM(f.quantity)          AS units,
       SUM(f.sales_amount)      AS revenue
FROM dbo.fact_sales AS f
INNER JOIN dbo.dim_store AS s
        ON s.store_key = f.store_key
GROUP BY s.store_name, s.region
ORDER BY revenue DESC, s.store_name;

-- 1d. A small disposable probe table. Demo 3 creates a shortcut to it, deletes that
--     shortcut, and proves this table is untouched. It is safe to drop at the end.
DROP TABLE IF EXISTS dbo.ep09_shortcut_probe;

CREATE TABLE dbo.ep09_shortcut_probe
(
    probe_id    INT          NOT NULL,
    store_name  VARCHAR(100) NOT NULL,
    note        VARCHAR(100) NOT NULL
);

INSERT INTO dbo.ep09_shortcut_probe (probe_id, store_name, note)
VALUES
    (1, 'Banff Trailhead',   'probe row kept after shortcut delete'),
    (2, 'Canmore Riverside', 'probe row kept after shortcut delete'),
    (3, 'Calgary Downtown',  'probe row kept after shortcut delete');

SELECT 'dbo.ep09_shortcut_probe' AS source_table, COUNT(*) AS row_count
FROM dbo.ep09_shortcut_probe;
