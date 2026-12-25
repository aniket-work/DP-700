# Fabric notebook source

# METADATA ********************

# META {
# META   "kernel_info": {
# META     "name": "synapse_pyspark"
# META   }
# META }

# MARKDOWN ********************

# ## NorthwindSales
# Builds the regional KPI table for Northwind Trail Outfitters.
# The Lakehouse name below is environment specific. fabric-cicd replaces it at deployment time
# by using the find_replace rules in parameter.yml.

# CELL ********************

SOURCE_LAKEHOUSE = "lh_northwind_dev"
TARGET_WAREHOUSE = "wh_northwind_analytics_dev"

print(f"Reading sales from {SOURCE_LAKEHOUSE}, writing KPIs to {TARGET_WAREHOUSE}")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

kpi = (
    spark.table("silver_sales_denormalized")
    .groupBy("region")
    .agg({"sales_amount": "sum", "quantity": "sum"})
    .withColumnRenamed("sum(sales_amount)", "net_sales")
    .withColumnRenamed("sum(quantity)", "units_sold")
)
kpi.write.mode("overwrite").saveAsTable("gold_regional_kpi")
display(kpi.orderBy("region"))

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }
