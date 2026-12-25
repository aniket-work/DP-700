"""Northwind Trail Outfitters: daily Silver refresh orchestrated with an Apache Airflow job in Microsoft Fabric.

DP-700 Episode 02. The DAG runs two Fabric notebooks in order:

1. 01_lakehouse_foundations  (Episode 01) loads the raw CSV files into the Bronze Delta tables.
2. 02_spark_settings_and_high_concurrency (Episode 02) builds the Silver table silver_order_lines.

Before running, create an Apache Airflow job item in the workspace, add this file as a DAG file,
and create an Airflow connection named "fabric_default" of type "microsoft-fabric".
Workspace and item identifiers are read from Airflow Variables, so no identifiers are stored in code.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from airflow import DAG
from airflow.models import Variable
from airflow.operators.empty import EmptyOperator
from airflow.providers.microsoft.fabric.operators.run_item import MSFabricRunJobOperator

FABRIC_CONN_ID = "fabric_default"


def fabric_var(name: str) -> str:
    """Read an identifier from Airflow Variables at parse time, with a clear placeholder if missing."""
    return Variable.get(name, default_var=f"<{name}>")


default_args = {
    "owner": "northwind-data-engineering",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "depends_on_past": False,
}

with DAG(
    dag_id="northwind_daily_silver_refresh",
    description="Daily Bronze load and Silver refresh for Northwind Trail Outfitters",
    schedule="0 5 * * *",          # every day at 05:00
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    tags=["northwind", "fabric", "silver", "dp700"],
) as dag:

    start = EmptyOperator(task_id="start")

    load_bronze = MSFabricRunJobOperator(
        task_id="load_bronze_tables",
        fabric_conn_id=FABRIC_CONN_ID,
        workspace_id=fabric_var("northwind_workspace_id"),
        item_id=fabric_var("northwind_bronze_notebook_id"),
        job_type="RunNotebook",
        wait_for_termination=True,
        deferrable=True,           # frees the Airflow worker slot while the Fabric job runs
    )

    build_silver = MSFabricRunJobOperator(
        task_id="build_silver_order_lines",
        fabric_conn_id=FABRIC_CONN_ID,
        workspace_id=fabric_var("northwind_workspace_id"),
        item_id=fabric_var("northwind_silver_notebook_id"),
        job_type="RunNotebook",
        wait_for_termination=True,
        deferrable=True,
    )

    finish = EmptyOperator(task_id="finish")

    start >> load_bronze >> build_silver >> finish
