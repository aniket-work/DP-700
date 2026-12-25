CREATE TABLE [dbo].[dim_product]
(
    [product_key]  INT           NOT NULL,
    [product_id]   VARCHAR(10)   NOT NULL,
    [product_name] VARCHAR(120)  NOT NULL,
    [category]     VARCHAR(40)   NOT NULL,
    [brand]        VARCHAR(40)   NOT NULL,
    [list_price]   DECIMAL(10,2) NOT NULL
);
