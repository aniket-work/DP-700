#!/usr/bin/env python
# Fabric notebook source
# Northwind Trail Outfitters | DP-700 Episode 10
# Child notebook: stage the daily orders and return structured JSON metrics.
# Import this .py file as a Fabric notebook named 10_child_stage_orders.
# Keep it lightweight so a live runMultiple DAG finishes in a couple of minutes.

# COMMAND ----------

# PARAMETERS CELL
# In the Fabric notebook editor, open the cell menu (...) and choose "Toggle parameter cell".
# Parameter names start with a letter or underscore and use only letters, digits and underscores.
run_date = "2026-12-25"
env = "dev"
simulate_failure = "false"

# COMMAND ----------

import json
import time
from pyspark.sql import functions as F

started = time.time()
flag = str(simulate_failure).strip().lower() in ("1", "true", "yes", "y")

# A tiny in-memory frame stands in for the nightly orders extract.
# No lakehouse write happens here, so two child notebooks never contend on one Delta table.
orders = (
    spark.range(1, 301)
    .withColumnRenamed("id", "order_id")
    .withColumn("store_id", ((F.col("order_id") - 1) % 6) + 1)
    .withColumn("amount", F.round(F.lit(18.5) + (F.col("order_id") % 17) * F.lit(3.25), 2))
    .withColumn("run_date", F.lit(run_date))
    .withColumn("env", F.lit(env))
)

if flag:
    # Controlled failure used by the orchestration lesson: the child raises,
    # so the parent sees a failed activity instead of a silent empty result.
    raise RuntimeError("Simulated failure in 10_child_stage_orders for run_date " + str(run_date))

rows = orders.count()
revenue = float(orders.agg(F.round(F.sum("amount"), 2).alias("revenue")).collect()[0]["revenue"])
stores = orders.select("store_id").distinct().count()

metrics = {
    "notebook": "10_child_stage_orders",
    "status": "Succeeded",
    "run_date": str(run_date),
    "env": str(env),
    "rows_staged": int(rows),
    "stores": int(stores),
    "revenue": revenue,
    "elapsed_seconds": round(time.time() - started, 2),
}
print(json.dumps(metrics, indent=2))

# COMMAND ----------

# Exit values are always strings. Do not call exit() inside a try/except block:
# Microsoft Learn notes that the exit call does not take effect when wrapped in exception handling.
notebookutils.notebook.exit(json.dumps(metrics))
