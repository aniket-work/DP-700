# DP-700 Episode 01: Practice Questions

Five original scenario questions. Try each one before reading the answer. All companies are fictional.

---

## Question 1

Northwind Trail Outfitters stores sales data in a Lakehouse. The finance team wants to query the Lakehouse tables with T-SQL and create views for its reports. The team must **not** be able to insert, update or delete data in those tables. Which endpoint should the finance team use?

- A. The Lakehouse SQL analytics endpoint
- B. The Warehouse query editor connected to a new Warehouse
- C. A Spark notebook using Spark SQL
- D. The Fabric SQL database query editor

**Answer: A**

- **A is correct.** Every Lakehouse automatically gets a SQL analytics endpoint that supports read-only T-SQL queries and views over the Delta tables. It fits both needs: T-SQL access and no writes.
- **B is wrong.** A Warehouse supports full T-SQL, including INSERT, UPDATE, DELETE and CREATE TABLE, so it does not enforce read only access by itself.
- **C is wrong.** Spark SQL in a notebook can write Delta tables, and it is not the T-SQL experience the finance team asked for.
- **D is wrong.** A SQL database in Fabric is a transactional store with full write support, and it would require copying or mirroring the data first.

---

## Question 2

A data engineering team must build bronze, silver and gold layers from CSV, JSON and Parquet files. The engineers prefer PySpark, and business analysts need to query the gold layer with T-SQL. Which store should you choose?

- A. Eventhouse
- B. Lakehouse
- C. SQL database in Fabric
- D. Semantic model

**Answer: B**

- **B is correct.** A Lakehouse stores files of any format in `Files/` and Delta tables in `Tables/`, supports PySpark notebooks, and exposes its tables to T-SQL through the SQL analytics endpoint.
- **A is wrong.** An Eventhouse is optimized for real-time and time series data queried with KQL, not for batch medallion layers built with PySpark.
- **C is wrong.** A SQL database in Fabric is designed for operational OLTP workloads, not for file-based big data engineering with Spark.
- **D is wrong.** A semantic model is a modeling and reporting layer for Power BI, not a data store for engineering pipelines.

---

## Question 3

A Fabric capacity runs a heavy Spark notebook at 02:00 that briefly uses more compute than the SKU provides. No other workloads are delayed, and the notebook finishes faster than expected. Which two concepts explain this behavior?

- A. Bursting lets the job use extra compute; smoothing spreads the usage over time
- B. Throttling gives the job extra compute; bursting spreads the usage over time
- C. Mirroring copies the data to a second capacity; shortcuts reduce compute
- D. Autoscaling adds a second SKU automatically; caching removes compute usage

**Answer: A**

- **A is correct.** Bursting allows a job to temporarily consume more than the base capacity so it completes faster. Smoothing averages consumption over a time window (24 hours for background jobs such as Spark), so a short spike does not immediately cause throttling.
- **B is wrong.** Throttling is the opposite: it delays or rejects work when smoothed usage stays above the limit.
- **C is wrong.** Mirroring and shortcuts are data access features; they do not explain compute spikes.
- **D is wrong.** Fabric does not add a second SKU automatically, and caching does not explain using extra compute.

---

## Question 4

A company wants one logical data lake for its entire Fabric tenant, where Lakehouse, Warehouse and real-time engines all work on the same copy of data stored as Delta Parquet, and where existing ADLS Gen2 tools can still connect. What should the company use?

- A. A separate ADLS Gen2 storage account for each team
- B. OneLake
- C. Azure SQL Database
- D. A Power BI dataflow storage location

**Answer: B**

- **B is correct.** OneLake is the single, tenant-wide logical data lake in Fabric. It is built on ADLS Gen2, stores tables as Delta Parquet, and lets all Fabric engines use one copy of the data.
- **A is wrong.** Separate storage accounts create silos and copies, which is the problem OneLake solves.
- **C is wrong.** Azure SQL Database is a relational operational database, not a tenant-wide data lake.
- **D is wrong.** Dataflow storage is not a unified lake for all engines.

---

## Question 5

A new data engineer joins the Northwind Trail Outfitters project. The engineer must create and edit Lakehouses and notebooks in the workspace, but must **not** be able to grant other users access to the workspace. Which workspace role should you assign, following least privilege?

- A. Admin
- B. Member
- C. Contributor
- D. Viewer

**Answer: C**

- **C is correct.** Contributors can create, edit and delete content in the workspace, but cannot manage workspace access.
- **A is wrong.** Admins can do everything, including managing access and deleting the workspace, which is more than needed.
- **B is wrong.** Members can add other members or users with lower permissions, which the requirement forbids.
- **D is wrong.** Viewers can only read content and cannot create or edit Lakehouses and notebooks.
