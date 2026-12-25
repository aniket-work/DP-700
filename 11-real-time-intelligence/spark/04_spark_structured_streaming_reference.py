#!/usr/bin/env python3
"""DP-700 Episode 11: Spark Structured Streaming reference (Fabric notebook).

Reference only. The Episode 11 live lab uses Eventhouse, KQL and an Eventstream with
sample data, so this notebook is not required for the recording. It shows the
Structured Streaming ideas the exam tests: readStream, checkpointing, triggers,
watermarks, windowed aggregation, foreachBatch and a Delta sink.

Scenario: Northwind Trail Outfitters POS events land as JSON files in a lakehouse
folder, and a streaming query writes one minute tumbling window aggregates to Delta.
"""
from pyspark.sql import functions as F
from pyspark.sql.types import DoubleType, IntegerType, StringType, StructField, StructType, TimestampType

# Lakehouse relative paths (the notebook is attached to lh_northwind_bronze).
SOURCE_PATH = "Files/northwind/telemetry_stream"
CHECKPOINT_PATH = "Files/checkpoints/northwind_pos_windows"
TARGET_TABLE = "pos_sales_by_store_minute"

schema = StructType([
    StructField("EventTime", TimestampType()),
    StructField("SourceSystem", StringType()),
    StructField("StoreId", StringType()),
    StructField("EventType", StringType()),
    StructField("DeviceId", StringType()),
    StructField("Amount", DoubleType()),
    StructField("Quantity", IntegerType()),
])

# 1. readStream: a streaming DataFrame. maxFilesPerTrigger limits each microbatch.
events = (
    spark.readStream
    .format("json")
    .schema(schema)
    .option("maxFilesPerTrigger", 1)
    .load(SOURCE_PATH)
)

# 2. Watermark for late events, then a tumbling window aggregation on event time.
#    Events later than the watermark are dropped from the aggregation state.
pos_windows = (
    events
    .filter(F.col("SourceSystem") == "pos")
    .withWatermark("EventTime", "2 minutes")
    .groupBy(F.window("EventTime", "1 minute"), "StoreId")
    .agg(
        F.count("*").alias("Sales"),
        F.round(F.sum("Amount"), 2).alias("Revenue"),
        F.sum("Quantity").alias("Units"),
    )
    .select(
        F.col("window.start").alias("WindowStart"),
        F.col("window.end").alias("WindowEnd"),
        "StoreId", "Sales", "Revenue", "Units",
    )
)


# 3. foreachBatch: run custom logic, such as a MERGE upsert, on every microbatch.
def upsert_batch(batch_df, batch_id):
    if not spark.catalog.tableExists(TARGET_TABLE):
        batch_df.write.format("delta").mode("overwrite").saveAsTable(TARGET_TABLE)
        return
    batch_df.createOrReplaceTempView("batch_windows")
    spark.sql(f'''
        MERGE INTO {TARGET_TABLE} AS t
        USING batch_windows AS s
        ON t.WindowStart = s.WindowStart AND t.StoreId = s.StoreId
        WHEN MATCHED THEN UPDATE SET *
        WHEN NOT MATCHED THEN INSERT *
    ''')


# 4. Checkpointing stores offsets and state so the query can restart exactly where it stopped.
#    Trigger availableNow processes all files currently present and then stops, which suits
#    a scheduled notebook. Use trigger(processingTime="1 minute") for a continuous job.
query = (
    pos_windows.writeStream
    .outputMode("update")
    .option("checkpointLocation", CHECKPOINT_PATH)
    .foreachBatch(upsert_batch)
    .trigger(availableNow=True)
    .start()
)

# start() is asynchronous. Wait so a scheduled run does not finish before the stream does.
query.awaitTermination()

print("Structured Streaming run finished. Rows in", TARGET_TABLE, ":", spark.table(TARGET_TABLE).count())
