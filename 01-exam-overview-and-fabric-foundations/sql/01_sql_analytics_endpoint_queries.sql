-- DP-700 Episode 01: SQL analytics endpoint queries
-- Run these in the SQL analytics endpoint of the Lakehouse lh_northwind_bronze
-- after the notebook 01_lakehouse_foundations.ipynb has created the bronze_ tables.
-- Scenario: Northwind Trail Outfitters (fictional outdoor retailer).

-------------------------------------------------------------------------------
-- 1. Check that the Delta tables created by the notebook are visible
-------------------------------------------------------------------------------
SELECT TABLE_SCHEMA, TABLE_NAME, TABLE_TYPE
FROM INFORMATION_SCHEMA.TABLES
ORDER BY TABLE_NAME;

SELECT TOP 10 *
FROM bronze_orders
ORDER BY order_date;

-------------------------------------------------------------------------------
-- 2. Revenue by product category
-------------------------------------------------------------------------------
SELECT p.category,
       COUNT(DISTINCT o.order_id)  AS orders,
       SUM(o.quantity)            AS units_sold,
       CAST(SUM(o.sales_amount) AS DECIMAL(12,2)) AS revenue,
       CAST(SUM(o.quantity * (o.unit_price - p.unit_cost)) AS DECIMAL(12,2)) AS gross_margin_before_discount
FROM bronze_orders AS o
INNER JOIN bronze_products AS p
    ON o.product_id = p.product_id
GROUP BY p.category
ORDER BY revenue DESC;

-------------------------------------------------------------------------------
-- 3. Top stores by revenue
-------------------------------------------------------------------------------
SELECT TOP 5
       s.store_name,
       s.channel,
       s.region,
       COUNT(DISTINCT o.order_id) AS orders,
       CAST(SUM(o.sales_amount) AS DECIMAL(12,2)) AS revenue
FROM bronze_orders AS o
INNER JOIN bronze_stores AS s
    ON o.store_id = s.store_id
GROUP BY s.store_name, s.channel, s.region
ORDER BY revenue DESC;

-------------------------------------------------------------------------------
-- 4. Revenue by channel (retail stores vs e-commerce)
-------------------------------------------------------------------------------
SELECT s.channel,
       COUNT(DISTINCT o.order_id) AS orders,
       CAST(SUM(o.sales_amount) AS DECIMAL(12,2)) AS revenue,
       CAST(AVG(o.sales_amount) AS DECIMAL(12,2)) AS avg_order_value
FROM bronze_orders AS o
INNER JOIN bronze_stores AS s
    ON o.store_id = s.store_id
GROUP BY s.channel
ORDER BY revenue DESC;

-------------------------------------------------------------------------------
-- 5. Monthly revenue, to see the holiday peak
-------------------------------------------------------------------------------
SELECT YEAR(o.order_date)  AS order_year,
       MONTH(o.order_date) AS order_month,
       COUNT(DISTINCT o.order_id) AS orders,
       CAST(SUM(o.sales_amount) AS DECIMAL(12,2)) AS revenue
FROM bronze_orders AS o
GROUP BY YEAR(o.order_date), MONTH(o.order_date)
ORDER BY order_year, order_month;

-------------------------------------------------------------------------------
-- 6. Discount impact during the holiday season (November and December 2025)
-------------------------------------------------------------------------------
SELECT CASE WHEN o.discount_pct > 0 THEN 'Discounted' ELSE 'Full price' END AS price_type,
       COUNT(*) AS order_lines,
       CAST(SUM(o.sales_amount) AS DECIMAL(12,2)) AS revenue
FROM bronze_orders AS o
WHERE o.order_date >= '2025-11-01' AND o.order_date < '2026-01-01'
GROUP BY CASE WHEN o.discount_pct > 0 THEN 'Discounted' ELSE 'Full price' END;

-------------------------------------------------------------------------------
-- 7. Exam note: the SQL analytics endpoint is READ ONLY
-------------------------------------------------------------------------------
-- The following statements FAIL on the Lakehouse SQL analytics endpoint,
-- because it supports read-only T-SQL queries (SELECT) over Delta tables.
-- Do not run them in the demo; they are here to show the limitation.
--
--   INSERT INTO bronze_orders VALUES (...);          -- not supported
--   UPDATE bronze_orders SET quantity = 1;            -- not supported
--   DELETE FROM bronze_orders WHERE order_id = 'X';   -- not supported
--   CREATE TABLE gold_revenue AS SELECT ...;          -- not supported
--
-- To write data with T-SQL, use a Fabric Warehouse (full T-SQL DDL and DML).
-- To transform Lakehouse data, use a notebook (PySpark or Spark SQL),
-- a Dataflow Gen2, or a pipeline.
-- Views are a supported exception on the SQL analytics endpoint:
--
--   CREATE VIEW vw_revenue_by_category AS
--   SELECT p.category, SUM(o.sales_amount) AS revenue
--   FROM bronze_orders AS o
--   INNER JOIN bronze_products AS p ON o.product_id = p.product_id
--   GROUP BY p.category;
