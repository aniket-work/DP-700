# DP-700 Episode 10: Orchestration: Scheduling, Triggers, Parameters and Notebook/Pipeline Patterns

Northwind Trail Outfitters lab for Microsoft Fabric.
Workspace used in the series recordings: **test-lab**.
Lakehouse: **lh_northwind_bronze**. Warehouse: **wh_northwind_analytics**.

This folder is the Episode 10 lab. The live Fabric run was verified on 2026-12-25.


## Live run verified on 2026-12-25

The recording used workspace `test-lab`.

- Clean run of `pl_northwind_orchestrate_medallion` with `p_simulate_failure = false` finished **Succeeded**. The output listed `Set_Run_Label`, `If_Simulate_Failure`, `Notebook_Stage_Orders` and `Set_Outcome_Succeeded`. The live canvas false branch went straight to the notebook; the reference JSON also includes `Script_Record_Stage` before that notebook.
- Controlled failure with `p_simulate_failure = true` finished **Failed**. `Fail_Simulated_Load` returned error code `NW_LOAD_FAILED` and message `Simulated Northwind load failure`.
- The Schedule pane was opened to review recurrence, time zone, start and end, then closed without saving.
- `10_orchestrate_dag_runmultiple` ran `Stage_Orders` then `Validate_Gold`. `Stage_Orders` succeeded in 12s 330ms with 300 rows staged, 6 stores and revenue 13278.5. `Validate_Gold` succeeded in 11s 413ms with 300 rows staged versus 300 expected. Overall status was **Succeeded**.
- `dbo.ep10_orchestration_audit` showed 1 row for run date `2026-12-25` in `dev`, with stage, gold and overall all **Succeeded**.

## What the exam asks

Domain: Implement and manage an analytics solution.

- Choose between Dataflow Gen2, a pipeline and a notebook.
- Design and implement schedules and event-based triggers.
- Implement orchestration patterns with notebooks and pipelines, including parameters and dynamic expressions.

## Architecture

```
Triggers                         Control flow                         Execution                         Outcome
---------                        ------------                         ---------                         -------
Schedule (time, time zone,       Parameters and expressions           Notebook activity                 Succeeded
  start and end)                 If Condition, Switch, Until          notebookutils.notebook.run        Failed
On demand (Run)                  ForEach, Lookup, Get Metadata        runMultiple DAG                   False green if an
Event trigger (OneLake,          Set Variable, Fail                   Apache Airflow job DAG            On failure branch
  Azure Blob, ADLS Gen2,                                                                              succeeds and no Fail
  job and workspace events)                                                                           activity ends it
```

Nightly Northwind flow:

1. A schedule or an event starts the orchestration.
2. Parameters `p_run_date`, `p_env` and `p_simulate_failure` are passed in.
3. A pipeline uses If Condition, Script, Notebook, Set Variable and Fail.
4. A master notebook runs `10_child_stage_orders` and then `10_child_validate_gold` with `notebookutils.notebook.runMultiple`.
5. The master notebook writes one audit row to `dbo.ep10_orchestration_audit` in `lh_northwind_bronze`.
6. An Apache Airflow DAG shows the same dependency order in Python.

## Files

| Path | Purpose |
|---|---|
| `notebooks/10_child_stage_orders.py` | Parameterized child notebook. Stages 300 synthetic orders and exits with JSON metrics. |
| `notebooks/10_child_validate_gold.py` | Parameterized child notebook. Validates the upstream exit value and exits with JSON metrics. |
| `notebooks/10_orchestrate_dag_runmultiple.py` | Master DAG notebook. Calls `runMultiple`, reads exit values, writes the audit table. |
| `pipelines/pl_northwind_orchestrate_medallion.json` | Reference pipeline: parameters, If Condition, Script, Notebook, Set Variable, Succeeded and Failed branches, Fail. |
| `airflow/dag_northwind_medallion_daily.py` | Apache Airflow DAG reference with task dependencies and retries. |
| `scripts/orchestration_simulator.py` | Offline simulator for the dependency truth table, the false green trap, DAG order and Lookup limits. |
| `verify.py` | Local checks for every artifact and the private block list. |

## Exam takeaways

- A pipeline can start on demand, on a schedule, or from an event trigger.
- A schedule needs a start and an end. There is no open-ended schedule. Set the end far in the future if the job should continue for a long time. One pipeline can have up to 20 schedules.
- Scheduled runs can pass parameter values. The names in the schedule must match the pipeline parameter names exactly. A mismatch is ignored.
- Event triggers use Fabric events and Activator (the trigger item is a Reflex). Sources include OneLake file events, Azure Blob Storage events, job events and workspace item events.
- Use a schedule when the arrival time is predictable. Use an event trigger when files arrive at irregular times and you do not want empty scheduled runs.
- Parameters stay constant for one run. Variables can be changed with Set Variable and Append Variable.
- Useful expressions: `@pipeline().parameters.p_run_date`, `@activity('Lookup_Stores').output`, `@item()`, `@concat(...)`, `@utcNow()`, `@variables('v_outcome')`.
- Dependency conditions are Succeeded, Failed, Completed and Skipped.
- Lookup returns at most 5,000 rows. If more rows match, the first 5,000 are returned. Lookup output is limited to 4 MB, and the activity fails if the output is larger.
- ForEach runs items sequentially when Sequential is on. Otherwise items can run in parallel, with batch count up to 50. Activities inside one iteration still run one after another.
- Episode 07 live lesson: a parallel ForEach that created the same new Delta table failed with `DeltaProtocolConcurrentModification`. Use Sequential ForEach when iterations write the same Delta table.
- Activity retry defaults: retry count defaults to 1 when retries are enabled, and the retry interval defaults to 30 seconds. Default activity timeout is 12 hours, maximum seven days. Secure input and Secure output keep inputs and outputs out of logs.
- Notebook activity base parameters must match the parameter cell names.
- `notebookutils.notebook.exit(value)` returns a string to the caller. Do not call exit inside try/except.
- `notebookutils` is the current name. `mssparkutils` was renamed, remains compatible for now, and Microsoft Learn recommends `notebookutils`.
- `notebookutils.notebook.run(path, timeout_seconds, arguments)` runs one notebook and returns its exit value.
- `notebookutils.notebook.runMultiple(DAG)` runs notebooks in parallel or in dependency order. DAG fields include `name`, `path`, `timeoutPerCellInSeconds`, `args`, `dependencies`, `concurrency` and `displayDAGViaGraphviz`. A later activity can read an earlier exit value with `@activity('Stage_Orders').exitValue()`.
- Apache Airflow job in Fabric is a managed Apache Airflow environment for Python DAGs, operators, schedules and sensors. Documented runtime: Apache Airflow 2.10.5 and Python 3.12. Prefer it when the team wants code-first orchestration. Prefer a Data Pipeline for visual low-code control flow.

## Dependency condition truth table

| Upstream status | Succeeded path | Failed path | Completed path | Skipped path |
|---|---|---|---|---|
| Succeeded | Runs | Skipped | Runs | Skipped |
| Failed | Skipped | Runs | Runs | Skipped |
| Skipped | Skipped | Skipped | Skipped | Runs |

Completed means the upstream activity finished, whether it succeeded or failed. Skipped means the upstream activity itself did not run.

Upon Completion cannot be combined on the same activity with Upon Success or Upon Failure.

### False green trap

Pipeline success is decided from leaf activities. If a leaf was skipped, its parent is evaluated. The pipeline succeeds only when every evaluated node succeeds.

| Pattern | When the load succeeds | When the load fails |
|---|---|---|
| Only an On failure path, and that path succeeds | Succeeded | **Succeeded** (false green) |
| On failure path ends with a Fail activity | Succeeded | Failed |
| Both On failure and On success paths | Succeeded | Failed |
| No error path, load fails | Succeeded | Failed |

If an On failure branch only writes a log or sends an alert, and that branch succeeds, the pipeline run can still report **Succeeded**. End the failure branch with a **Fail** activity when the run must be marked Failed.

## Pipeline vs runMultiple vs Apache Airflow

| Choice | Style | Best when | Watch out |
|---|---|---|---|
| Data Pipeline | Visual control flow, parameters, schedules, event triggers | Low-code orchestration across notebooks, scripts, copies and child pipelines | On failure without Fail can report Succeeded |
| `notebookutils.notebook.runMultiple` | JSON DAG inside a notebook | Notebook-to-notebook dependencies in one Spark session | Children share Spark resources. Exit values are strings |
| Apache Airflow job | Python DAGs, operators, sensors, retries | Code-first orchestration, existing Airflow skills, complex dependencies | Managed service; private networks are not supported for Airflow jobs |
| Dataflow Gen2 | Low-code Power Query transformations | Shaping data, not coordinating many items | Not the orchestrator for multi-step dependencies |

## Lab 1: parameterized pipeline

1. In **test-lab**, create pipeline **pl_northwind_orchestrate_medallion**.
2. Add parameters `p_run_date` (string, default `2026-12-25`), `p_env` (string, default `dev`) and `p_simulate_failure` (bool, default false).
3. Add variable `v_run_label`. Add **Set variable** `Set_Run_Label` with `@concat(pipeline().parameters.p_env, ' ', pipeline().parameters.p_run_date, ' ', utcNow())`.
4. Add **If Condition** `If_Simulate_Failure` with `@equals(pipeline().parameters.p_simulate_failure, true)`.
5. True branch: **Set variable** `Set_Outcome_Failed`, then **Fail** `Fail_Simulated_Load` with error code `NW_LOAD_FAILED`.
6. False branch: **Script** `Script_Record_Stage` against **wh_northwind_analytics** (read `dbo.dim_store`), then **Notebook** `Notebook_Stage_Orders` for `10_child_stage_orders`, passing `run_date` and `env`.
7. After the notebook, add **Set variable** on the Succeeded path, and **Set variable** plus **Fail** on the Failed path.
8. Run with `p_simulate_failure = false`. Expect pipeline status **Succeeded**.
9. Run with `p_simulate_failure = true`. Expect the Fail activity and pipeline status **Failed**.
10. Open **Schedule** and review recurrence, time zone, start and end. Do not require a saved schedule for the lesson. Do not open tenant admin settings or external Activator connections.

The JSON file is a reference definition. Placeholder item identifiers must be replaced by picking the lakehouse, warehouse and notebook in the editor.

## Lab 2: runMultiple DAG

1. Import the three notebooks. Name them exactly `10_child_stage_orders`, `10_child_validate_gold` and `10_orchestrate_dag_runmultiple`.
2. In each child notebook, mark the parameters cell with **Toggle parameter cell**.
3. Attach `10_orchestrate_dag_runmultiple` to **lh_northwind_bronze**.
4. Run the master notebook. It calls:

```python
results = notebookutils.notebook.runMultiple(DAG, {"displayDAGViaGraphviz": True})
```

5. Confirm the DAG graph shows `Stage_Orders` before `Validate_Gold`.
6. Confirm each activity returns JSON in `exitVal`, including `rows_staged` of 300.
7. Confirm `dbo.ep10_orchestration_audit` has a new row.

The child notebooks build a small in-memory frame and do not write Delta tables, so the live run stays short and avoids concurrent Delta writes.

## Lab 3: offline simulator

```bash
python3 scripts/orchestration_simulator.py truth
python3 scripts/orchestration_simulator.py trap
python3 scripts/orchestration_simulator.py dag
python3 scripts/orchestration_simulator.py lookup
python3 scripts/orchestration_simulator.py all
python3 verify.py
```

## Lab 4: Apache Airflow reference

Open `airflow/dag_northwind_medallion_daily.py`. The tasks run `start >> stage_orders >> validate_gold >> publish_audit >> finish`. Default retries are 2, with a 5 minute retry delay. The schedule is 06:00 daily. Use this file as the DAG definition inside a Fabric Apache Airflow job when that item is available. The recording does not depend on creating an Airflow job.

## Sources checked

- Run, schedule, or use events to trigger a pipeline
- Fail activity
- Lookup activity
- ForEach activity
- Notebook activity
- Invoke pipeline activity
- Pipeline parameters and expressions
- NotebookUtils notebook run and orchestration
- NotebookUtils (former MSSparkUtils)
- Apache Airflow job concepts and quickstart
- Job scheduler
- Pipeline failure and error handling (dependency conditions and leaf status)
