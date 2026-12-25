#!/usr/bin/env python
# Fabric notebook source
# Northwind Trail Outfitters | DP-700 Episode 10
# Master DAG notebook: run the two child notebooks with notebookutils.notebook.runMultiple.
# Attach this notebook to lakehouse lh_northwind_bronze before you run it.
# Import this .py file as a Fabric notebook named 10_orchestrate_dag_runmultiple.
# Child notebooks must already exist in the same workspace:
#   10_child_stage_orders
#   10_child_validate_gold

# COMMAND ----------

# PARAMETERS CELL
run_date = "2026-12-25"
env = "dev"

# COMMAND ----------

import json
from datetime import datetime, timezone

# notebookutils is the current library. mssparkutils was renamed to notebookutils
# and Microsoft Learn recommends notebookutils for continued support.
DAG = {
    "activities": [
        {
            "name": "Stage_Orders",
            "path": "10_child_stage_orders",
            "timeoutPerCellInSeconds": 120,
            "args": {
                "run_date": run_date,
                "env": env,
                "simulate_failure": "false",
            },
            "retry": 0,
            "retryIntervalInSeconds": 0,
            "dependencies": [],
        },
        {
            "name": "Validate_Gold",
            "path": "10_child_validate_gold",
            "timeoutPerCellInSeconds": 120,
            "args": {
                "run_date": run_date,
                "env": env,
                "expected_rows": "300",
                "stage_result": "@activity('Stage_Orders').exitValue()",
            },
            "retry": 0,
            "retryIntervalInSeconds": 0,
            "dependencies": ["Stage_Orders"],
        },
    ],
    "timeoutInSeconds": 600,
    "concurrency": 2,
}

print("DAG activities:", [a["name"] for a in DAG["activities"]])
print("Validate_Gold depends on:", DAG["activities"][1]["dependencies"])

results = notebookutils.notebook.runMultiple(DAG, {"displayDAGViaGraphviz": True})
print(json.dumps(results, indent=2, default=str))

# COMMAND ----------

def exit_payload(activity_name):
    item = results.get(activity_name, {}) if isinstance(results, dict) else {}
    raw = item.get("exitVal", "") if isinstance(item, dict) else ""
    if not raw:
        return {}, raw
    try:
        return json.loads(raw), raw
    except json.JSONDecodeError:
        return {"raw": raw}, raw

stage_metrics, stage_raw = exit_payload("Stage_Orders")
gold_metrics, gold_raw = exit_payload("Validate_Gold")

def activity_status(activity_name, metrics):
    item = results.get(activity_name, {}) if isinstance(results, dict) else {}
    if isinstance(item, dict):
        for key in ("status", "executionStatus", "state"):
            if item.get(key):
                return str(item.get(key))
    return str(metrics.get("status", "Unknown"))

stage_status = activity_status("Stage_Orders", stage_metrics)
gold_status = activity_status("Validate_Gold", gold_metrics)
overall = "Succeeded" if stage_status == "Succeeded" and gold_status == "Succeeded" else "Failed"

print("Stage_Orders exit:", stage_raw)
print("Validate_Gold exit:", gold_raw)
print("Overall:", overall)

# COMMAND ----------

# Orchestration audit log in the attached lakehouse lh_northwind_bronze.
# Schema-enabled lakehouses store tables under dbo.
spark.sql("""
CREATE TABLE IF NOT EXISTS dbo.ep10_orchestration_audit (
    logged_at STRING,
    run_date STRING,
    env STRING,
    orchestrator STRING,
    stage_status STRING,
    gold_status STRING,
    overall_status STRING,
    stage_exit STRING,
    gold_exit STRING
) USING DELTA
""")

logged_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
row = [(
    logged_at,
    str(run_date),
    str(env),
    "10_orchestrate_dag_runmultiple",
    stage_status,
    gold_status,
    overall,
    stage_raw,
    gold_raw,
)]
cols = [
    "logged_at", "run_date", "env", "orchestrator",
    "stage_status", "gold_status", "overall_status", "stage_exit", "gold_exit",
]
spark.createDataFrame(row, cols).write.mode("append").format("delta").saveAsTable("dbo.ep10_orchestration_audit")

display(spark.sql("""
SELECT logged_at, run_date, env, orchestrator, stage_status, gold_status, overall_status
FROM dbo.ep10_orchestration_audit
ORDER BY logged_at DESC
"""))

# COMMAND ----------

notebookutils.notebook.exit(json.dumps({
    "notebook": "10_orchestrate_dag_runmultiple",
    "status": overall,
    "run_date": str(run_date),
    "env": str(env),
    "stage_status": stage_status,
    "gold_status": gold_status,
}))
