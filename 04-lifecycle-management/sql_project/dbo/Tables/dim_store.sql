CREATE TABLE [dbo].[dim_store]
(
    [store_key]    INT           NOT NULL,
    [store_id]     VARCHAR(10)   NOT NULL,
    [store_name]   VARCHAR(100)  NOT NULL,
    [city]         VARCHAR(60)   NOT NULL,
    [region]       VARCHAR(30)   NOT NULL,
    [store_format] VARCHAR(20)   NOT NULL,
    [opened_date]  DATE          NOT NULL
);
