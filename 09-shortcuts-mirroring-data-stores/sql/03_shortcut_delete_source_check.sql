-- DP-700 Episode 09: OneLake Shortcuts, Mirroring and Choosing Data Stores and Tools
-- Step 3: after the shortcut wh_shortcut_probe is deleted in lh_northwind_gold_hub,
--         prove that the SOURCE table in the warehouse is untouched.
-- Run in: warehouse wh_northwind_analytics (workspace test-lab), new SQL query.
--
-- Rule: deleting a shortcut deletes only the shortcut object (the pointer).
--       The data in the shortcut target stays unchanged.
--       The reverse is not true: if the target is moved, renamed or deleted, the shortcut breaks.

SELECT 'dbo.ep09_shortcut_probe after shortcut delete' AS check_name, COUNT(*) AS row_count
FROM dbo.ep09_shortcut_probe;

SELECT probe_id, store_name, note
FROM dbo.ep09_shortcut_probe
ORDER BY probe_id;

-- The other source tables are unchanged as well.
SELECT 'dbo.dim_store' AS source_table, COUNT(*) AS row_count FROM dbo.dim_store;
SELECT 'dbo.fact_sales' AS source_table, COUNT(*) AS row_count FROM dbo.fact_sales;

-- Optional clean-up once the recording is finished (removes only the probe table):
-- DROP TABLE IF EXISTS dbo.ep09_shortcut_probe;
