-- Episode 05: Verify Item-Level Permissions on wh_northwind_analytics
-- Run inside Fabric Warehouse (wh_northwind_analytics) or Lakehouse SQL Analytics Endpoint

-- 1. Inspect current executing identity and database roles
SELECT
    SUSER_SNAME() AS current_login,
    USER_NAME()   AS current_db_user;

-- 2. Inspect effective permissions on the database
SELECT permission_name
FROM sys.fn_my_permissions(NULL, 'DATABASE')
ORDER BY permission_name;

-- 3. Create a curated, non-PII view for external auditors (Read-only + explicit GRANT)
CREATE OR ALTER VIEW dbo.vw_store_sales_audit AS
SELECT
    sale_id,
    sale_date,
    store_key,
    product_key,
    quantity,
    sales_amount,
    channel
FROM dbo.fact_sales
WHERE sale_date >= '2025-01-01';
GO

-- 4. Verify the curated audit view returns rows
SELECT TOP 100
    sale_id,
    sale_date,
    store_key,
    product_key,
    quantity,
    sales_amount,
    channel
FROM dbo.vw_store_sales_audit
ORDER BY sale_date DESC;

-- 5. Example least-privilege T-SQL grant for an auditor who was shared with Read (CONNECT) only:
--    (Do NOT grant ReadData if you want the user restricted to a single view!)
-- GRANT SELECT ON OBJECT::dbo.vw_store_sales_audit TO [maya_patel@northwind-example.invalid];

-- 6. Verify existing explicit object-level grants in the Warehouse
SELECT
    dp.name              AS principal_name,
    dp.type_desc         AS principal_type,
    perm.permission_name,
    perm.state_desc,
    OBJECT_NAME(perm.major_id) AS object_name
FROM sys.database_permissions AS perm
JOIN sys.database_principals  AS dp
  ON perm.grantee_principal_id = dp.principal_id
WHERE perm.major_id > 0
ORDER BY dp.name, object_name;
