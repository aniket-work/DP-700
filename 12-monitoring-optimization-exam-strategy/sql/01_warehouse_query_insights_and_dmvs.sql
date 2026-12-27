-- DP-700 Episode 12: Warehouse monitoring with Query Insights and DMVs
-- Warehouse: wh_northwind_analytics (workspace test-lab)
-- Run each block separately in a new SQL query.
-- Query Insights keeps about 30 days of completed query history.
-- Completed queries can take up to 15 minutes to appear in Query Insights.

-- ============================================================
-- 1. Generate a little query history (safe, read only)
--    These queries avoid dbo.dim_store and dbo.fact_sales, which can be filtered by the
--    Episode 06 row level security policy sec.StoreRegionPolicy.
-- ============================================================
SELECT TOP 20 * FROM dbo.fact_store_sales;

SELECT store_id, COUNT(*) AS SaleRows, SUM(sales_amount) AS SalesAmount
FROM dbo.fact_store_sales
GROUP BY store_id
ORDER BY SalesAmount DESC;

SELECT COUNT(*) AS OrderRows FROM dbo.fact_orders_incremental;

-- ============================================================
-- 2. queryinsights.exec_requests_history: one row per completed request
-- ============================================================
SELECT TOP 25
    distributed_statement_id,
    submit_time,
    start_time,
    end_time,
    total_elapsed_time_ms,
    status,
    command
FROM queryinsights.exec_requests_history
ORDER BY start_time DESC;

-- Slowest completed requests
SELECT TOP 10
    start_time,
    total_elapsed_time_ms,
    status,
    LEFT(command, 120) AS command_start
FROM queryinsights.exec_requests_history
ORDER BY total_elapsed_time_ms DESC;

-- Failed or canceled requests
SELECT start_time, status, total_elapsed_time_ms, LEFT(command, 120) AS command_start
FROM queryinsights.exec_requests_history
WHERE status <> 'Succeeded'
ORDER BY start_time DESC;

-- ============================================================
-- 3. queryinsights.long_running_queries: queries ranked by execution time
-- ============================================================
SELECT TOP 10 *
FROM queryinsights.long_running_queries
ORDER BY median_total_elapsed_time_ms DESC;

-- ============================================================
-- 4. queryinsights.frequently_run_queries: repeated query shapes
--    Queries with the same shape share a query hash, even when literals differ.
-- ============================================================
SELECT TOP 10 *
FROM queryinsights.frequently_run_queries
ORDER BY number_of_runs DESC;

-- ============================================================
-- 5. queryinsights.exec_sessions_history: completed sessions
-- ============================================================
SELECT TOP 10 *
FROM queryinsights.exec_sessions_history;

-- ============================================================
-- 6. Live DMVs: what is running right now
--    Member, Contributor and Viewer roles see only their own sessions and requests.
--    Only a workspace Admin can query sys.dm_exec_connections and run KILL.
-- ============================================================
SELECT session_id, login_time, status
FROM sys.dm_exec_sessions
ORDER BY login_time DESC;

SELECT request_id, session_id, start_time, status, command, total_elapsed_time
FROM sys.dm_exec_requests
WHERE status = 'running'
ORDER BY total_elapsed_time DESC;

-- Admin only: connections joined to sessions
-- SELECT c.connection_id, c.connect_time, s.session_id, s.login_time, s.status
-- FROM sys.dm_exec_connections AS c
-- INNER JOIN sys.dm_exec_sessions AS s ON c.session_id = s.session_id;

-- Admin only: stop a runaway session (cancels and rolls back the session).
-- Replace 101 with the session_id from sys.dm_exec_requests. Do not run it in the demo.
-- KILL 101;

-- ============================================================
-- 7. Statistics health for warehouse tuning
-- ============================================================
SELECT OBJECT_SCHEMA_NAME(s.object_id) AS schema_name,
       OBJECT_NAME(s.object_id) AS table_name,
       s.name AS stats_name,
       STATS_DATE(s.object_id, s.stats_id) AS last_updated
FROM sys.stats AS s
WHERE OBJECT_NAME(s.object_id) IN ('fact_store_sales', 'dim_store_scd2', 'fact_orders_incremental')
ORDER BY table_name, stats_name;

-- Manual statistics example (optional)
-- CREATE STATISTICS st_fact_store_sales_store_id ON dbo.fact_store_sales (store_id) WITH FULLSCAN;
-- UPDATE STATISTICS dbo.fact_store_sales (st_fact_store_sales_storekey) WITH FULLSCAN;
