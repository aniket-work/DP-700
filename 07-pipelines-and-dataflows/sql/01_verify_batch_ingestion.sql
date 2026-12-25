-- DP-700 Episode 07: verify batch ingestion for Northwind Trail Outfitters
-- Workspace: test-lab
-- Lakehouse: lh_northwind_bronze (query it through its SQL analytics endpoint, or by three-part name)
-- Warehouse: wh_northwind_analytics
--
-- Expected results after the lab:
--   bronze_daily_orders        : 24 rows (12 rows from each daily file, raw, all text as landed by Copy activity)
--   silver_daily_orders_clean  : 17 rows (Dataflow Gen2 removed 5 invalid rows and 2 duplicate rows)
-- scripts/ingestion_selector_and_validator.py prints the same expected counts offline.

-- 1. Row counts
SELECT 'bronze_daily_orders' AS table_name, COUNT(*) AS row_count
FROM lh_northwind_bronze.dbo.bronze_daily_orders
UNION ALL
SELECT 'silver_daily_orders_clean', COUNT(*)
FROM lh_northwind_bronze.dbo.silver_daily_orders_clean;

-- 2. Rows per source day in bronze
SELECT order_date, COUNT(*) AS rows_landed
FROM lh_northwind_bronze.dbo.bronze_daily_orders
GROUP BY order_date
ORDER BY order_date;

-- 3. Data quality checks on the bronze table (what the Dataflow Gen2 cleansing fixes)
SELECT
    SUM(CASE WHEN LTRIM(RTRIM(order_date)) = '' OR order_date IS NULL THEN 1 ELSE 0 END) AS missing_order_date,
    SUM(CASE WHEN TRY_CAST(quantity AS INT) IS NULL THEN 1 ELSE 0 END)                  AS quantity_not_a_number,
    SUM(CASE WHEN TRY_CAST(quantity AS INT) <= 0 THEN 1 ELSE 0 END)                     AS quantity_not_positive,
    SUM(CASE WHEN TRY_CAST(unit_price AS DECIMAL(10, 2)) IS NULL THEN 1 ELSE 0 END)     AS price_not_a_number,
    SUM(CASE WHEN store_name <> LTRIM(RTRIM(store_name)) THEN 1 ELSE 0 END)             AS store_name_with_padding
FROM lh_northwind_bronze.dbo.bronze_daily_orders;

-- 4. Duplicate order IDs in bronze
SELECT order_id, COUNT(*) AS copies
FROM lh_northwind_bronze.dbo.bronze_daily_orders
GROUP BY order_id
HAVING COUNT(*) > 1;

-- 5. Cleansed result: casing and whitespace fixed, one row per order
SELECT order_id, order_date, store_name, product_name, channel, quantity, unit_price, line_amount
FROM lh_northwind_bronze.dbo.silver_daily_orders_clean
ORDER BY order_date, order_id;

-- 6. Sales by store from the cleansed table
SELECT store_name, COUNT(*) AS orders, SUM(line_amount) AS sales_amount
FROM lh_northwind_bronze.dbo.silver_daily_orders_clean
GROUP BY store_name
ORDER BY sales_amount DESC;

-- 7. T-SQL COPY INTO reference (Warehouse only: COPY INTO is a Warehouse statement, not a Lakehouse SQL endpoint statement)
-- COPY INTO appends rows. It is the highest throughput T-SQL ingestion option for the Warehouse.
-- The OneLake path contains the workspace ID and the lakehouse item ID; copy them from the
-- lakehouse URL in the browser, and never paste them into shared notes or recordings.
/*
USE wh_northwind_analytics;

CREATE TABLE dbo.bronze_daily_orders_wh
(
    order_id        VARCHAR(20)   NULL,
    order_date      VARCHAR(10)   NULL,
    store_id        VARCHAR(10)   NULL,
    store_name      VARCHAR(60)   NULL,
    product_sku     VARCHAR(20)   NULL,
    product_name    VARCHAR(60)   NULL,
    quantity        VARCHAR(10)   NULL,
    unit_price      VARCHAR(12)   NULL,
    channel         VARCHAR(12)   NULL,
    customer_email  VARCHAR(120)  NULL
);

COPY INTO dbo.bronze_daily_orders_wh
FROM 'https://onelake.dfs.fabric.microsoft.com/<workspace-id>/<lakehouse-id>/Files/raw/daily_orders/*.csv'
WITH (
    FILE_TYPE = 'CSV',
    FIRSTROW = 2,
    FIELDTERMINATOR = ',',
    ROWTERMINATOR = '\n'
);

SELECT COUNT(*) AS warehouse_rows FROM dbo.bronze_daily_orders_wh;
*/
