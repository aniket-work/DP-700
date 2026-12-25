/*
  DP-700 Episode 06: Security and Governance Part 2
  Lab 01: Row-Level Security (RLS) in the Warehouse wh_northwind_analytics (workspace test-lab).

  Scenario: Northwind Trail Outfitters. Each regional store manager may see only the stores
  and sales rows of their own region. Head office analysts see every region.

  Objects created:
    sec                              schema that holds the security objects
    sec.store_manager_access         mapping table: persona -> store_key (or ALL regions)
    sec.fn_rls_store_filter          inline table-valued function, WITH SCHEMABINDING (the predicate)
    sec.StoreRegionPolicy            security policy with FILTER PREDICATE on dbo.dim_store and dbo.fact_sales

  Prerequisites: dbo.dim_store and dbo.fact_sales from Episode 04 (warehouse/01_create_northwind_warehouse.sql).

  Exam facts verified against Microsoft Learn (Row-level security in Fabric Data Warehouse):
    * RLS uses CREATE SECURITY POLICY plus predicates written as inline table-valued functions.
    * Fabric supports FILTER predicates only (no BLOCK predicates).
    * Security policies apply to ALL users, including dbo. Workspace Admin, Member and Contributor
      are filtered too, unless the predicate itself lets them through.
    * To change the predicate function, drop the security policy first, then recreate it.
    * In the SQL analytics endpoint you cannot CREATE TABLE, but you can CREATE SCHEMA,
      CREATE FUNCTION and CREATE SECURITY POLICY.

  Demo trick: the predicate also reads SESSION_CONTEXT(N'nw_persona'). The signed-in demo account is a
  workspace Admin, so it is not in the mapping table. Setting the session context lets the Admin
  preview exactly what each persona sees, without a second login. Real users are matched by USER_NAME().

  The script is idempotent: it drops and recreates its own objects, so it can be run again safely.
*/

-- ---------------------------------------------------------------------------
-- 0. Clean start (policy first, because the function and mapping table are schema bound to it)
-- ---------------------------------------------------------------------------
DROP SECURITY POLICY IF EXISTS sec.StoreRegionPolicy;
GO
DROP FUNCTION IF EXISTS sec.fn_rls_store_filter;
GO
DROP TABLE IF EXISTS sec.store_manager_access;
GO

-- ---------------------------------------------------------------------------
-- 1. Inspect the source tables and the current identity
-- ---------------------------------------------------------------------------
SELECT USER_NAME() AS current_db_user, SUSER_SNAME() AS current_login;
GO

SELECT store_key, store_id, store_name, city, region
FROM dbo.dim_store
ORDER BY store_key;
GO

SELECT s.region, COUNT(*) AS sales_rows, SUM(f.sales_amount) AS sales_amount
FROM dbo.fact_sales AS f
JOIN dbo.dim_store AS s ON s.store_key = f.store_key
GROUP BY s.region
ORDER BY s.region;
GO

-- ---------------------------------------------------------------------------
-- 2. Security schema and mapping table
-- ---------------------------------------------------------------------------
IF SCHEMA_ID('sec') IS NULL
    EXEC('CREATE SCHEMA sec');
GO

CREATE TABLE sec.store_manager_access
(
    persona_name  VARCHAR(100) NOT NULL,   -- fictional Northwind persona, used by the SESSION_CONTEXT demo
    login_name    VARCHAR(200) NOT NULL,   -- the persona's Microsoft Entra sign-in name, matched by USER_NAME()
    store_key     INT          NOT NULL,   -- a store the persona may see; 0 means every store (head office)
    region_scope  VARCHAR(30)  NOT NULL
);
GO

-- Liam manages the West region (Banff and Vancouver). Aisha manages the East region (Montreal and Halifax).
-- Dana at head office sees every region (store_key 0 = all stores).
INSERT INTO sec.store_manager_access (persona_name, login_name, store_key, region_scope)
VALUES
    ('liam_west_manager',  'liam.west@northwind.example',  1, 'West'),
    ('liam_west_manager',  'liam.west@northwind.example',  2, 'West'),
    ('aisha_east_manager', 'aisha.east@northwind.example', 4, 'East'),
    ('aisha_east_manager', 'aisha.east@northwind.example', 5, 'East'),
    ('dana_hq_analyst',    'dana.hq@northwind.example',    0, 'ALL');
GO

SELECT persona_name, login_name, store_key, region_scope
FROM sec.store_manager_access
ORDER BY persona_name, store_key;
GO

-- ---------------------------------------------------------------------------
-- 3. Predicate: inline table-valued function WITH SCHEMABINDING
--    Returns a row when the caller may see @store_key.
-- ---------------------------------------------------------------------------
CREATE FUNCTION sec.fn_rls_store_filter(@store_key AS INT)
    RETURNS TABLE
WITH SCHEMABINDING
AS
RETURN
    SELECT 1 AS fn_rls_store_filter_result
    WHERE EXISTS
    (
        SELECT 1
        FROM sec.store_manager_access AS a
        WHERE (a.store_key = @store_key OR a.store_key = 0)
          AND (
                a.login_name = USER_NAME()
             OR a.persona_name = CAST(SESSION_CONTEXT(N'nw_persona') AS VARCHAR(100))
          )
    );
GO

-- ---------------------------------------------------------------------------
-- 4. Security policy: FILTER PREDICATE on both tables, STATE = ON
-- ---------------------------------------------------------------------------
CREATE SECURITY POLICY sec.StoreRegionPolicy
ADD FILTER PREDICATE sec.fn_rls_store_filter(store_key) ON dbo.dim_store,
ADD FILTER PREDICATE sec.fn_rls_store_filter(store_key) ON dbo.fact_sales
WITH (STATE = ON, SCHEMABINDING = ON);
GO

-- ---------------------------------------------------------------------------
-- 5. Verify
-- ---------------------------------------------------------------------------
-- 5a. Policy metadata
SELECT p.name AS policy_name, p.is_enabled, OBJECT_SCHEMA_NAME(pr.target_object_id) AS target_schema,
       OBJECT_NAME(pr.target_object_id) AS target_table, pr.predicate_type_desc, pr.operation_desc
FROM sys.security_policies AS p
JOIN sys.security_predicates AS pr ON pr.object_id = p.object_id
ORDER BY target_table;
GO

-- 5b. The signed-in Admin is NOT in the mapping table, so RLS filters the Admin too: expect 0 rows.
EXEC sys.sp_set_session_context @key = N'nw_persona', @value = NULL;
SELECT COUNT(*) AS dim_store_rows_admin_unmapped FROM dbo.dim_store;
SELECT COUNT(*) AS fact_sales_rows_admin_unmapped FROM dbo.fact_sales;
GO

-- 5c. Preview as Liam (West): expect 2 stores and only West sales rows.
EXEC sys.sp_set_session_context @key = N'nw_persona', @value = 'liam_west_manager';
SELECT CAST(SESSION_CONTEXT(N'nw_persona') AS VARCHAR(100)) AS preview_persona;
SELECT store_key, store_name, region FROM dbo.dim_store ORDER BY store_key;
SELECT s.region, COUNT(*) AS sales_rows, SUM(f.sales_amount) AS sales_amount
FROM dbo.fact_sales AS f
JOIN dbo.dim_store AS s ON s.store_key = f.store_key
GROUP BY s.region;
GO

-- 5d. Preview as Aisha (East): expect 2 stores (Montreal, Halifax) and only East sales rows.
EXEC sys.sp_set_session_context @key = N'nw_persona', @value = 'aisha_east_manager';
SELECT CAST(SESSION_CONTEXT(N'nw_persona') AS VARCHAR(100)) AS preview_persona;
SELECT store_key, store_name, region FROM dbo.dim_store ORDER BY store_key;
SELECT s.region, COUNT(*) AS sales_rows, SUM(f.sales_amount) AS sales_amount
FROM dbo.fact_sales AS f
JOIN dbo.dim_store AS s ON s.store_key = f.store_key
GROUP BY s.region;
GO

-- 5e. Preview as Dana (head office, store_key 0): expect all 6 stores and every region.
--     Live wh_northwind_analytics has 6 stores, including store 6 Calgary Downtown (West).
--     Liam sees the 2 mapped West stores (1 and 2). Aisha sees the 2 East stores (4 and 5).
EXEC sys.sp_set_session_context @key = N'nw_persona', @value = 'dana_hq_analyst';
SELECT CAST(SESSION_CONTEXT(N'nw_persona') AS VARCHAR(100)) AS preview_persona;
SELECT store_key, store_name, region FROM dbo.dim_store ORDER BY store_key;
SELECT s.region, COUNT(*) AS sales_rows, SUM(f.sales_amount) AS sales_amount
FROM dbo.fact_sales AS f
JOIN dbo.dim_store AS s ON s.store_key = f.store_key
GROUP BY s.region;
GO

-- 5f. Turn the policy off to prove the filter comes from the policy, then turn it back on.
ALTER SECURITY POLICY sec.StoreRegionPolicy WITH (STATE = OFF);
SELECT COUNT(*) AS dim_store_rows_policy_off FROM dbo.dim_store;
ALTER SECURITY POLICY sec.StoreRegionPolicy WITH (STATE = ON);
GO

-- Reset the demo session context.
EXEC sys.sp_set_session_context @key = N'nw_persona', @value = NULL;
GO

-- ---------------------------------------------------------------------------
-- 6. Optional production mapping for real users (run only after the users exist in Microsoft Entra ID)
-- ---------------------------------------------------------------------------
-- INSERT INTO sec.store_manager_access (persona_name, login_name, store_key, region_scope)
-- VALUES ('toronto_manager', 'toronto.manager@northwind.example', 3, 'Central');

-- ---------------------------------------------------------------------------
-- 7. Cleanup (optional): remove every RLS object created by this lab
-- ---------------------------------------------------------------------------
-- DROP SECURITY POLICY IF EXISTS sec.StoreRegionPolicy;
-- GO
-- DROP FUNCTION IF EXISTS sec.fn_rls_store_filter;
-- GO
-- DROP TABLE IF EXISTS sec.store_manager_access;
-- GO
-- DROP SCHEMA IF EXISTS sec;
-- GO
