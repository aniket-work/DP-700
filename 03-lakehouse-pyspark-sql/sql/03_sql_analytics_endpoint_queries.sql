-- DP-700 Episode 03: Lakehouse SQL analytics endpoint queries (T-SQL)
-- Run these in the SQL analytics endpoint of the Lakehouse lh_northwind_bronze,
-- after the notebook 03_lakehouse_delta_pyspark_sql.ipynb has created the new tables.
-- Scenario: Northwind Trail Outfitters (fictional outdoor retailer).
--
-- Key facts:
--   * The SQL analytics endpoint is created automatically with every Lakehouse.
--   * It reads the Delta tables in Tables/ and keeps its metadata in sync automatically
--     by reading the Delta transaction logs. There is no import or copy step.
--   * It is READ ONLY for table data: INSERT, UPDATE, DELETE, MERGE and CTAS on the
--     Lakehouse tables are not supported here. Use Spark (notebooks) to change data.
--   * You CAN create views, functions and stored procedures in the endpoint.
--   * Only Delta tables appear. CSV, JSON and Parquet files in Files/ do not.
--   * In a schema enabled Lakehouse the tables are in the dbo schema (dbo.table_name).

-------------------------------------------------------------------------------
-- 1. Which tables are visible to the SQL analytics endpoint?
-------------------------------------------------------------------------------
SELECT TABLE_SCHEMA, TABLE_NAME, TABLE_TYPE
FROM INFORMATION_SCHEMA.TABLES
ORDER BY TABLE_SCHEMA, TABLE_NAME;

-------------------------------------------------------------------------------
-- 2. Did cleansing work? One row per event, no missing device values
-------------------------------------------------------------------------------
SELECT COUNT(*)                          AS rows_silver,
       COUNT(DISTINCT event_id)          AS distinct_events,
       SUM(CASE WHEN device IS NULL THEN 1 ELSE 0 END) AS missing_device
FROM dbo.silver_web_events;

-- Compare with the raw Bronze table, which still contains the replayed duplicates
SELECT COUNT(*) AS rows_bronze, COUNT(DISTINCT event_id) AS distinct_events
FROM dbo.bronze_web_events;

-------------------------------------------------------------------------------
-- 3. Gold: net revenue and margin by region and channel
-------------------------------------------------------------------------------
SELECT region,
       channel,
       SUM(orders)       AS orders,
       SUM(units)        AS units,
       CAST(SUM(revenue) AS DECIMAL(14,2))     AS revenue,
       CAST(SUM(refunds) AS DECIMAL(14,2))     AS refunds,
       CAST(SUM(net_revenue) AS DECIMAL(14,2)) AS net_revenue,
       CAST(SUM(margin) AS DECIMAL(14,2))      AS margin
FROM dbo.gold_store_category_sales
GROUP BY region, channel
ORDER BY net_revenue DESC;

-------------------------------------------------------------------------------
-- 4. Gold: top categories per store with a window function
-------------------------------------------------------------------------------
SELECT store_name,
       category,
       net_revenue,
       RANK() OVER (PARTITION BY store_id ORDER BY net_revenue DESC) AS category_rank
FROM dbo.gold_store_category_sales
ORDER BY store_name, category_rank;

-------------------------------------------------------------------------------
-- 5. Gold: customer activity by loyalty tier
-------------------------------------------------------------------------------
SELECT loyalty_tier,
       COUNT(*)        AS customers,
       SUM(sessions)   AS sessions,
       SUM(page_views) AS page_views,
       SUM(add_to_carts) AS add_to_carts,
       SUM(purchases)  AS purchases,
       CAST(100.0 * SUM(purchases) / NULLIF(SUM(sessions), 0) AS DECIMAL(6,2)) AS purchases_per_100_sessions
FROM dbo.gold_customer_summary
GROUP BY loyalty_tier
ORDER BY purchases DESC;

-------------------------------------------------------------------------------
-- 6. Returns by reason (missing reasons were kept as NULL in Bronze)
-------------------------------------------------------------------------------
SELECT COALESCE(return_reason, 'Not recorded') AS return_reason,
       COUNT(*) AS returns,
       CAST(SUM(refund_amount) AS DECIMAL(12,2)) AS refund_total
FROM dbo.bronze_returns
GROUP BY COALESCE(return_reason, 'Not recorded')
ORDER BY returns DESC;

-------------------------------------------------------------------------------
-- 7. A T-SQL view: reusable business logic stored in the endpoint
-------------------------------------------------------------------------------
CREATE OR ALTER VIEW dbo.vw_region_net_sales
AS
SELECT region,
       SUM(net_revenue) AS net_revenue,
       SUM(margin)      AS margin
FROM dbo.gold_store_category_sales
GROUP BY region;
GO

SELECT *
FROM dbo.vw_region_net_sales
ORDER BY net_revenue DESC;

-------------------------------------------------------------------------------
-- 8. Read only check (expected to FAIL in the SQL analytics endpoint)
-------------------------------------------------------------------------------
-- The endpoint does not allow data changes to Lakehouse tables.
-- Uncomment to see the error, then comment it again.
-- INSERT INTO dbo.gold_customer_summary (customer_id) VALUES ('C9999');
--
-- To change Lakehouse table data, use a Spark notebook (PySpark or Spark SQL),
-- or copy the data into a Warehouse, where T-SQL can write.

-------------------------------------------------------------------------------
-- 9. Exam comparison
-------------------------------------------------------------------------------
-- Spark SQL (notebook)                 : reads AND writes Delta tables, Spark SQL dialect
-- SQL analytics endpoint (T-SQL)       : reads Delta tables, read only data, views allowed
-- Warehouse (T-SQL)                    : reads and writes, full T-SQL DML, multi table transactions
