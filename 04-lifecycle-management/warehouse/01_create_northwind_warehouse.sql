/*
  DP-700 Episode 04: Lifecycle Management
  Step 1: create the Northwind Trail Outfitters analytics objects in the Warehouse wh_northwind_analytics.
  Run in the SQL query editor of wh_northwind_analytics, inside the workspace test-lab.
  The script is idempotent: it drops and recreates the objects, so it can be run again safely.
*/

-- Views and procedures first, because they depend on the tables.
DROP VIEW IF EXISTS dbo.vw_regional_kpi;
GO
DROP PROCEDURE IF EXISTS dbo.usp_load_dim_store;
GO
DROP TABLE IF EXISTS dbo.fact_sales;
GO
DROP TABLE IF EXISTS dbo.dim_product;
GO
DROP TABLE IF EXISTS dbo.dim_store;
GO

CREATE TABLE dbo.dim_store
(
    store_key    INT          NOT NULL,
    store_id     VARCHAR(10)  NOT NULL,
    store_name   VARCHAR(100) NOT NULL,
    city         VARCHAR(60)  NOT NULL,
    region       VARCHAR(30)  NOT NULL,
    store_format VARCHAR(20)  NOT NULL,
    opened_date  DATE         NOT NULL
);
GO

CREATE TABLE dbo.dim_product
(
    product_key  INT           NOT NULL,
    product_id   VARCHAR(10)   NOT NULL,
    product_name VARCHAR(120)  NOT NULL,
    category     VARCHAR(40)   NOT NULL,
    brand        VARCHAR(40)   NOT NULL,
    list_price   DECIMAL(10,2) NOT NULL
);
GO

CREATE TABLE dbo.fact_sales
(
    sale_id      BIGINT        NOT NULL,
    sale_date    DATE          NOT NULL,
    store_key    INT           NOT NULL,
    product_key  INT           NOT NULL,
    quantity     INT           NOT NULL,
    unit_price   DECIMAL(10,2) NOT NULL,
    discount_pct DECIMAL(5,2)  NOT NULL,
    sales_amount DECIMAL(12,2) NOT NULL,
    channel      VARCHAR(20)   NOT NULL
);
GO

-- Stored procedure: idempotent load (upsert) of the store dimension.
CREATE PROCEDURE dbo.usp_load_dim_store
    @store_key    INT,
    @store_id     VARCHAR(10),
    @store_name   VARCHAR(100),
    @city         VARCHAR(60),
    @region       VARCHAR(30),
    @store_format VARCHAR(20),
    @opened_date  DATE
AS
BEGIN
    IF EXISTS (SELECT 1 FROM dbo.dim_store WHERE store_key = @store_key)
    BEGIN
        UPDATE dbo.dim_store
        SET store_id = @store_id, store_name = @store_name, city = @city,
            region = @region, store_format = @store_format, opened_date = @opened_date
        WHERE store_key = @store_key;
    END
    ELSE
    BEGIN
        INSERT INTO dbo.dim_store (store_key, store_id, store_name, city, region, store_format, opened_date)
        VALUES (@store_key, @store_id, @store_name, @city, @region, @store_format, @opened_date);
    END
END;
GO

-- Seed the store dimension through the stored procedure.
EXEC dbo.usp_load_dim_store 1, 'S001', 'Northwind Banff Trailhead',    'Banff',     'West',    'Flagship', '2018-05-12';
EXEC dbo.usp_load_dim_store 2, 'S002', 'Northwind Vancouver Harbour',  'Vancouver', 'West',    'Standard', '2019-03-01';
EXEC dbo.usp_load_dim_store 3, 'S003', 'Northwind Toronto Queen',      'Toronto',   'Central', 'Flagship', '2017-09-20';
EXEC dbo.usp_load_dim_store 4, 'S004', 'Northwind Montreal Plateau',   'Montreal',  'East',    'Standard', '2020-06-15';
EXEC dbo.usp_load_dim_store 5, 'S005', 'Northwind Halifax Waterfront', 'Halifax',   'East',    'Outlet',   '2021-11-05';
GO

INSERT INTO dbo.dim_product (product_key, product_id, product_name, category, brand, list_price)
VALUES
    (1, 'P001', 'Trailblazer 45L Backpack', 'Packs',    'Northwind', 189.00),
    (2, 'P002', 'Summit Down Jacket',       'Apparel',  'Northwind', 249.00),
    (3, 'P003', 'Ridge Hiking Boots',       'Footwear', 'Northwind', 159.00),
    (4, 'P004', 'Cascade Water Filter',     'Camp',     'Northwind',  69.00),
    (5, 'P005', 'Aurora 2P Tent',           'Camp',     'Northwind', 329.00);
GO

-- Synthetic sales: 5 stores x 5 products x 12 days = 300 rows, generated deterministically.
WITH n AS (
    -- Explicit VALUES list: Fabric Warehouse does not support reading sys.objects here
    -- (Msg 15816: object that is not supported in distributed processing mode).
    SELECT d
    FROM (VALUES (1), (2), (3), (4), (5), (6), (7), (8), (9), (10), (11), (12)) AS days (d)
)
INSERT INTO dbo.fact_sales (sale_id, sale_date, store_key, product_key, quantity, unit_price, discount_pct, sales_amount, channel)
SELECT
    CAST(s.store_key * 10000 + p.product_key * 100 + n.d AS BIGINT)          AS sale_id,
    DATEADD(DAY, n.d - 1, CAST('2026-11-20' AS DATE))                        AS sale_date,
    s.store_key,
    p.product_key,
    1 + ((s.store_key * 3 + p.product_key * 5 + n.d) % 6)                    AS quantity,
    p.list_price                                                             AS unit_price,
    CAST(CASE WHEN n.d IN (5, 6, 7) THEN 20 ELSE 0 END AS DECIMAL(5,2))       AS discount_pct,
    CAST((1 + ((s.store_key * 3 + p.product_key * 5 + n.d) % 6)) * p.list_price
         * (1 - CASE WHEN n.d IN (5, 6, 7) THEN 0.20 ELSE 0 END) AS DECIMAL(12,2)) AS sales_amount,
    CASE WHEN n.d % 3 = 0 THEN 'Online' ELSE 'Store' END                     AS channel
FROM dbo.dim_store AS s
CROSS JOIN dbo.dim_product AS p
CROSS JOIN n;
GO

-- Regional KPI view, version 1 (the feature branch feature/store-kpi later adds units_sold and avg_basket).
CREATE VIEW dbo.vw_regional_kpi
AS
SELECT
    s.region,
    COUNT(DISTINCT s.store_key) AS store_count,
    COUNT_BIG(*)                AS transactions,
    SUM(f.sales_amount)         AS net_sales
FROM dbo.fact_sales AS f
INNER JOIN dbo.dim_store AS s
    ON f.store_key = s.store_key
GROUP BY s.region;
GO
