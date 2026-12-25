# %% [markdown]
# # DP-700 Episode 08: PySpark Delta MERGE for incremental loads and SCD Type 2
#
# Reference notebook script for the Lakehouse **lh_northwind_bronze** in workspace **test-lab**.
# Scenario: Northwind Trail Outfitters.
#
# It shows three patterns:
# 1. Incremental upsert into a silver Delta table with Delta Lake `MERGE`.
# 2. SCD Type 2 with Delta Lake `MERGE` (expire the old version, insert the new version).
# 3. Delta Lake Change Data Feed (CDF): read only the rows that changed with `table_changes()`.
#
# Run each cell in a Fabric notebook attached to lh_northwind_bronze.

# %%
from delta.tables import DeltaTable
from pyspark.sql import functions as F
from pyspark.sql.window import Window

# %% [markdown]
# ## 1. Bronze order lines (two batches)

# %%
batch1 = [
    (1001, 1, "2026-12-23", 1, "TENT-2P", 1, 249.00, "Completed", "2026-12-23 09:05:00"),
    (1002, 1, "2026-12-23", 2, "PACK-45L", 1, 189.50, "Completed", "2026-12-23 14:20:00"),
    (1003, 1, "2026-12-24", 3, "BOOT-GTX", 1, 219.00, "Completed", "2026-12-24 10:15:00"),
    (1005, 1, "2026-12-24", 4, "LANTERN", 3, 89.70, "Completed", "2026-12-24 15:02:00"),
]
batch2 = [
    (1003, 1, "2026-12-24", 3, "BOOT-GTX", 2, 438.00, "Completed", "2026-12-25 08:10:00"),
    (1005, 1, "2026-12-24", 4, "LANTERN", 3, 89.70, "Cancelled", "2026-12-25 08:45:00"),
    (1007, 1, "2026-12-25", 1, "PACK-45L", 2, 379.00, "Completed", "2026-12-25 09:30:00"),
    (1008, 1, "2026-12-25", 3, "TENT-4P", 1, 399.00, "Completed", "2026-12-25 12:05:00"),
]
cols = ["order_id", "order_line", "order_date", "store_id", "product_sku",
        "quantity", "sales_amount", "order_status", "last_modified_ts"]

spark.createDataFrame(batch1, cols).write.format("delta").mode("overwrite") \
    .option("overwriteSchema", "true").saveAsTable("silver_orders")

# %% [markdown]
# ## 2. Incremental upsert with Delta Lake MERGE
# Matched keys are updated only when the incoming version is newer; new keys are inserted.
# Re-running the same batch changes nothing, so the merge is idempotent.

# %%
def upsert_orders(incoming):
    latest = (incoming
              .withColumn("rn", F.row_number().over(
                  Window.partitionBy("order_id", "order_line").orderBy(F.col("last_modified_ts").desc())))
              .filter("rn = 1").drop("rn"))
    target = DeltaTable.forName(spark, "silver_orders")
    (target.alias("t")
        .merge(latest.alias("s"), "t.order_id = s.order_id AND t.order_line = s.order_line")
        .whenMatchedUpdateAll(condition="s.last_modified_ts > t.last_modified_ts")
        .whenNotMatchedInsertAll()
        .execute())

upsert_orders(spark.createDataFrame(batch2, cols))
upsert_orders(spark.createDataFrame(batch2, cols))  # replay: no change
spark.table("silver_orders").orderBy("order_id").show()
# Expected: 6 rows (4 from batch 1, 2 new), order 1003 quantity 2, order 1005 Cancelled.

# %% [markdown]
# ## 3. SCD Type 2 dimension with Delta Lake MERGE
# A Type 2 change cannot be expressed as a single update, because the old row must stay.
# Pattern: build a staged set that (a) updates matched current rows to expire them and
# (b) carries the new versions with a null merge key so they are inserted.

# %%
stores = [
    (1, "Banff Trailhead", "Mountain", "Flagship"),
    (2, "Canmore Riverside", "Mountain", "Standard"),
    (3, "Calgary Downtown", "West", "Flagship"),
    (5, "Kelowna Lake", "Interior", "Standard"),
]
store_cols = ["store_id", "store_name", "region", "store_tier"]

(spark.createDataFrame(stores, store_cols)
    .withColumn("store_sk", F.row_number().over(Window.orderBy("store_id")))
    .withColumn("effective_from", F.lit("2025-01-01").cast("date"))
    .withColumn("effective_to", F.lit("9999-12-31").cast("date"))
    .withColumn("is_current", F.lit(True))
    .write.format("delta").mode("overwrite").option("overwriteSchema", "true")
    .saveAsTable("dim_store_scd2"))


def apply_scd2(updates, change_date):
    """updates: DataFrame with store_id, store_name, region, store_tier."""
    dim = spark.table("dim_store_scd2")
    current = dim.filter("is_current = true")
    changed = (updates.alias("u")
               .join(current.alias("d"), "store_id")
               .filter("u.region <> d.region")
               .select("u.*"))
    new_members = updates.join(dim.select("store_id").distinct(), "store_id", "left_anti")
    to_insert = changed.unionByName(new_members)

    # Rows to expire use the real store_id as merge key; rows to insert use null.
    expire_rows = changed.withColumn("merge_key", F.col("store_id"))
    insert_rows = to_insert.withColumn("merge_key", F.lit(None).cast("int"))
    staged = expire_rows.unionByName(insert_rows)

    next_sk = dim.agg(F.coalesce(F.max("store_sk"), F.lit(0))).first()[0]
    target = DeltaTable.forName(spark, "dim_store_scd2")
    (target.alias("t")
        .merge(staged.alias("s"), "t.store_id = s.merge_key AND t.is_current = true")
        .whenMatchedUpdate(set={
            "is_current": "false",
            "effective_to": f"date'{change_date}'",
        })
        .whenNotMatchedInsert(values={
            "store_sk": f"{next_sk} + row_number() over (order by s.store_id)",
            "store_id": "s.store_id",
            "store_name": "s.store_name",
            "region": "s.region",
            "store_tier": "s.store_tier",
            "effective_from": f"date'{change_date}'",
            "effective_to": "date'9999-12-31'",
            "is_current": "true",
        })
        .execute())


updates = spark.createDataFrame([
    (1, "Banff Trailhead", "West", "Flagship"),
    (2, "Canmore Riverside", "Mountain", "Standard"),
], store_cols)
apply_scd2(updates, "2026-12-20")
apply_scd2(updates, "2026-12-20")  # replay: Banff already has West as current, no change
spark.table("dim_store_scd2").orderBy("store_id", "effective_from").show()
# Expected: Banff Trailhead has 2 rows (Mountain expired on 2026-12-20, West current).

# %% [markdown]
# ## 4. Change Data Feed: read only what changed
# Enable CDF before the changes you want to capture; it does not backfill earlier history.
# `table_changes('table', start_version)` returns _change_type values
# insert, update_preimage, update_postimage and delete, plus _commit_version and _commit_timestamp.

# %%
spark.sql("ALTER TABLE silver_orders SET TBLPROPERTIES (delta.enableChangeDataFeed = true)")

start_version = spark.sql("DESCRIBE HISTORY silver_orders").agg(F.max("version")).first()[0]

# A later incremental change
upsert_orders(spark.createDataFrame([
    (1009, 1, "2026-12-25", 5, "HEADLAMP", 3, 134.70, "Completed", "2026-12-25 17:25:00"),
    (1007, 1, "2026-12-25", 1, "PACK-45L", 1, 189.50, "Completed", "2026-12-25 18:00:00"),
], cols))

changes = spark.sql(f"SELECT * FROM table_changes('silver_orders', {start_version + 1})")
changes.select("order_id", "order_line", "quantity", "order_status",
               "_change_type", "_commit_version").orderBy("_commit_version", "order_id").show()

# Track progress by storing the last processed _commit_version, the CDF equivalent of a watermark.
