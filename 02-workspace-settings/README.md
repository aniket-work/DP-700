# DP-700 Episode 02: Configuring Fabric Workspace Settings: Spark, OneLake, Domains and Apache Airflow

Hands-on lab files for Episode 02 of the DP-700 exam prep series. The scenario continues from Episode 01: **Northwind Trail Outfitters** (a fictional outdoor retailer) works in the lab workspace **`test-lab`**, and builds on the Lakehouse `lh_northwind_bronze` and the Bronze Delta tables created by the notebook `01_lakehouse_foundations`.

## Exam objectives covered

Domain 1, **Implement and manage an analytics solution** (30 to 35%), skill group **Configure Microsoft Fabric workspace settings** (skills measured as of October 19, 2026):

| Skill | What you learn |
|---|---|
| Configure Spark workspace settings | Starter Pool vs custom Spark pools, autoscale and dynamic executor allocation, runtime versions (Runtime 2.0 default, Runtime 1.3 for compatibility), default Environment, customizing compute for items, job admission, session timeout, maximum job lifetime, high concurrency mode, autologging |
| Configure OneLake workspace settings | OneLake diagnostics (diagnostic events to a Lakehouse, immutable logs, retention), shortcut cache (1 to 28 days, reset cache), OneLake access and security, Azure Storage Explorer and OneLake file explorer |
| Configure domain workspace settings | Domains and subdomains, domain roles, assigning workspaces, default domain, delegated tenant settings |
| Configure Apache Airflow workspace settings | Apache Airflow job item, Starter Pool vs custom pool, Airflow and Python versions, requirements and plugins, DAG storage (Fabric managed or Git sync) |

## Files

| File | Purpose |
|---|---|
| [`notebooks/02_spark_settings_and_high_concurrency.ipynb`](notebooks/02_spark_settings_and_high_concurrency.ipynb) | PySpark notebook: inspects the effective Spark runtime, pool and executor settings and the Delta V-Order and optimize write settings, then builds `silver_order_lines` from `bronze_orders` and `bronze_products` |
| [`environment/env_northwind_spark.yml`](environment/env_northwind_spark.yml) | Readable specification of the Fabric Environment `env_northwind_spark`: runtime, public libraries and Spark properties |
| [`airflow/northwind_daily_dag.py`](airflow/northwind_daily_dag.py) | Apache Airflow DAG that runs the Bronze and Silver notebooks in order with the Microsoft Fabric provider |
| [`cheat_sheet.md`](cheat_sheet.md) | Exam cheat sheet with decision tables |
| [`practice_questions.md`](practice_questions.md) | 5 original DP-700 style questions with explained answers |
| [`verify.py`](verify.py) | Checks the files in this folder and scans the repository for private identifiers |

## Lab steps in `test-lab`

> Changing workspace Spark settings requires the **Admin** role in the workspace.

1. **Check the starting point.** In `test-lab`, open `lh_northwind_bronze` and confirm that `bronze_orders`, `bronze_products` and `bronze_stores` exist (Episode 01).
2. **Inspect Spark settings.** Open **Workspace settings > Data Engineering/Science > Spark settings**.
   - On the **Pool** tab, note the default pool (Starter Pool) and open the Starter Pool details: autoscale and dynamically allocate executors are on by default.
   - Note **Customize compute configurations for items**.
   - On the **Environment** tab, note the runtime version (Runtime 2.0 for new workspaces) and the **Set default environment** toggle.
   - On the **Jobs** tab, note optimistic job admission, the Spark session timeout (20 minutes by default for interactive sessions) and **Set maximum job lifetime**.
   - Note the **High concurrency** options for notebooks and for pipeline activities.
3. **Create the Environment.** Select **New item > Environment**, name it `env_northwind_spark`, keep Runtime 2.0, and add the Spark properties from `environment/env_northwind_spark.yml` (`spark.sql.parquet.vorder.enabled`, `spark.microsoft.delta.optimizeWrite.enabled`). Optionally add a public library. Select **Save**, then **Publish**.
4. **Run the notebook.** Import `notebooks/02_spark_settings_and_high_concurrency.ipynb`, attach it to `lh_northwind_bronze`, choose `env_northwind_spark` in the **Environment** dropdown, and **Run all**. Confirm that `silver_order_lines` appears in the Lakehouse tables.
5. **Inspect OneLake settings.** Open **Workspace settings > OneLake**. Find the shortcut cache toggle and retention period, and the OneLake diagnostics toggle **Add diagnostic events to a lakehouse**. You do not need to turn anything on.
6. **Inspect Apache Airflow settings.** Open **Workspace settings > Data Factory > Apache Airflow Runtime Settings** and note the default Starter Pool and the **New Pool** option. Optionally create an **Apache Airflow job** item and add `airflow/northwind_daily_dag.py` as a DAG file.
7. **Domains.** Domain creation happens in the admin portal, so this episode explains domains with diagrams. A workspace admin who is a domain contributor can see the workspace's domain in the workspace settings.

## Check your files

```bash
python verify.py
```
