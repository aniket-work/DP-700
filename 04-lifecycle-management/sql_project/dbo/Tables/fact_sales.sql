CREATE TABLE [dbo].[fact_sales]
(
    [sale_id]       BIGINT        NOT NULL,
    [sale_date]     DATE          NOT NULL,
    [store_key]     INT           NOT NULL,
    [product_key]   INT           NOT NULL,
    [quantity]      INT           NOT NULL,
    [unit_price]    DECIMAL(10,2) NOT NULL,
    [discount_pct]  DECIMAL(5,2)  NOT NULL,
    [sales_amount]  DECIMAL(12,2) NOT NULL,
    [channel]       VARCHAR(20)   NOT NULL
);
