-- Idempotent upsert of one store row. Safe to run many times.
CREATE PROCEDURE [dbo].[usp_upsert_dim_store]
    @store_key    INT,
    @store_id     VARCHAR(10),
    @store_name   VARCHAR(100),
    @city         VARCHAR(60),
    @region       VARCHAR(30),
    @store_format VARCHAR(20),
    @opened_date  DATE
AS
BEGIN
    IF EXISTS (SELECT 1 FROM [dbo].[dim_store] WHERE [store_key] = @store_key)
    BEGIN
        UPDATE [dbo].[dim_store]
        SET [store_id] = @store_id,
            [store_name] = @store_name,
            [city] = @city,
            [region] = @region,
            [store_format] = @store_format,
            [opened_date] = @opened_date
        WHERE [store_key] = @store_key;
    END
    ELSE
    BEGIN
        INSERT INTO [dbo].[dim_store]
            ([store_key], [store_id], [store_name], [city], [region], [store_format], [opened_date])
        VALUES
            (@store_key, @store_id, @store_name, @city, @region, @store_format, @opened_date);
    END
END;
