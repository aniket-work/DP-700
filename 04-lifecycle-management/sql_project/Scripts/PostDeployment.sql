/*
  Post-deployment script: runs after the schema is deployed.
  Seeds the reference rows of the store and product dimensions, idempotently,
  so the script can run again on every deployment without duplicates.
*/
EXEC [dbo].[usp_upsert_dim_store] 1, 'S001', 'Northwind Banff Trailhead',   'Banff',     'West',    'Flagship', '2018-05-12';
EXEC [dbo].[usp_upsert_dim_store] 2, 'S002', 'Northwind Vancouver Harbour','Vancouver', 'West',    'Standard', '2019-03-01';
EXEC [dbo].[usp_upsert_dim_store] 3, 'S003', 'Northwind Toronto Queen',    'Toronto',   'Central', 'Flagship', '2017-09-20';
EXEC [dbo].[usp_upsert_dim_store] 4, 'S004', 'Northwind Montreal Plateau', 'Montreal',  'East',    'Standard', '2020-06-15';
EXEC [dbo].[usp_upsert_dim_store] 5, 'S005', 'Northwind Halifax Waterfront','Halifax',  'East',    'Outlet',   '2021-11-05';

INSERT INTO [dbo].[dim_product] ([product_key], [product_id], [product_name], [category], [brand], [list_price])
SELECT v.[product_key], v.[product_id], v.[product_name], v.[category], v.[brand], v.[list_price]
FROM (VALUES
    (1, 'P001', 'Trailblazer 45L Backpack', 'Packs',    'Northwind', 189.00),
    (2, 'P002', 'Summit Down Jacket',       'Apparel',  'Northwind', 249.00),
    (3, 'P003', 'Ridge Hiking Boots',       'Footwear', 'Northwind', 159.00),
    (4, 'P004', 'Cascade Water Filter',     'Camp',     'Northwind',  69.00),
    (5, 'P005', 'Aurora 2P Tent',           'Camp',     'Northwind', 329.00)
) AS v ([product_key], [product_id], [product_name], [category], [brand], [list_price])
WHERE NOT EXISTS (SELECT 1 FROM [dbo].[dim_product] AS p WHERE p.[product_key] = v.[product_key]);
