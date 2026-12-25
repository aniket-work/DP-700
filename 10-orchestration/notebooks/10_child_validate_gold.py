#!/usr/bin/env python
# Fabric notebook source
# Northwind Trail Outfitters | DP-700 Episode 10
# Child notebook: validate the staged orders and return structured JSON metrics.
# Import this .py file as a Fabric notebook named 10_child_validate_gold.
# It depends on 10_child_stage_orders in the runMultiple DAG.

# COMMAND ----------

# PARAMETERS CELL
# Toggle this cell as the parameter cell before the parent DAG passes arguments.
run_date = "2026-12-25"
env = "dev"
stage_result = ""
expected_rows = "300"

# COMMAND ----------

import json
import time

started = time.time()

stage = {}
if str(stage_result).strip():
    try:
        stage = json.loads(stage_result)
    except json.JSONDecodeError:
        stage = {"raw": str(stage_result)}

rows_staged = int(stage.get("rows_staged", 0) or 0)
expected = int(str(expected_rows).strip() or "300")
status = "Succeeded" if rows_staged == expected else "Failed"

# Lightweight validation: compare the upstream exit metrics with the expected row count.
# A failed validation raises, so the DAG activity fails instead of returning a quiet success.
if status != "Succeeded":
    raise RuntimeError(
        "Gold validation failed for run_date "
        + str(run_date)
        + ": staged "
        + str(rows_staged)
        + " rows, expected "
        + str(expected)
    )

metrics = {
    "notebook": "10_child_validate_gold",
    "status": status,
    "run_date": str(run_date),
    "env": str(env),
    "rows_staged": rows_staged,
    "expected_rows": expected,
    "upstream_status": stage.get("status", ""),
    "upstream_revenue": stage.get("revenue", None),
    "elapsed_seconds": round(time.time() - started, 2),
}
print(json.dumps(metrics, indent=2))

# COMMAND ----------

# Exit values are always strings. Keep this call outside any try/except block.
notebookutils.notebook.exit(json.dumps(metrics))
