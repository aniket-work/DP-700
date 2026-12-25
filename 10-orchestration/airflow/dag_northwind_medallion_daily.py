"""Apache Airflow DAG reference for the Fabric Apache Airflow job.

Northwind Trail Outfitters daily medallion orchestration.
This file is a reference DAG. It is written for Apache Airflow 2.10, the version
documented for Apache Airflow jobs in Microsoft Fabric, and for Python 3.12.

It does not need to be executed on the recording box. In Fabric, create an
Apache Airflow job, add a DAG file, paste this definition, save, and run it.

Choose Apache Airflow when the team wants Python DAGs, operators, sensors and
retries. Choose a Fabric Data Pipeline for a visual, low-code control flow.
Choose notebookutils.notebook.runMultiple when the orchestration stays inside
Spark notebooks.
"""

from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.empty import EmptyOperator
from airflow.operators.python import PythonOperator


default_args = {
    "owner": "northwind-data-engineering",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "depends_on_past": False,
}


def stage_orders(**context):
    run_date = context["ds"]
    metrics = {
        "task": "stage_orders",
        "run_date": run_date,
        "rows_staged": 300,
        "status": "Succeeded",
    }
    print(metrics)
    return metrics


def validate_gold(**context):
    staged = context["ti"].xcom_pull(task_ids="stage_orders") or {}
    rows = int(staged.get("rows_staged", 0))
    if rows != 300:
        raise ValueError(f"Gold validation failed: staged {rows} rows, expected 300")
    print({"task": "validate_gold", "rows_staged": rows, "status": "Succeeded"})
    return {"status": "Succeeded", "rows_staged": rows}


def publish_audit(**context):
    print({
        "task": "publish_audit",
        "run_date": context["ds"],
        "note": "Record the DAG outcome. A failed upstream task must fail this DAG, not leave a green run.",
    })


with DAG(
    dag_id="dag_northwind_medallion_daily",
    description="Northwind Trail Outfitters daily medallion orchestration",
    start_date=datetime(2026, 12, 1),
    schedule="0 6 * * *",
    catchup=False,
    default_args=default_args,
    tags=["northwind", "dp700", "orchestration"],
) as dag:
    start = EmptyOperator(task_id="start")
    stage = PythonOperator(task_id="stage_orders", python_callable=stage_orders)
    validate = PythonOperator(task_id="validate_gold", python_callable=validate_gold)
    audit = PythonOperator(task_id="publish_audit", python_callable=publish_audit)
    finish = EmptyOperator(task_id="finish")

    # Task dependencies: start, then stage, then validate, then audit, then finish.
    start >> stage >> validate >> audit >> finish
