/* =============================================================================
   DP-700 Episode 08: Loading Patterns, Full, Incremental, Dimensional Models and SCD
   Script 02: SCD Type 1 correction and SCD Type 2 history in the Warehouse
   Target   : Warehouse wh_northwind_analytics in workspace test-lab
   Scenario : Northwind Trail Outfitters. The flagship store Banff Trailhead is
              moved from the Mountain region to the West region on 2026-12-20.

   What this script proves
     1. Initial load of dbo.dim_store_scd2 with surrogate keys from ROW_NUMBER().
     2. SCD Type 1: a spelling fix overwrites the attribute in place. No new row,
        same surrogate key, no history kept.
     3. SCD Type 2: a region change expires the current row (effective_to set,
        is_current = 0) and inserts a new row with a new surrogate key,
        effective_from = change date, is_current = 1.
     4. A point in time join attaches every sale to the store version that was
        valid on the sale date, so historical revenue stays with Mountain.
     5. Re-running the change steps is idempotent (no duplicate versions).

   Fabric Data Warehouse notes (Microsoft Learn)
     - IDENTITY columns are supported (BIGINT IDENTITY) and are a natural choice
       for surrogate keys, but values can have gaps and are not guaranteed to be
       in insert order. This lab assigns surrogate keys with ROW_NUMBER() so the
       results are deterministic and easy to check. The Unknown member uses -1.
     - PRIMARY KEY is supported only as NONCLUSTERED NOT ENFORCED, and only added
       with ALTER TABLE. Foreign keys are NOT ENFORCED, so the load must check
       referential integrity itself.
   ============================================================================== */

-- ---------------------------------------------------------------------------
-- 0. Clean start (safe to re-run)
-- ---------------------------------------------------------------------------
DROP TABLE IF EXISTS dbo.dim_store_scd2;
DROP TABLE IF EXISTS dbo.stg_store_updates;
DROP TABLE IF EXISTS dbo.fact_store_sales;

CREATE TABLE dbo.dim_store_scd2
(
    store_sk        INT           NOT NULL,   -- surrogate key, one per version
    store_id        INT           NOT NULL,   -- natural (business) key
    store_name      VARCHAR(60)   NOT NULL,
    region          VARCHAR(30)   NOT NULL,   -- SCD Type 2 attribute
    store_tier      VARCHAR(20)   NOT NULL,   -- SCD Type 1 attribute
    attr_hash       VARCHAR(200)  NULL,       -- canonical string of tracked attributes
    effective_from  DATE          NOT NULL,
    effective_to    DATE          NOT NULL,   -- 9999-12-31 means open ended
    is_current      BIT           NOT NULL
);

-- Incoming store snapshot from the source system.
CREATE TABLE dbo.stg_store_updates
(
    store_id     INT          NOT NULL,
    store_name   VARCHAR(60)  NOT NULL,
    region       VARCHAR(30)  NOT NULL,
    store_tier   VARCHAR(20)  NOT NULL,
    change_date  DATE         NOT NULL,
    change_kind  VARCHAR(10)  NOT NULL    -- 'TYPE1' or 'TYPE2'
);

-- Sales at grain: one row per sale. Stores the natural store key so the
-- point in time lookup can find the version valid on the sale date.
CREATE TABLE dbo.fact_store_sales
(
    sale_id       INT            NOT NULL,
    sale_date     DATE           NOT NULL,
    store_id      INT            NOT NULL,
    sales_amount  DECIMAL(12, 2) NOT NULL
);

-- ---------------------------------------------------------------------------
-- 1. Initial load (dimension versions start on 2025-01-01)
--    Store 5 arrives with a spelling mistake on purpose: 'Kelowna Lak'.
--    Surrogate key -1 is the Unknown member used when a fact lookup fails.
-- ---------------------------------------------------------------------------
INSERT INTO dbo.dim_store_scd2
    (store_sk, store_id, store_name, region, store_tier, attr_hash, effective_from, effective_to, is_current)
VALUES (-1, -1, 'Unknown', 'Unknown', 'Unknown', NULL, '1900-01-01', '9999-12-31', 1);

INSERT INTO dbo.dim_store_scd2
    (store_sk, store_id, store_name, region, store_tier, attr_hash, effective_from, effective_to, is_current)
SELECT ROW_NUMBER() OVER (ORDER BY s.store_id) AS store_sk,
       s.store_id, s.store_name, s.region, s.store_tier,
       CONCAT(s.store_name, '|', s.region, '|', s.store_tier),
       '2025-01-01', '9999-12-31', 1
FROM (
    SELECT 1 AS store_id, 'Banff Trailhead'  AS store_name, 'Mountain' AS region, 'Flagship' AS store_tier
    UNION ALL SELECT 2, 'Canmore Riverside', 'Mountain', 'Standard'
    UNION ALL SELECT 3, 'Calgary Downtown',  'West',     'Flagship'
    UNION ALL SELECT 4, 'Edmonton North',    'North',    'Standard'
    UNION ALL SELECT 5, 'Kelowna Lak',       'Interior', 'Standard'
    UNION ALL SELECT 6, 'Vancouver Harbour', 'West',     'Standard'
) AS s;

-- Sales before and after the region move.
INSERT INTO dbo.fact_store_sales (sale_id, sale_date, store_id, sales_amount)
VALUES
    (1,  '2026-06-15', 1, 4200.00),
    (2,  '2026-09-10', 1, 3800.00),
    (3,  '2026-11-20', 1, 5100.00),
    (4,  '2026-12-05', 1, 2900.00),
    (5,  '2026-12-19', 1, 1500.00),   -- last sale before the move
    (6,  '2026-12-20', 1, 1800.00),   -- first sale on the move date: new version
    (7,  '2026-12-22', 1, 2200.00),
    (8,  '2026-12-24', 1, 2600.00),
    (9,  '2026-11-20', 2, 1700.00),
    (10, '2026-12-22', 3, 3300.00),
    (11, '2026-12-23', 5, 900.00),
    (12, '2026-12-24', 9, 450.00);   -- store 9 is not in the dimension yet

SELECT 'INITIAL' AS step, store_sk, store_id, store_name, region, store_tier, effective_from, effective_to, is_current
FROM dbo.dim_store_scd2
ORDER BY store_id, effective_from;

-- ---------------------------------------------------------------------------
-- 2. Stage the incoming changes
-- ---------------------------------------------------------------------------
INSERT INTO dbo.stg_store_updates (store_id, store_name, region, store_tier, change_date, change_kind)
VALUES
    (5, 'Kelowna Lake',     'Interior', 'Standard', '2026-12-18', 'TYPE1'),  -- spelling fix
    (1, 'Banff Trailhead',  'West',     'Flagship', '2026-12-20', 'TYPE2');  -- region move

-- Change detection by comparing the canonical attribute string: which current rows differ from the source?
SELECT 'CHANGES' AS step, u.store_id, d.store_name AS current_name, u.store_name AS incoming_name,
       d.region AS current_region, u.region AS incoming_region, u.change_kind
FROM dbo.stg_store_updates AS u
INNER JOIN dbo.dim_store_scd2 AS d
    ON d.store_id = u.store_id AND d.is_current = 1
WHERE d.attr_hash <> CONCAT(u.store_name, '|', u.region, '|', u.store_tier);

-- ---------------------------------------------------------------------------
-- 3. SCD Type 1: overwrite the corrected attribute in place
-- ---------------------------------------------------------------------------
UPDATE d
SET d.store_name = u.store_name,
    d.store_tier = u.store_tier,
    d.attr_hash  = CONCAT(u.store_name, '|', u.region, '|', u.store_tier)
FROM dbo.dim_store_scd2 AS d
INNER JOIN dbo.stg_store_updates AS u
    ON d.store_id = u.store_id
WHERE u.change_kind = 'TYPE1'
  AND d.store_name <> u.store_name;

SELECT 'AFTER TYPE 1' AS step, store_sk, store_id, store_name, region, effective_from, effective_to, is_current
FROM dbo.dim_store_scd2
WHERE store_id = 5;

-- ---------------------------------------------------------------------------
-- 4. SCD Type 2: expire the old version, then insert the new version
-- ---------------------------------------------------------------------------
-- Step 4a: expire the current row when a Type 2 attribute changed.
UPDATE d
SET d.effective_to = u.change_date,
    d.is_current   = 0
FROM dbo.dim_store_scd2 AS d
INNER JOIN dbo.stg_store_updates AS u
    ON d.store_id = u.store_id
WHERE u.change_kind = 'TYPE2'
  AND d.is_current = 1
  AND d.region <> u.region;

-- Step 4b: insert the new version with a new surrogate key, only if the store
-- has no current row (which is true right after 4a, and false on a re-run).
INSERT INTO dbo.dim_store_scd2
    (store_sk, store_id, store_name, region, store_tier, attr_hash, effective_from, effective_to, is_current)
SELECT (SELECT MAX(store_sk) FROM dbo.dim_store_scd2)
         + ROW_NUMBER() OVER (ORDER BY u.store_id) AS store_sk,
       u.store_id, u.store_name, u.region, u.store_tier,
       CONCAT(u.store_name, '|', u.region, '|', u.store_tier),
       u.change_date, '9999-12-31', 1
FROM dbo.stg_store_updates AS u
WHERE u.change_kind = 'TYPE2'
  AND NOT EXISTS (
      SELECT 1 FROM dbo.dim_store_scd2 AS d
      WHERE d.store_id = u.store_id AND d.is_current = 1
  );

-- ---------------------------------------------------------------------------
-- 5. Idempotent re-run of the Type 1 and Type 2 steps
-- ---------------------------------------------------------------------------
UPDATE d
SET d.store_name = u.store_name
FROM dbo.dim_store_scd2 AS d
INNER JOIN dbo.stg_store_updates AS u
    ON d.store_id = u.store_id
WHERE u.change_kind = 'TYPE1'
  AND d.store_name <> u.store_name;

UPDATE d
SET d.effective_to = u.change_date,
    d.is_current   = 0
FROM dbo.dim_store_scd2 AS d
INNER JOIN dbo.stg_store_updates AS u
    ON d.store_id = u.store_id
WHERE u.change_kind = 'TYPE2'
  AND d.is_current = 1
  AND d.region <> u.region;

INSERT INTO dbo.dim_store_scd2
    (store_sk, store_id, store_name, region, store_tier, attr_hash, effective_from, effective_to, is_current)
SELECT (SELECT MAX(store_sk) FROM dbo.dim_store_scd2)
         + ROW_NUMBER() OVER (ORDER BY u.store_id) AS store_sk,
       u.store_id, u.store_name, u.region, u.store_tier,
       CONCAT(u.store_name, '|', u.region, '|', u.store_tier),
       u.change_date, '9999-12-31', 1
FROM dbo.stg_store_updates AS u
WHERE u.change_kind = 'TYPE2'
  AND NOT EXISTS (
      SELECT 1 FROM dbo.dim_store_scd2 AS d
      WHERE d.store_id = u.store_id AND d.is_current = 1
  );

-- Expected: Banff Trailhead has exactly 2 versions, Kelowna Lake has 1 row.
SELECT 'DIMENSION' AS step, store_sk, store_id, store_name, region, store_tier, effective_from, effective_to, is_current
FROM dbo.dim_store_scd2
ORDER BY store_id, effective_from;

-- ---------------------------------------------------------------------------
-- 6. Point in time historical join
--    Each sale joins the version valid on its sale date:
--    effective_from <= sale_date < effective_to.
--    A sale whose store is missing gets the Unknown member (-1).
-- ---------------------------------------------------------------------------
SELECT f.sale_id, f.sale_date, f.store_id,
       COALESCE(d.store_sk, -1)          AS store_sk,
       COALESCE(d.store_name, 'Unknown') AS store_name,
       COALESCE(d.region, 'Unknown')     AS region_at_sale_date,
       f.sales_amount
FROM dbo.fact_store_sales AS f
LEFT JOIN dbo.dim_store_scd2 AS d
    ON d.store_id = f.store_id
   AND f.sale_date >= d.effective_from
   AND f.sale_date <  d.effective_to
ORDER BY f.sale_id;

-- Historical revenue by region as it was at the time of each sale.
-- Expected for Banff Trailhead: Mountain 17500.00 (5 sales), West 6600.00 (3 sales).
SELECT COALESCE(d.region, 'Unknown') AS region_at_sale_date,
       COUNT(*) AS sales,
       SUM(f.sales_amount) AS revenue
FROM dbo.fact_store_sales AS f
LEFT JOIN dbo.dim_store_scd2 AS d
    ON d.store_id = f.store_id
   AND f.sale_date >= d.effective_from
   AND f.sale_date <  d.effective_to
GROUP BY COALESCE(d.region, 'Unknown')
ORDER BY region_at_sale_date;

-- What SCD Type 1 would have shown instead: join only the current row.
-- All Banff Trailhead revenue (24100.00) would appear under West.
SELECT d.region AS current_region,
       COUNT(*) AS sales,
       SUM(f.sales_amount) AS revenue
FROM dbo.fact_store_sales AS f
INNER JOIN dbo.dim_store_scd2 AS d
    ON d.store_id = f.store_id
   AND d.is_current = 1
GROUP BY d.region
ORDER BY current_region;

-- Integrity check (foreign keys are NOT ENFORCED): sales with no dimension match.
SELECT COUNT(*) AS sales_on_unknown_member
FROM dbo.fact_store_sales AS f
WHERE NOT EXISTS (SELECT 1 FROM dbo.dim_store_scd2 AS d WHERE d.store_id = f.store_id);

-- Optional metadata constraints (documentation only, not enforced):
-- ALTER TABLE dbo.dim_store_scd2 ADD CONSTRAINT PK_dim_store_scd2 PRIMARY KEY NONCLUSTERED (store_sk) NOT ENFORCED;
