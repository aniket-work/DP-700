#!/usr/bin/env python
# Fabric notebook source
# Northwind Trail Outfitters | DP-700 Episode 12
# Spark and Delta optimization and diagnostics.
# Attach this notebook to lakehouse lh_northwind_bronze before you run it.
# Import this .py file as a Fabric notebook named 12_spark_delta_optimization_and_diagnostics.
# The notebook only writes lab tables whose names start with ep12_, so earlier episode tables stay unchanged.

# COMMAND ----------

# 1. Session settings worth knowing for the exam
conf = dict(spark.sparkContext.getConf().getAll())
print("AQE enabled:", conf.get("spark.sql.adaptive.enabled", "not set (Spark default)"))
print("AQE skew join:", conf.get("spark.sql.adaptive.skewJoin.enabled", "not set (Spark default)"))
print("AQE coalesce partitions:", conf.get("spark.sql.adaptive.coalescePartitions.enabled", "not set (Spark default)"))
print("V-Order session default:", conf.get("spark.sql.parquet.vorder.default", "not set (Spark default)"))
print("Native execution engine:", conf.get("spark.native.enabled", "not set (Spark default)"))
print("Broadcast join threshold:", conf.get("spark.sql.autoBroadcastJoinThreshold", "not set (Spark default)"))
print("Shuffle partitions:", conf.get("spark.sql.shuffle.partitions", "not set (Spark default)"))

# COMMAND ----------

# 2. What tables exist in lh_northwind_bronze
spark.sql("SHOW TABLES").show(50, truncate=False)

# COMMAND ----------

# 3. Build a small files lab table from bronze_orders
#    Many small appends create many small files. That is the classic small file problem.
from pyspark.sql import functions as F

src = spark.table("bronze_orders")
print("bronze_orders rows:", src.count())
src.printSchema()

spark.sql("DROP TABLE IF EXISTS ep12_orders_small_files")
(src.limit(0).write.format("delta").mode("overwrite").saveAsTable("ep12_orders_small_files"))

for i in range(12):
    (src.repartition(4)
        .write.format("delta").mode("append")
        .saveAsTable("ep12_orders_small_files"))

# COMMAND ----------

# 4. DESCRIBE DETAIL shows file count and size before compaction
spark.sql("DESCRIBE DETAIL ep12_orders_small_files").select(
    "format", "numFiles", "sizeInBytes", "partitionColumns"
).show(truncate=False)

spark.sql("DESCRIBE HISTORY ep12_orders_small_files").select(
    "version", "timestamp", "operation"
).show(20, truncate=False)

# COMMAND ----------

# 5. OPTIMIZE compacts small files into larger files
spark.sql("OPTIMIZE ep12_orders_small_files").show(truncate=False)

spark.sql("DESCRIBE DETAIL ep12_orders_small_files").select(
    "numFiles", "sizeInBytes"
).show(truncate=False)

# COMMAND ----------

# 6. OPTIMIZE with V-Order rewrites files with the V-Order Parquet layout
#    V-Order improves read-heavy queries across Fabric engines. Writes can be slower.
spark.sql("OPTIMIZE ep12_orders_small_files VORDER").show(truncate=False)

# COMMAND ----------

# 7. Z-Order colocates rows by the columns that queries filter on
cols = [c.lower() for c in spark.table("ep12_orders_small_files").columns]
zcol = next((c for c in cols if "store" in c), cols[0])
print("Z-Order column:", zcol)
spark.sql(f"OPTIMIZE ep12_orders_small_files ZORDER BY ({zcol})").show(truncate=False)

# COMMAND ----------

# 8. Liquid clustering (declarative). Layout is applied by OPTIMIZE.
spark.sql("DROP TABLE IF EXISTS ep12_orders_clustered")
spark.sql(f"""
CREATE TABLE ep12_orders_clustered
USING DELTA
CLUSTER BY ({zcol})
AS SELECT * FROM ep12_orders_small_files
""")
spark.sql("OPTIMIZE ep12_orders_clustered").show(truncate=False)
spark.sql("DESCRIBE DETAIL ep12_orders_clustered").select(
    "numFiles", "sizeInBytes", "clusteringColumns"
).show(truncate=False)

# COMMAND ----------

# 9. VACUUM removes files that are no longer referenced and older than the retention window.
#    Default retention is 7 days (168 hours). DRY RUN lists files without deleting them.
spark.sql("VACUUM ep12_orders_small_files DRY RUN").show(50, truncate=False)
spark.sql("VACUUM ep12_orders_small_files RETAIN 168 HOURS DRY RUN").show(50, truncate=False)

# Time travel still works inside the retention window
spark.sql("SELECT COUNT(*) AS rows_version_0 FROM ep12_orders_small_files VERSION AS OF 0").show()

# COMMAND ----------

# 10. Broadcast join: send the small store table to every executor instead of shuffling both sides
stores_name = "bronze_stores" if spark.catalog.tableExists("bronze_stores") else None
orders = spark.table("ep12_orders_small_files")
if stores_name:
    stores = spark.table(stores_name)
    join_col = next((c for c in stores.columns if c.lower() in [o.lower() for o in orders.columns] and "store" in c.lower()), None)
    print("join column:", join_col)
    if join_col:
        joined = orders.join(F.broadcast(stores), on=join_col, how="left")
        joined.explain(mode="formatted")
        print("joined rows:", joined.count())
    else:
        orders.groupBy(zcol).count().explain(mode="formatted")
else:
    orders.groupBy(zcol).count().explain(mode="formatted")

# COMMAND ----------

# 11. Skew check: rows per store. One store with far more rows than the others is a skew signal.
orders.groupBy(zcol).count().orderBy(F.desc("count")).show(20, truncate=False)

# COMMAND ----------

# 12. Optimistic concurrency (concept shown as comments, do not run two writers here)
# Delta Lake uses optimistic concurrency control with Serializable isolation.
# Two blind appends do not conflict.
# Two UPDATE, DELETE or MERGE operations that touch the same files can raise a concurrency exception.
# INSERT plus OPTIMIZE does not conflict, because OPTIMIZE does not change logical data.
# If two writers must update one table, separate them by partition and filter each write to its partition.

# COMMAND ----------

# 13. Final file counts
for t in ("ep12_orders_small_files", "ep12_orders_clustered"):
    spark.sql(f"DESCRIBE DETAIL {t}").select(F.lit(t).alias("table"), "numFiles", "sizeInBytes").show(truncate=False)
