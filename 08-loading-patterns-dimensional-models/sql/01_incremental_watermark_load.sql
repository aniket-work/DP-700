/* =============================================================================
   DP-700 Episode 08: Loading Patterns, Full, Incremental, Dimensional Models and SCD
   Script 01: Incremental watermark load with an idempotent upsert
   Target   : Warehouse wh_northwind_analytics in workspace test-lab
   Scenario : Northwind Trail Outfitters loads store orders into a gold fact table.

   What this script proves
     1. Batch 1 is a full style first load: every source row newer than the
        starting watermark (1900-01-01) is staged and inserted.
     2. The watermark advances to the highest last_modified_ts that was loaded.
     3. Batch 2 is incremental: only rows newer than the stored watermark are
        staged, then upserted (UPDATE matched rows, INSERT new rows).
     4. Re-running Batch 2 changes nothing: the watermark returns no rows, and
        even a forced replay of the same batch leaves the fact table identical.

   Fabric Data Warehouse notes (Microsoft Learn)
     - MERGE is supported and generally available in Fabric Data Warehouse.
       This lab uses the explicit UPDATE + INSERT pattern, which is easy to read
       and works the same way; the equivalent MERGE is shown at the end.
     - DROP TABLE IF EXISTS keeps the script safe to re-run from a clean state.
   ============================================================================== */

-- ---------------------------------------------------------------------------
-- 0. Clean start (safe to re-run)
-- ---------------------------------------------------------------------------
DROP TABLE IF EXISTS dbo.src_orders;
DROP TABLE IF EXISTS dbo.etl_watermark;
DROP TABLE IF EXISTS dbo.stg_orders_batch;
DROP TABLE IF EXISTS dbo.fact_orders_incremental;
DROP TABLE IF EXISTS dbo.etl_load_audit;

-- Source system extract: order lines with the timestamp of their last change.
CREATE TABLE dbo.src_orders
(
    order_id          INT            NOT NULL,
    order_line        INT            NOT NULL,
    order_date        DATE           NOT NULL,
    store_id          INT            NOT NULL,
    product_sku       VARCHAR(20)    NOT NULL,
    quantity          INT            NOT NULL,
    sales_amount      DECIMAL(12, 2) NOT NULL,
    order_status      VARCHAR(20)    NOT NULL,
    last_modified_ts  DATETIME2(0)   NOT NULL,
    source_batch      INT            NOT NULL
);

-- Watermark control table: one row per load process.
CREATE TABLE dbo.etl_watermark
(
    pipeline_name    VARCHAR(60)   NOT NULL,
    last_loaded_ts   DATETIME2(0)  NOT NULL,   -- high watermark
    last_run_utc     DATETIME2(0)  NULL,
    rows_last_batch  INT           NULL
);

-- Staging table: holds only the delta extracted for the current run.
CREATE TABLE dbo.stg_orders_batch
(
    order_id          INT            NOT NULL,
    order_line        INT            NOT NULL,
    order_date        DATE           NOT NULL,
    store_id          INT            NOT NULL,
    product_sku       VARCHAR(20)    NOT NULL,
    quantity          INT            NOT NULL,
    sales_amount      DECIMAL(12, 2) NOT NULL,
    order_status      VARCHAR(20)    NOT NULL,
    last_modified_ts  DATETIME2(0)   NOT NULL,
    row_hash          VARCHAR(200)   NULL      -- canonical attribute string for change detection
);

-- Target fact table at grain: one row per order line.
CREATE TABLE dbo.fact_orders_incremental
(
    order_id          INT            NOT NULL,
    order_line        INT            NOT NULL,
    order_date        DATE           NOT NULL,
    store_id          INT            NOT NULL,
    product_sku       VARCHAR(20)    NOT NULL,
    quantity          INT            NOT NULL,
    sales_amount      DECIMAL(12, 2) NOT NULL,
    order_status      VARCHAR(20)    NOT NULL,
    last_modified_ts  DATETIME2(0)   NOT NULL,
    row_hash          VARCHAR(200)   NULL,
    loaded_batch      INT            NOT NULL
);

-- Small audit log so each run can be compared.
CREATE TABLE dbo.etl_load_audit
(
    run_no         INT           NOT NULL,
    run_label      VARCHAR(60)   NOT NULL,
    watermark_from DATETIME2(0)  NOT NULL,
    staged_rows    INT           NOT NULL,
    updated_rows   INT           NOT NULL,
    inserted_rows  INT           NOT NULL,
    fact_rows      INT           NOT NULL,
    watermark_to   DATETIME2(0)  NOT NULL
);

-- ---------------------------------------------------------------------------
-- 1. Seed the source extract and the watermark
--    Batch 1: 8 order lines modified on Dec 23 and Dec 24.
--    Batch 2: 4 new order lines on Dec 25, plus 2 changed lines from Batch 1
--             (order 1003 quantity corrected, order 1005 cancelled).
-- ---------------------------------------------------------------------------
INSERT INTO dbo.src_orders
    (order_id, order_line, order_date, store_id, product_sku, quantity, sales_amount, order_status, last_modified_ts, source_batch)
VALUES
    (1001, 1, '2026-12-23', 1, 'TENT-2P',   1, 249.00, 'Completed', '2026-12-23 09:05:00', 1),
    (1001, 2, '2026-12-23', 1, 'STOVE-MINI',2,  78.00, 'Completed', '2026-12-23 09:05:00', 1),
    (1002, 1, '2026-12-23', 2, 'PACK-45L',  1, 189.50, 'Completed', '2026-12-23 14:20:00', 1),
    (1003, 1, '2026-12-24', 3, 'BOOT-GTX',  1, 219.00, 'Completed', '2026-12-24 10:15:00', 1),
    (1004, 1, '2026-12-24', 1, 'JACKET-DS', 2, 318.00, 'Completed', '2026-12-24 11:40:00', 1),
    (1005, 1, '2026-12-24', 4, 'LANTERN',   3,  89.70, 'Completed', '2026-12-24 15:02:00', 1),
    (1006, 1, '2026-12-24', 2, 'MAP-ROCKY', 4,  39.60, 'Completed', '2026-12-24 16:30:00', 1),
    (1006, 2, '2026-12-24', 2, 'COMPASS',   1,  24.00, 'Completed', '2026-12-24 16:30:00', 1),
    -- Batch 2 changes to existing lines (same business key, newer last_modified_ts)
    (1003, 1, '2026-12-24', 3, 'BOOT-GTX',  2, 438.00, 'Completed', '2026-12-25 08:10:00', 2),
    (1005, 1, '2026-12-24', 4, 'LANTERN',   3,  89.70, 'Cancelled', '2026-12-25 08:45:00', 2),
    -- Batch 2 new lines
    (1007, 1, '2026-12-25', 1, 'PACK-45L',  2, 379.00, 'Completed', '2026-12-25 09:30:00', 2),
    (1008, 1, '2026-12-25', 3, 'TENT-4P',   1, 399.00, 'Completed', '2026-12-25 12:05:00', 2),
    (1008, 2, '2026-12-25', 3, 'SLEEP-BAG', 2, 258.00, 'Completed', '2026-12-25 12:05:00', 2),
    (1009, 1, '2026-12-25', 5, 'HEADLAMP',  3, 134.70, 'Completed', '2026-12-25 17:25:00', 2);

-- The source keeps history of changes as new versions of a line; the current
-- version of each line is the one with the newest last_modified_ts.

INSERT INTO dbo.etl_watermark (pipeline_name, last_loaded_ts, last_run_utc, rows_last_batch)
VALUES ('fact_orders_incremental', '1900-01-01 00:00:00', NULL, 0);

SELECT 'START' AS step, pipeline_name, last_loaded_ts FROM dbo.etl_watermark;

-- ---------------------------------------------------------------------------
-- 2. RUN 1: Batch 1 (first load)
--    Lookup watermark -> extract delta -> stage -> upsert -> advance watermark
-- ---------------------------------------------------------------------------
DECLARE @wm DATETIME2(0);
DECLARE @new_wm DATETIME2(0);
DECLARE @staged INT, @updated INT, @inserted INT;

SELECT @wm = last_loaded_ts
FROM dbo.etl_watermark
WHERE pipeline_name = 'fact_orders_incremental';

TRUNCATE TABLE dbo.stg_orders_batch;

-- Delta extract: latest version of each line changed after the watermark and
-- belonging to batches available so far (Batch 1 only on the first run).
INSERT INTO dbo.stg_orders_batch
    (order_id, order_line, order_date, store_id, product_sku, quantity, sales_amount, order_status, last_modified_ts, row_hash)
SELECT order_id, order_line, order_date, store_id, product_sku, quantity, sales_amount, order_status, last_modified_ts,
       CONCAT(store_id, '|', product_sku, '|', quantity, '|', sales_amount, '|', order_status)
FROM (
    SELECT s.*,
           ROW_NUMBER() OVER (PARTITION BY s.order_id, s.order_line ORDER BY s.last_modified_ts DESC) AS rn
    FROM dbo.src_orders AS s
    WHERE s.last_modified_ts > @wm
      AND s.source_batch <= 1
) AS d
WHERE d.rn = 1;

SELECT @staged = COUNT(*) FROM dbo.stg_orders_batch;
SELECT @new_wm = ISNULL(MAX(last_modified_ts), @wm) FROM dbo.stg_orders_batch;

-- Upsert step A: UPDATE matched rows whose content changed (hash differs).
UPDATE f
SET f.order_date       = s.order_date,
    f.store_id         = s.store_id,
    f.product_sku      = s.product_sku,
    f.quantity         = s.quantity,
    f.sales_amount     = s.sales_amount,
    f.order_status     = s.order_status,
    f.last_modified_ts = s.last_modified_ts,
    f.row_hash         = s.row_hash,
    f.loaded_batch     = 1
FROM dbo.fact_orders_incremental AS f
INNER JOIN dbo.stg_orders_batch AS s
    ON f.order_id = s.order_id AND f.order_line = s.order_line
WHERE f.row_hash <> s.row_hash;

SET @updated = @@ROWCOUNT;

-- Upsert step B: INSERT rows that do not exist yet.
INSERT INTO dbo.fact_orders_incremental
    (order_id, order_line, order_date, store_id, product_sku, quantity, sales_amount, order_status, last_modified_ts, row_hash, loaded_batch)
SELECT s.order_id, s.order_line, s.order_date, s.store_id, s.product_sku, s.quantity, s.sales_amount, s.order_status, s.last_modified_ts, s.row_hash, 1
FROM dbo.stg_orders_batch AS s
WHERE NOT EXISTS (
    SELECT 1 FROM dbo.fact_orders_incremental AS f
    WHERE f.order_id = s.order_id AND f.order_line = s.order_line
);

SET @inserted = @@ROWCOUNT;

-- Advance the watermark only after the upsert succeeded.
UPDATE dbo.etl_watermark
SET last_loaded_ts = @new_wm,
    last_run_utc = SYSUTCDATETIME(),
    rows_last_batch = @staged
WHERE pipeline_name = 'fact_orders_incremental'
  AND @staged > 0;

INSERT INTO dbo.etl_load_audit (run_no, run_label, watermark_from, staged_rows, updated_rows, inserted_rows, fact_rows, watermark_to)
SELECT 1, 'Batch 1 first load', @wm, @staged, @updated, @inserted, COUNT(*), @new_wm
FROM dbo.fact_orders_incremental;

-- Expected after Run 1: staged 8, updated 0, inserted 8, fact rows 8,
-- watermark 2026-12-24 16:30:00.
SELECT 'RUN 1' AS step, * FROM dbo.etl_load_audit WHERE run_no = 1;

-- ---------------------------------------------------------------------------
-- 3. RUN 2: Batch 2 (incremental load)
-- ---------------------------------------------------------------------------
SELECT @wm = last_loaded_ts
FROM dbo.etl_watermark
WHERE pipeline_name = 'fact_orders_incremental';

TRUNCATE TABLE dbo.stg_orders_batch;

INSERT INTO dbo.stg_orders_batch
    (order_id, order_line, order_date, store_id, product_sku, quantity, sales_amount, order_status, last_modified_ts, row_hash)
SELECT order_id, order_line, order_date, store_id, product_sku, quantity, sales_amount, order_status, last_modified_ts,
       CONCAT(store_id, '|', product_sku, '|', quantity, '|', sales_amount, '|', order_status)
FROM (
    SELECT s.*,
           ROW_NUMBER() OVER (PARTITION BY s.order_id, s.order_line ORDER BY s.last_modified_ts DESC) AS rn
    FROM dbo.src_orders AS s
    WHERE s.last_modified_ts > @wm
      AND s.source_batch <= 2
) AS d
WHERE d.rn = 1;

SELECT @staged = COUNT(*) FROM dbo.stg_orders_batch;
SELECT @new_wm = ISNULL(MAX(last_modified_ts), @wm) FROM dbo.stg_orders_batch;

UPDATE f
SET f.order_date       = s.order_date,
    f.store_id         = s.store_id,
    f.product_sku      = s.product_sku,
    f.quantity         = s.quantity,
    f.sales_amount     = s.sales_amount,
    f.order_status     = s.order_status,
    f.last_modified_ts = s.last_modified_ts,
    f.row_hash         = s.row_hash,
    f.loaded_batch     = 2
FROM dbo.fact_orders_incremental AS f
INNER JOIN dbo.stg_orders_batch AS s
    ON f.order_id = s.order_id AND f.order_line = s.order_line
WHERE f.row_hash <> s.row_hash;

SET @updated = @@ROWCOUNT;

INSERT INTO dbo.fact_orders_incremental
    (order_id, order_line, order_date, store_id, product_sku, quantity, sales_amount, order_status, last_modified_ts, row_hash, loaded_batch)
SELECT s.order_id, s.order_line, s.order_date, s.store_id, s.product_sku, s.quantity, s.sales_amount, s.order_status, s.last_modified_ts, s.row_hash, 2
FROM dbo.stg_orders_batch AS s
WHERE NOT EXISTS (
    SELECT 1 FROM dbo.fact_orders_incremental AS f
    WHERE f.order_id = s.order_id AND f.order_line = s.order_line
);

SET @inserted = @@ROWCOUNT;

UPDATE dbo.etl_watermark
SET last_loaded_ts = @new_wm,
    last_run_utc = SYSUTCDATETIME(),
    rows_last_batch = @staged
WHERE pipeline_name = 'fact_orders_incremental'
  AND @staged > 0;

INSERT INTO dbo.etl_load_audit (run_no, run_label, watermark_from, staged_rows, updated_rows, inserted_rows, fact_rows, watermark_to)
SELECT 2, 'Batch 2 incremental load', @wm, @staged, @updated, @inserted, COUNT(*), @new_wm
FROM dbo.fact_orders_incremental;

-- Expected after Run 2: staged 6 (2 changed + 4 new), updated 2, inserted 4,
-- fact rows 12, watermark 2026-12-25 17:25:00.
SELECT 'RUN 2' AS step, * FROM dbo.etl_load_audit WHERE run_no = 2;

-- ---------------------------------------------------------------------------
-- 4. RUN 3: Idempotent re-run of Batch 2 (watermark already advanced)
-- ---------------------------------------------------------------------------
SELECT @wm = last_loaded_ts
FROM dbo.etl_watermark
WHERE pipeline_name = 'fact_orders_incremental';

TRUNCATE TABLE dbo.stg_orders_batch;

INSERT INTO dbo.stg_orders_batch
    (order_id, order_line, order_date, store_id, product_sku, quantity, sales_amount, order_status, last_modified_ts, row_hash)
SELECT order_id, order_line, order_date, store_id, product_sku, quantity, sales_amount, order_status, last_modified_ts,
       CONCAT(store_id, '|', product_sku, '|', quantity, '|', sales_amount, '|', order_status)
FROM (
    SELECT s.*,
           ROW_NUMBER() OVER (PARTITION BY s.order_id, s.order_line ORDER BY s.last_modified_ts DESC) AS rn
    FROM dbo.src_orders AS s
    WHERE s.last_modified_ts > @wm
      AND s.source_batch <= 2
) AS d
WHERE d.rn = 1;

SELECT @staged = COUNT(*) FROM dbo.stg_orders_batch;
SELECT @new_wm = ISNULL(MAX(last_modified_ts), @wm) FROM dbo.stg_orders_batch;

UPDATE f
SET f.quantity = s.quantity, f.sales_amount = s.sales_amount, f.order_status = s.order_status,
    f.last_modified_ts = s.last_modified_ts, f.row_hash = s.row_hash
FROM dbo.fact_orders_incremental AS f
INNER JOIN dbo.stg_orders_batch AS s
    ON f.order_id = s.order_id AND f.order_line = s.order_line
WHERE f.row_hash <> s.row_hash;
SET @updated = @@ROWCOUNT;

INSERT INTO dbo.fact_orders_incremental
    (order_id, order_line, order_date, store_id, product_sku, quantity, sales_amount, order_status, last_modified_ts, row_hash, loaded_batch)
SELECT s.order_id, s.order_line, s.order_date, s.store_id, s.product_sku, s.quantity, s.sales_amount, s.order_status, s.last_modified_ts, s.row_hash, 3
FROM dbo.stg_orders_batch AS s
WHERE NOT EXISTS (
    SELECT 1 FROM dbo.fact_orders_incremental AS f
    WHERE f.order_id = s.order_id AND f.order_line = s.order_line
);
SET @inserted = @@ROWCOUNT;

INSERT INTO dbo.etl_load_audit (run_no, run_label, watermark_from, staged_rows, updated_rows, inserted_rows, fact_rows, watermark_to)
SELECT 3, 'Batch 2 re-run (idempotent)', @wm, @staged, @updated, @inserted, COUNT(*), @new_wm
FROM dbo.fact_orders_incremental;

-- Expected after Run 3: staged 0, updated 0, inserted 0, fact rows still 12.
SELECT 'RUN 3' AS step, * FROM dbo.etl_load_audit WHERE run_no = 3;

-- ---------------------------------------------------------------------------
-- 5. RUN 4: Forced replay. Pretend the watermark was lost and Batch 2 is
--    staged again. The upsert itself is idempotent: matched rows have the same
--    hash, so nothing is updated, and no new keys exist, so nothing is inserted.
-- ---------------------------------------------------------------------------
TRUNCATE TABLE dbo.stg_orders_batch;

INSERT INTO dbo.stg_orders_batch
    (order_id, order_line, order_date, store_id, product_sku, quantity, sales_amount, order_status, last_modified_ts, row_hash)
SELECT order_id, order_line, order_date, store_id, product_sku, quantity, sales_amount, order_status, last_modified_ts,
       CONCAT(store_id, '|', product_sku, '|', quantity, '|', sales_amount, '|', order_status)
FROM (
    SELECT s.*,
           ROW_NUMBER() OVER (PARTITION BY s.order_id, s.order_line ORDER BY s.last_modified_ts DESC) AS rn
    FROM dbo.src_orders AS s
    WHERE s.last_modified_ts > '2026-12-24 16:30:00'
      AND s.source_batch <= 2
) AS d
WHERE d.rn = 1;

SELECT @staged = COUNT(*) FROM dbo.stg_orders_batch;

UPDATE f
SET f.quantity = s.quantity, f.sales_amount = s.sales_amount, f.order_status = s.order_status,
    f.last_modified_ts = s.last_modified_ts, f.row_hash = s.row_hash
FROM dbo.fact_orders_incremental AS f
INNER JOIN dbo.stg_orders_batch AS s
    ON f.order_id = s.order_id AND f.order_line = s.order_line
WHERE f.row_hash <> s.row_hash;
SET @updated = @@ROWCOUNT;

INSERT INTO dbo.fact_orders_incremental
    (order_id, order_line, order_date, store_id, product_sku, quantity, sales_amount, order_status, last_modified_ts, row_hash, loaded_batch)
SELECT s.order_id, s.order_line, s.order_date, s.store_id, s.product_sku, s.quantity, s.sales_amount, s.order_status, s.last_modified_ts, s.row_hash, 4
FROM dbo.stg_orders_batch AS s
WHERE NOT EXISTS (
    SELECT 1 FROM dbo.fact_orders_incremental AS f
    WHERE f.order_id = s.order_id AND f.order_line = s.order_line
);
SET @inserted = @@ROWCOUNT;

INSERT INTO dbo.etl_load_audit (run_no, run_label, watermark_from, staged_rows, updated_rows, inserted_rows, fact_rows, watermark_to)
SELECT 4, 'Forced replay of Batch 2', '2026-12-24 16:30:00', @staged, @updated, @inserted, COUNT(*),
       (SELECT last_loaded_ts FROM dbo.etl_watermark WHERE pipeline_name = 'fact_orders_incremental')
FROM dbo.fact_orders_incremental;

-- Expected after Run 4: staged 6, updated 0, inserted 0, fact rows still 12.

-- ---------------------------------------------------------------------------
-- 6. Results
-- ---------------------------------------------------------------------------
SELECT run_no, run_label, watermark_from, staged_rows, updated_rows, inserted_rows, fact_rows, watermark_to
FROM dbo.etl_load_audit
ORDER BY run_no;

SELECT order_id, order_line, order_date, store_id, product_sku, quantity, sales_amount, order_status, last_modified_ts, loaded_batch
FROM dbo.fact_orders_incremental
ORDER BY order_id, order_line;

-- Duplicate check: must return 0 rows.
SELECT order_id, order_line, COUNT(*) AS copies
FROM dbo.fact_orders_incremental
GROUP BY order_id, order_line
HAVING COUNT(*) > 1;

SELECT pipeline_name, last_loaded_ts AS high_watermark, rows_last_batch
FROM dbo.etl_watermark;

/* ---------------------------------------------------------------------------
   Equivalent upsert with MERGE (generally available in Fabric Data Warehouse):

   MERGE dbo.fact_orders_incremental AS f
   USING dbo.stg_orders_batch AS s
      ON f.order_id = s.order_id AND f.order_line = s.order_line
   WHEN MATCHED AND f.row_hash <> s.row_hash THEN
       UPDATE SET f.quantity = s.quantity,
                  f.sales_amount = s.sales_amount,
                  f.order_status = s.order_status,
                  f.last_modified_ts = s.last_modified_ts,
                  f.row_hash = s.row_hash
   WHEN NOT MATCHED BY TARGET THEN
       INSERT (order_id, order_line, order_date, store_id, product_sku, quantity,
               sales_amount, order_status, last_modified_ts, row_hash, loaded_batch)
       VALUES (s.order_id, s.order_line, s.order_date, s.store_id, s.product_sku, s.quantity,
               s.sales_amount, s.order_status, s.last_modified_ts, s.row_hash, 2);

   Full load alternative: for a small table, truncate and reload instead.
       TRUNCATE TABLE dbo.fact_orders_incremental;
       INSERT INTO dbo.fact_orders_incremental (...) SELECT ... FROM dbo.src_orders;
   A full reload is simple but reprocesses every row and loses nothing only if
   the source still holds the complete history.
   --------------------------------------------------------------------------- */
