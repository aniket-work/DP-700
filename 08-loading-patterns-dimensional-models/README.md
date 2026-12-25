# DP-700 Episode 08: Loading Patterns, Full, Incremental, Dimensional Models and SCD

Hands-on lab for **Northwind Trail Outfitters** in the workspace **test-lab**.
Warehouse: `wh_northwind_analytics`. Lakehouse: `lh_northwind_bronze`.

## Exam skills covered

From the DP-700 skills outline (skills measured as of October 19, 2026), domain **Ingest and transform data**:

- Design and implement **full and incremental data loads**.
- **Prepare data for a dimensional model**.
- Handle **duplicate, missing and late-arriving data**.

## Files

| File | Purpose |
|---|---|
| `sql/01_incremental_watermark_load.sql` | Watermark control table, staging, Batch 1 first load, Batch 2 incremental upsert, idempotent re-run and forced replay |
| `sql/02_scd_type1_and_type2_warehouse.sql` | `dim_store_scd2`, SCD Type 1 spelling fix, SCD Type 2 region move, point in time historical join |
| `notebooks/03_pyspark_delta_merge_scd2.py` | PySpark Delta `MERGE` upsert, SCD Type 2 with `MERGE`, Change Data Feed with `table_changes()` |
| `scripts/scd_and_watermark_simulator.py` | Offline simulator: full vs incremental, SCD 1/2/3, point in time revenue, exam scenarios |
| `verify.py` | Local checks and private block list scan |

## Steps

1. Open `wh_northwind_analytics` in **test-lab** and create a new SQL query.
2. Run `sql/01_incremental_watermark_load.sql`.
   - Run 1 loads Batch 1: 8 staged, 0 updated, 8 inserted, 8 fact rows, watermark `2026-12-24 16:30:00`.
   - Run 2 loads Batch 2 incrementally: 6 staged (2 changed, 4 new), 2 updated, 4 inserted, 12 fact rows, watermark `2026-12-25 17:25:00`.
   - Run 3 re-runs Batch 2: 0 staged, 12 fact rows.
   - Run 4 forces a replay of Batch 2: 6 staged, 0 updated, 0 inserted, 12 fact rows.
   - The duplicate check returns no rows.
3. Run `sql/02_scd_type1_and_type2_warehouse.sql`.
   - Store 5 `Kelowna Lak` is corrected to `Kelowna Lake` with SCD Type 1 (same surrogate key).
   - Store 1 `Banff Trailhead` moves from Mountain to West on 2026-12-20 with SCD Type 2: the old row (surrogate key 1) is expired and a new row (surrogate key 7) is inserted with `is_current = 1`.
   - The point in time join keeps Banff Trailhead revenue of 17500.00 under Mountain and 6600.00 under West. Joining only the current row would put all 24100.00 under West.
4. Optional: import `notebooks/03_pyspark_delta_merge_scd2.py` into a notebook attached to `lh_northwind_bronze`.
5. Run the simulator offline:

```bash
python3 scripts/scd_and_watermark_simulator.py
python3 verify.py
```

## Key concepts

### Full vs incremental loads

- **Full load**: truncate and reload the whole table. Simple, but reprocesses every row. For a large fact table it is a last resort.
- **Incremental load**: process only new or changed rows. A **watermark** column (a timestamp or increasing ID) marks progress. The **high watermark** is stored in a control table such as `dbo.etl_watermark` (`last_loaded_ts`).
- Pattern: look up the watermark, extract rows newer than it, stage them, upsert, then advance the watermark **after** the load succeeds.
- **Idempotent re-runs**: if a run fails before the watermark is saved, the same delta is read again. An upsert on the business key (`MERGE`, or `UPDATE` matched rows plus `INSERT` new rows) prevents duplicates. A canonical attribute string stored in `VARCHAR(200)` and built with `CONCAT(...)` compares row content so unchanged rows are skipped.
- **Delta Lake Change Data Feed**: enable `delta.enableChangeDataFeed = true`. It records inserts, updates (pre and post image) and deletes after it is enabled, and does not backfill earlier changes. Read changes with `table_changes('table', start_version)` or the `readChangeFeed` option, and track the last processed version like a watermark.
- **COPY INTO** is the recommended high throughput statement for loading files into Warehouse tables. **CTAS**, `INSERT ... SELECT` and `SELECT INTO` load from other tables in the same workspace.

### Fabric Data Warehouse T-SQL capabilities

| Capability | Current Microsoft Learn status |
|---|---|
| `MERGE` | Supported and generally available |
| `IDENTITY` | Supported; `BIGINT IDENTITY`, no custom seed or increment, gaps possible, order not guaranteed |
| Surrogate keys | `IDENTITY`, or `ROW_NUMBER()` for deterministic keys |
| `PRIMARY KEY` / `UNIQUE` | Only `NONCLUSTERED NOT ENFORCED`, added with `ALTER TABLE` |
| `FOREIGN KEY` | Only `NOT ENFORCED`; the load process must check integrity |
| `HASHBYTES` | Rejected by Fabric Data Warehouse in this lab with Msg 102045, "not a recognized built-in function". Use a `VARCHAR(200)` canonical attribute string built with `CONCAT(...)` and compare those strings instead |

### Medallion architecture and star schema

- **Bronze**: raw data as it arrives. **Silver**: cleaned, standardized, deduplicated. **Gold**: curated for reporting, often a star schema in a Warehouse.
- **Star schema**: fact tables in the centre, dimension tables around them. Recommended for Fabric Warehouse and a prerequisite for enterprise Power BI semantic models.
- **Fact grain**: the atomic level of a fact row, set by its dimension keys. Here: one row per order line.
- **Measures**: additive (sum across any dimension, such as sales amount), semi-additive (not across time, such as stock balance), non-additive (ratios, unit prices, temperatures).
- **Surrogate key**: generated key in the dimension. **Natural (business) key**: the key from the source system.
- **Conformed dimension**: shared by several fact tables, such as `dim_date`. **Role-playing dimension**: one dimension used several times with different roles, such as order date and ship date.
- **Star vs snowflake**: Power BI guidance generally prefers a single denormalized dimension table over snowflake tables, because fewer tables and shorter filter paths are more efficient and easier to use.
- Special dimension keys: `0` Missing, `-1` Unknown, `-2` N/A, `-3` Error.

### Slowly changing dimensions

| Type | Behaviour |
|---|---|
| Type 0 | Fixed: the original value never changes |
| Type 1 | Overwrite in place; no history |
| Type 2 | Expire the current row (`effective_to`, `is_current = 0`) and insert a new row with a new surrogate key (`effective_from`, `is_current = 1`) |
| Type 3 | Add a previous value column; keeps only the last change |
| Type 6 | Hybrid of 1, 2 and 3: Type 2 rows plus a current value column |
| Late arriving dimension | A fact arrives before its dimension member: use the Unknown member (`-1`) or insert an inferred member (`IsInferredMember = 1`), then update it when the details arrive (treated as late arriving details, not an SCD change) |

For SCD Type 2 fact loads, look up the surrogate key of the dimension version that was valid on the event date.

### Live run note: HASHBYTES in Fabric Data Warehouse

The Microsoft Learn `HASHBYTES` page lists Warehouse as applicable, but the live run of this lab in `wh_northwind_analytics` rejected `HASHBYTES` with Msg 102045: "not a recognized built-in function". The scripts in `sql/` therefore store a canonical attribute string in `VARCHAR(200)` and compare `CONCAT(...)` values. That pattern ran successfully in Fabric Data Warehouse, and every expected result matched.
