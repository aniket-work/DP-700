#!/usr/bin/env python3
"""Offline orchestration simulator for DP-700 Episode 10.

Northwind Trail Outfitters. No Fabric connection is required.

Commands:
  python3 scripts/orchestration_simulator.py truth
  python3 scripts/orchestration_simulator.py trap
  python3 scripts/orchestration_simulator.py dag
  python3 scripts/orchestration_simulator.py lookup
  python3 scripts/orchestration_simulator.py all
"""
import json
import sys

DEPENDENCY_RULES = {
    "Succeeded": "Runs only when the upstream activity succeeded.",
    "Failed": "Runs only when the upstream activity failed.",
    "Completed": "Runs when the upstream activity succeeded or failed.",
    "Skipped": "Runs only when the upstream activity itself did not run.",
}


def dependency_runs(condition, upstream):
    if condition == "Succeeded":
        return upstream == "Succeeded"
    if condition == "Failed":
        return upstream == "Failed"
    if condition == "Completed":
        return upstream in ("Succeeded", "Failed")
    if condition == "Skipped":
        return upstream == "Skipped"
    raise ValueError(condition)


def cmd_truth():
    print("=== DEPENDENCY CONDITION TRUTH TABLE ===")
    print("Upstream status | Succeeded path | Failed path | Completed path | Skipped path")
    print("-" * 78)
    for upstream in ("Succeeded", "Failed", "Skipped"):
        cells = []
        for cond in ("Succeeded", "Failed", "Completed", "Skipped"):
            cells.append("RUN" if dependency_runs(cond, upstream) else "skip")
        print(f"{upstream:<15} | {cells[0]:<14} | {cells[1]:<11} | {cells[2]:<14} | {cells[3]}")
    print()
    for name, rule in DEPENDENCY_RULES.items():
        print(f"{name:<10} {rule}")
    print()
    print("Upon Completion cannot sit on the same activity beside Upon Success or Upon Failure.")
    print("Skipped is not the same as Failed: a skipped activity did not run.")


def pipeline_status(activity_failed, failure_branch, failure_branch_ends_with_fail, success_branch):
    """Leaf rule used by pipeline error handling.

    If the only path after a failed activity is an On failure branch, and that
    branch succeeds, the failed activity is not a leaf. The pipeline reports
    Succeeded. Ending the failure branch with Fail makes a leaf fail.
    If both On success and On failure paths exist, a skipped success path
    evaluates its failed parent, so the pipeline reports Failed.
    """
    if not activity_failed:
        return "Succeeded"
    if failure_branch and not success_branch:
        if failure_branch_ends_with_fail:
            return "Failed"
        return "Succeeded"
    if failure_branch and success_branch:
        return "Failed"
    return "Failed"


def cmd_trap():
    print("=== FALSE GREEN TRAP: ON FAILURE WITHOUT FAIL ===")
    rows = [
        ("Load fails, On failure logs an alert, no Fail activity", True, True, False, False),
        ("Load fails, On failure logs an alert, then Fail activity", True, True, True, False),
        ("Load fails, both On failure and On success paths exist", True, True, False, True),
        ("Load succeeds, On failure path is skipped", False, True, False, False),
        ("Load fails, no error handling path", True, False, False, False),
    ]
    print(f"{'Scenario':<62} | Pipeline")
    print("-" * 76)
    for label, failed, fb, ends, sb in rows:
        status = pipeline_status(failed, fb, ends, sb)
        mark = "TRAP" if status == "Succeeded" and failed else "ok"
        print(f"{label:<62} | {status:<9} {mark}")
    print()
    print("TRAP: an On failure branch that only logs, and then succeeds, leaves the pipeline Succeeded.")
    print("Fix: end that failure branch with a Fail activity, or keep an On success path beside On failure.")
    print("A green check mark is not proof that the midnight load wrote fresh data.")


def topo(activities):
    names = [a["name"] for a in activities]
    deps = {a["name"]: list(a.get("dependencies") or []) for a in activities}
    for name, parents in deps.items():
        for p in parents:
            if p not in deps:
                raise ValueError(f"unknown dependency {p} for {name}")
    ready = [n for n in names if not deps[n]]
    order = []
    seen = set()
    while ready:
        ready.sort()
        n = ready.pop(0)
        if n in seen:
            continue
        seen.add(n)
        order.append(n)
        for m in names:
            if m not in seen and all(p in seen for p in deps[m]):
                if m not in ready:
                    ready.append(m)
    if len(order) != len(names):
        raise ValueError("cycle in DAG")
    return order


def cmd_dag():
    print("=== RUNMULTIPLE DAG TOPOLOGICAL EXECUTION ===")
    dag = {
        "activities": [
            {"name": "Stage_Orders", "path": "10_child_stage_orders", "dependencies": [],
             "args": {"run_date": "2026-12-25", "env": "dev"}},
            {"name": "Validate_Gold", "path": "10_child_validate_gold", "dependencies": ["Stage_Orders"],
             "args": {"stage_result": "@activity('Stage_Orders').exitValue()"}},
            {"name": "Publish_Audit", "path": "10_orchestrate_dag_runmultiple", "dependencies": ["Validate_Gold"],
             "args": {}},
        ],
        "timeoutInSeconds": 600,
        "concurrency": 2,
    }
    order = topo(dag["activities"])
    print("concurrency:", dag["concurrency"])
    print("execution order:")
    exits = {
        "Stage_Orders": {"notebook": "10_child_stage_orders", "status": "Succeeded", "rows_staged": 300, "revenue": 9142.5},
        "Validate_Gold": {"notebook": "10_child_validate_gold", "status": "Succeeded", "rows_staged": 300, "expected_rows": 300},
        "Publish_Audit": {"notebook": "audit", "status": "Succeeded", "table": "dbo.ep10_orchestration_audit"},
    }
    for i, name in enumerate(order, 1):
        act = next(a for a in dag["activities"] if a["name"] == name)
        dep = ", ".join(act["dependencies"]) if act["dependencies"] else "(none)"
        print(f"  {i}. {name:<16} depends on {dep}")
        print(f"     exitVal {json.dumps(exits[name])}")
    print()
    print("Validate_Gold reads Stage_Orders with @activity('Stage_Orders').exitValue().")
    print("runMultiple shares one Spark session. Keep concurrency small when children write one Delta table.")


def cmd_lookup():
    print("=== LOOKUP LIMIT CHECKER ===")
    print("Lookup returns at most 5,000 rows. If the result is larger, the first 5,000 rows are returned.")
    print("Lookup output supports up to 4 MB. The activity fails if the output exceeds 4 MB.")
    print()
    cases = [
        ("store list", 6, 0.01),
        ("daily order keys", 4800, 1.8),
        ("order keys over row cap", 6200, 2.4),
        ("wide payload over size cap", 900, 4.6),
    ]
    print(f"{'Lookup':<28} | {'Rows':>6} | {'MB':>5} | Result")
    print("-" * 72)
    for name, rows, mb in cases:
        if mb > 4:
            result = "FAIL: output exceeds 4 MB"
        elif rows > 5000:
            result = "TRUNCATED: first 5,000 rows returned"
        else:
            result = "OK"
        print(f"{name:<28} | {rows:>6} | {mb:>5.2f} | {result}")
    print()
    print("ForEach parallel batch count maximum is 50.")
    print("Episode 07 live lesson: a parallel ForEach writing one new Delta table failed with DeltaProtocolConcurrentModification.")
    print("Use Sequential ForEach when iterations write the same Delta table.")


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    table = {"truth": cmd_truth, "trap": cmd_trap, "dag": cmd_dag, "lookup": cmd_lookup}
    if cmd == "all":
        for fn in (cmd_truth, cmd_trap, cmd_dag, cmd_lookup):
            fn()
            print()
        return
    if cmd not in table:
        print("usage: orchestration_simulator.py [truth|trap|dag|lookup|all]")
        sys.exit(2)
    table[cmd]()


if __name__ == "__main__":
    main()
