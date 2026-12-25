/*
  DP-700 Episode 06: Security and Governance Part 2
  Lab 02: Column-Level Security (CLS), Object-Level Security (OLS) and Dynamic Data Masking (DDM)
  in the Warehouse wh_northwind_analytics (workspace test-lab).

  Scenario: Northwind Trail Outfitters customer table. Store analysts may see loyalty tier and region,
  but not customer names, email addresses, phone numbers or birth dates. Marketing sees masked contact
  details. The external auditor must not see the customer table at all.

  Objects created:
    dbo.dim_customer_protected     synthetic customers with masked columns
    nw_store_analysts              custom SQL role: CLS (SELECT on non-sensitive columns only)
    nw_marketing_readers           custom SQL role: reads masked values, no UNMASK
    nw_support_unmask              custom SQL role: GRANT UNMASK
    nw_external_auditors           custom SQL role: OLS (DENY SELECT on the customer table)

  Custom database roles are used because explicit user creation is not supported in Fabric Warehouse
  (GRANT or DENY creates the database user automatically) and because roles keep the demo
  independent of any real account. Granting to roles is also the Microsoft Learn recommendation.

  Exam facts verified against Microsoft Learn:
    * CLS: GRANT SELECT ON schema.table (col1, col2) TO [principal]; a query touching another column fails (Msg 230).
    * OLS: GRANT, REVOKE and DENY on tables, views, schemas (GRANT SELECT ON SCHEMA::name). DENY overrides GRANT.
    * DDM: MASKED WITH (FUNCTION = 'default()' | 'email()' | 'partial(prefix,"padding",suffix)' | 'random(start, end)').
    * DDM does not change stored data. It is not encryption, and users with query access can infer values
      with WHERE clauses, so combine it with CLS and RLS.
    * UNMASK lets a user read unmasked values. CONTROL includes UNMASK, and workspace Admin, Member and
      Contributor have CONTROL, so they see unmasked data by default.
    * DENY UNMASK blocks unmasked reads even for a user who was granted UNMASK through a role.

  The script is idempotent: it drops and recreates its own objects, so it can be run again safely.
*/

-- ---------------------------------------------------------------------------
-- 0. Clean start
-- ---------------------------------------------------------------------------
DROP VIEW IF EXISTS dbo.vw_customer_loyalty_summary;
GO
DROP TABLE IF EXISTS dbo.dim_customer_protected;
GO

-- ---------------------------------------------------------------------------
-- 1. Protected customer table with three masking functions
-- ---------------------------------------------------------------------------
CREATE TABLE dbo.dim_customer_protected
(
    customer_key   INT          NOT NULL,
    full_name      VARCHAR(100) MASKED WITH (FUNCTION = 'partial(1,"XXXX",1)') NULL,
    email          VARCHAR(120) MASKED WITH (FUNCTION = 'email()') NULL,
    phone          VARCHAR(20)  MASKED WITH (FUNCTION = 'partial(0,"XXXXXX",4)') NULL,
    birth_date     DATE         MASKED WITH (FUNCTION = 'default()') NULL,
    loyalty_points INT          MASKED WITH (FUNCTION = 'random(1, 500)') NULL,
    loyalty_tier   VARCHAR(20)  NOT NULL,
    home_region    VARCHAR(30)  NOT NULL
);
GO

-- Synthetic customers only. Every address uses the reserved example domain.
INSERT INTO dbo.dim_customer_protected
    (customer_key, full_name, email, phone, birth_date, loyalty_points, loyalty_tier, home_region)
VALUES
    (1, 'Nora Fielding',  'nora.fielding@example.com',  '604-555-0142', '1988-04-12', 420, 'Gold',   'West'),
    (2, 'Owen Hartwell',  'owen.hartwell@example.com',  '778-555-0188', '1992-11-03', 150, 'Silver', 'West'),
    (3, 'Priyanka Shah',  'priyanka.shah@example.com',  '416-555-0119', '1985-07-29', 980, 'Gold',   'Central'),
    (4, 'Marc Lefevre',   'marc.lefevre@example.com',   '514-555-0173', '1979-01-17', 60,  'Bronze', 'East'),
    (5, 'Julia MacLeod',  'julia.macleod@example.com',  '902-555-0164', '1995-09-08', 310, 'Silver', 'East'),
    (6, 'Tomas Alvarez',  'tomas.alvarez@example.com',  '647-555-0135', '1990-02-25', 745, 'Gold',   'Central');
GO

-- ---------------------------------------------------------------------------
-- 2. Custom SQL roles (idempotent)
-- ---------------------------------------------------------------------------
-- Fabric Warehouse rejects DATABASE_PRINCIPAL_ID (Msg 15871). Check sys.database_principals instead.
-- Each CREATE ROLE is its own batch: GO ends the batch before the next statement.
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'nw_store_analysts')
    CREATE ROLE nw_store_analysts;
GO
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'nw_marketing_readers')
    CREATE ROLE nw_marketing_readers;
GO
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'nw_support_unmask')
    CREATE ROLE nw_support_unmask;
GO
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'nw_external_auditors')
    CREATE ROLE nw_external_auditors;
GO

-- ---------------------------------------------------------------------------
-- 3. Column-Level Security: analysts may read only non-sensitive columns
-- ---------------------------------------------------------------------------
GRANT SELECT ON dbo.dim_customer_protected (customer_key, loyalty_tier, home_region) TO nw_store_analysts;
-- Belt and braces: explicitly deny the sensitive columns. DENY overrides any GRANT.
DENY SELECT ON dbo.dim_customer_protected (email, phone, birth_date) TO nw_store_analysts;
GO

-- ---------------------------------------------------------------------------
-- 4. Dynamic Data Masking readers and UNMASK
-- ---------------------------------------------------------------------------
GRANT SELECT ON dbo.dim_customer_protected TO nw_marketing_readers;
GRANT SELECT ON dbo.dim_customer_protected TO nw_support_unmask;
GRANT UNMASK ON dbo.dim_customer_protected TO nw_support_unmask;
-- Example of taking unmasking away again:
-- DENY UNMASK ON dbo.dim_customer_protected TO nw_support_unmask;
GO

-- ---------------------------------------------------------------------------
-- 5. Object-Level Security: the external auditor gets a summary view, never the customer table
-- ---------------------------------------------------------------------------
CREATE VIEW dbo.vw_customer_loyalty_summary
AS
SELECT home_region, loyalty_tier, COUNT_BIG(*) AS customers
FROM dbo.dim_customer_protected
GROUP BY home_region, loyalty_tier;
GO

GRANT SELECT ON SCHEMA::dbo TO nw_external_auditors;          -- schema-wide read, for the OLS demonstration
DENY SELECT ON OBJECT::dbo.dim_customer_protected TO nw_external_auditors;  -- DENY overrides the schema GRANT
GRANT SELECT ON OBJECT::dbo.vw_customer_loyalty_summary TO nw_external_auditors;
GO

-- ---------------------------------------------------------------------------
-- 6. Verify
-- ---------------------------------------------------------------------------
-- 6a. Which columns carry a mask
SELECT c.name AS column_name, c.is_masked, mc.masking_function
FROM sys.masked_columns AS mc
JOIN sys.columns AS c ON c.object_id = mc.object_id AND c.column_id = mc.column_id
WHERE mc.object_id = OBJECT_ID('dbo.dim_customer_protected')
ORDER BY c.column_id;
GO

-- 6b. The signed-in demo account is a workspace Admin (CONTROL, which includes UNMASK),
--     so it sees the real values. A Viewer or item Read user without UNMASK sees:
--       full_name  -> NXXXXg      email -> nXXX@XXXX.com      phone -> XXXXXX0142
--       birth_date -> 1900-01-01  loyalty_points -> a random number between 1 and 500
SELECT customer_key, full_name, email, phone, birth_date, loyalty_points, loyalty_tier, home_region
FROM dbo.dim_customer_protected
ORDER BY customer_key;
GO

-- 6c. Explicit permissions granted to the four custom roles
SELECT dp.name AS role_name, pe.state_desc, pe.permission_name, pe.class_desc,
       COALESCE(OBJECT_SCHEMA_NAME(pe.major_id), SCHEMA_NAME(pe.major_id)) AS schema_name,
       CASE WHEN pe.class = 1 THEN OBJECT_NAME(pe.major_id) END AS object_name,
       COL_NAME(pe.major_id, pe.minor_id) AS column_name
FROM sys.database_permissions AS pe
JOIN sys.database_principals AS dp ON dp.principal_id = pe.grantee_principal_id
WHERE dp.name LIKE 'nw[_]%'
ORDER BY role_name, object_name, column_name, permission_name;
GO

-- 6d. Permissions of the current user on the protected table
SELECT permission_name
FROM sys.fn_my_permissions('dbo.dim_customer_protected', 'OBJECT')
ORDER BY permission_name;
GO

-- 6e. Inference risk: masking does not stop a WHERE clause from confirming a value.
SELECT customer_key, loyalty_tier
FROM dbo.dim_customer_protected
WHERE loyalty_points > 900;
GO

-- 6f. The auditor-safe summary
SELECT home_region, loyalty_tier, customers
FROM dbo.vw_customer_loyalty_summary
ORDER BY home_region, loyalty_tier;
GO

-- ---------------------------------------------------------------------------
-- 7. Changing masks later (reference)
-- ---------------------------------------------------------------------------
-- ALTER TABLE dbo.dim_customer_protected ALTER COLUMN email ADD MASKED WITH (FUNCTION = 'email()');
-- ALTER TABLE dbo.dim_customer_protected ALTER COLUMN email DROP MASKED;

-- ---------------------------------------------------------------------------
-- 8. Cleanup (optional)
-- ---------------------------------------------------------------------------
-- DROP VIEW IF EXISTS dbo.vw_customer_loyalty_summary;
-- GO
-- DROP TABLE IF EXISTS dbo.dim_customer_protected;
-- GO
-- DROP ROLE IF EXISTS nw_store_analysts;
-- DROP ROLE IF EXISTS nw_marketing_readers;
-- DROP ROLE IF EXISTS nw_support_unmask;
-- DROP ROLE IF EXISTS nw_external_auditors;
-- GO
