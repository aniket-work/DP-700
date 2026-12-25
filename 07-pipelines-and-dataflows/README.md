# Episode 07: Data Pipelines and Dataflows Gen2: Batch Ingestion

Hands-on lab for **DP-700 (Microsoft Certified: Fabric Data Engineer Associate)**, domain **Ingest and transform data** (30 to 35%), skill groups **Ingest and transform batch data** and **Design and implement loading patterns**, plus **Orchestrate processes** from *Implement and manage an analytics solution*:

- Ingest data by using **pipelines**
- Choose between **Dataflow Gen2, notebooks, KQL, and T-SQL** for data transformation
- Choose between **Dataflow Gen2, a pipeline and a notebook**
- Implement orchestration patterns with notebooks and pipelines, including **parameters and dynamic expressions**

## Scenario: Northwind Trail Outfitters

All labs run in the lab workspace `test-lab`:

- Lakehouse: `lh_northwind_bronze`
- Warehouse: `wh_northwind_analytics`

Every night each Northwind store sends a CSV batch of the day's orders. The files land in `Files/raw/daily_orders/` of `lh_northwind_bronze`. The files are messy on purpose: padded store names, mixed casing in store, product and channel values, missing dates, quantities that are negative, zero or not numbers, prices that are not numbers, and duplicate order IDs.

| File | Rows | Invalid rows | Duplicate rows |
|---|---|---|---|
| `data/northwind_daily_orders_2026_12_24.csv` | 12 | 3 | 1 |
| `data/northwind_daily_orders_2026_12_25.csv` | 12 | 2 | 1 |
| Total | 24 | 5 | 2 |

After cleansing, **17** rows remain in `silver_daily_orders_clean`.

## Folder contents

| Path | What it is |
|---|---|
| `data/northwind_daily_orders_2026_12_24.csv` | Synthetic daily store order batch with cleansing quirks |
| `data/northwind_daily_orders_2026_12_25.csv` | Second synthetic daily batch |
| `pipeline/pl_northwind_batch_ingest_definition.json` | Parameterized pipeline template: Get Metadata, Set Variable, If Condition, ForEach, Copy Data, Notebook |
| `dataflow/df_northwind_cleanse_orders.pq` | Power Query M script that cleanses the daily orders for a Lakehouse destination |
| `sql/01_verify_batch_ingestion.sql` | T-SQL checks, plus a `COPY INTO` reference for `wh_northwind_analytics` |
| `scripts/ingestion_selector_and_validator.py` | Offline validator, cleansing demo and DP-700 decision scenarios |
| `verify.py` | Automated checks |

## Lab steps

1. In `test-lab`, open `lh_northwind_bronze`, create the folder `Files/raw/daily_orders/`, and upload both CSV files from `data/`.
2. Create a pipeline named `pl_northwind_batch_ingest`. Add the parameters `p_source_folder` (default `raw/daily_orders`, because the Lakehouse connection root folder is `Files`), `p_run_date` and `p_target_table` (default `bronze_daily_orders`).
3. Add **Get Metadata** on the lakehouse folder with the field list **Child items**. The folder path uses `@pipeline().parameters.p_source_folder`.
4. Add **ForEach** over `@activity('Get_Daily_Order_Files').output.childItems`. Set **Sequential** (`isSequential: true`). Inside it, add **Copy data**: source is the lakehouse file `@item().name` in the source folder, destination is the lakehouse table `dbo/@pipeline().parameters.p_target_table` (schema `dbo` because Lakehouse schemas are enabled), table action **Append**. Keep every column as text so bad values land in bronze instead of failing the copy.
   - Live note: a parallel ForEach let two Copy activities create the brand new Delta table `bronze_daily_orders` at the same time, and the run failed with `DeltaProtocolConcurrentModification`. Sequential ForEach copies one file at a time, so the first copy creates the table and the second appends.
5. Optionally add a **Notebook** activity after the ForEach to build a silver table.
6. Run the pipeline and check `bronze_daily_orders`: 24 rows.
7. Create a Dataflow Gen2 named `df_northwind_cleanse_orders`. Read the folder `Files/raw/daily_orders`, combine the CSV files, and apply the steps in `dataflow/df_northwind_cleanse_orders.pq`: trim, change casing, set types, remove error rows, filter missing dates and non positive quantities, remove duplicate order IDs, and add `line_amount`.
8. Look at the staging option of the query (right click the query, **Enable staging**) and at the query folding indicators.
9. Add a Lakehouse destination: `lh_northwind_bronze`, new table `silver_daily_orders_clean`, update method **Replace**. Publish and refresh.
10. Run `sql/01_verify_batch_ingestion.sql` on the SQL analytics endpoint. Expect 24 bronze rows and 17 silver rows.

## Run the offline tools

```bash
python3 scripts/ingestion_selector_and_validator.py
python3 scripts/ingestion_selector_and_validator.py validate
python3 scripts/ingestion_selector_and_validator.py cleanse
python3 scripts/ingestion_selector_and_validator.py decide
python3 verify.py
```

## Exam rules to remember

Rules checked against Microsoft Learn (Fabric Data Factory, Power Query and Fabric Data Warehouse documentation).

### Data pipelines

1. **Copy activity** moves data between stores. It handles serialization, compression, column mapping and type conversion. Transformations are light: type conversion, column mapping, merging or splitting files, flattening hierarchies.
2. **Staged copy**: enable staging to copy through an interim store, either built in workspace staging or external Azure Blob Storage or ADLS Gen2. Workspace staging times out after 60 minutes, so long jobs should use external staging. For a Warehouse destination, staged copy converts data that is not natively compatible with the COPY command.
3. **Fault tolerance**: by default the copy fails on incompatible rows. Fault tolerance skips incompatible rows, and logging can record skipped rows and files.
4. **Binary copy** copies files as they are, without parsing them.
5. **Get Metadata** returns metadata such as child items, exists, item name, size and last modified. Its output can drive conditions or a ForEach.
6. **Lookup** returns the first row or all rows, up to **5,000 rows** and **4 MB**.
7. **ForEach** loops over a list. **Sequential** runs items one at a time; otherwise items run in parallel up to **Batch count**. Activities inside one iteration always run one after another. `@item()` refers to the current item, and `@item().name` to its name.
8. **If Condition**, **Switch**, **Set Variable**, **Web**, **Script**, **Stored procedure**, **Notebook** and **Dataflow** activities build the control flow around the copy.
9. **Expressions** start with `@`. Examples: `@pipeline().parameters.p_run_date`, `@activity('Get_Daily_Order_Files').output.childItems`, `@item().name`, `@variables('v_files_found')`. Use `@{...}` to put an expression inside a string.
10. **Connectivity**: a cloud connection reaches public sources. An **on-premises data gateway** reaches sources in a private network behind a machine you manage. A **virtual network data gateway** reaches sources inside an Azure virtual network. One Copy activity can use only one on-premises data gateway.

### Dataflows Gen2

1. **Query folding** pushes steps back to the source. Folding indicators exist in Power Query Online: folding, not folding, might fold, opaque and unknown. A step that cannot fold, such as a custom text transform, makes later steps run in the Power Query engine. CSV and folder sources do not fold.
2. **Staging** writes a query's output to internal staging items (DataflowsStagingLakehouse and DataflowsStagingWarehouse). It helps when transformations do not fold, or when several queries reuse one result (stage once, reference many). It adds storage cost, so skip it when the query folds end to end or has a single output with no reuse.
3. **Fast copy** uses the Copy activity engine inside Dataflow Gen2. It needs a Fabric capacity and is enabled under Options, Scale, **Allow use of fast copy connectors**. File sources need CSV or Parquet of at least **100 MB** in ADLS Gen2 or blob storage; database sources need at least **5 million rows**. **Require fast copy** fails the refresh if fast copy cannot be used. For files, only combine files, select, change types, rename and remove columns are supported. Fast copy loads directly only to a **Lakehouse** destination.
4. **Destinations** include Fabric Lakehouse tables and files, Fabric Warehouse, Azure SQL, KQL database, and others. Update methods are **Append** and **Replace**; KQL databases do not support Replace. Schema options apply only to Replace: **Dynamic schema** drops and recreates the table when the schema changes, **Fixed schema** keeps the table and fails publish on a schema mismatch. Warehouse destinations support only fixed schema. Append does not allow schema changes.
5. **CI/CD**: new Dataflow Gen2 items support Git integration by default, and deployment pipelines can move them between workspaces (see Episode 04).

### Batch ingestion decision matrix

| Option | Style | Transformations | Best for |
|---|---|---|---|
| Pipeline Copy activity | Low code | Light | High scale ingestion, many sources, orchestration |
| Dataflow Gen2 | Low code, Power Query | Low to high | Visual cleansing, business analysts, several destinations |
| Spark notebook | Code | Low to high | Complex logic at large scale, semi structured and unstructured data |
| T-SQL `COPY INTO` | Code | None during load | Highest throughput file load into a Warehouse table |
