-- Regional KPI view. Version 2 adds units_sold and avg_basket on the feature branch feature/store-kpi.
CREATE VIEW [dbo].[vw_regional_kpi]
AS
SELECT
    s.[region],
    COUNT(DISTINCT s.[store_key])                                   AS [store_count],
    COUNT_BIG(*)                                                    AS [transactions],
    SUM(f.[quantity])                                               AS [units_sold],
    SUM(f.[sales_amount])                                           AS [net_sales],
    CAST(SUM(f.[sales_amount]) / NULLIF(COUNT_BIG(*), 0) AS DECIMAL(12,2)) AS [avg_basket]
FROM [dbo].[fact_sales] AS f
INNER JOIN [dbo].[dim_store] AS s
    ON f.[store_key] = s.[store_key]
GROUP BY s.[region];
