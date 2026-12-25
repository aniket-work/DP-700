# DP-700 Episode 09: OneLake Shortcuts, Mirroring and Choosing Data Stores and Tools
# Optional notebook: read internal OneLake shortcuts with PySpark.
# Attach this notebook to the lakehouse lh_northwind_gold_hub (workspace test-lab).
#
# Shortcuts in the Tables section that point to Delta data behave like managed tables:
# Spark SQL can read them by name, and the relative path Tables/<shortcut> also works.
# Nothing is copied into the gold hub; Spark reads the files from the shortcut target.

shortcuts = ["bronze_stores", "wh_dim_store", "wh_fact_sales", "wh_shortcut_probe"]

# 1. List the tables the gold hub exposes, including shortcut tables.
spark.sql("SHOW TABLES").show(truncate=False)

# 2. Count rows through each shortcut.
for name in shortcuts:
    try:
        n = spark.table(name).count()
        print(f"{name}: {n} rows (read through the shortcut)")
    except Exception as ex:  # the shortcut may not exist yet or may use another name
        print(f"{name}: not available ({type(ex).__name__})")

# 3. Read a shortcut by its relative OneLake path (Delta format).
stores = spark.read.format("delta").load("Tables/wh_dim_store")
stores.orderBy("store_key").show(truncate=False)

# 4. Join two shortcuts that point to warehouse tables.
sales = spark.table("wh_fact_sales")
by_store = (
    sales.join(stores, sales.store_key == stores.store_key)
    .groupBy(stores.store_name, stores.region)
    .agg({"quantity": "sum", "sales_amount": "sum"})
    .withColumnRenamed("sum(quantity)", "units")
    .withColumnRenamed("sum(sales_amount)", "revenue")
    .orderBy("revenue", ascending=False)
)
by_store.show(truncate=False)

# 5. Shortcut tables follow schema changes in the source automatically.
spark.sql("DESCRIBE TABLE wh_dim_store").show(truncate=False)
