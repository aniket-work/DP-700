"""Offline preview of fabric-cicd find_replace rules in parameter.yml.

Usage: python simulate_params.py
Prints the NorthwindSales notebook text after the replacements for DEV, TEST and PROD.
It does not connect to Fabric and does not need any workspace ID.
"""
import os

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
params = yaml.safe_load(open(os.path.join(HERE, "parameter.yml"), encoding="utf-8"))
notebook = open(os.path.join(HERE, "NorthwindSales.Notebook", "definition", "notebook-content.py"), encoding="utf-8").read()
lines = [l for l in notebook.splitlines() if l.startswith(("SOURCE_LAKEHOUSE", "TARGET_WAREHOUSE"))]

for env in ["DEV", "TEST", "PROD"]:
    print(f"=== environment {env} ===")
    for line in lines:
        out = line
        for rule in params.get("find_replace", []):
            if rule.get("item_type", "Notebook") != "Notebook":
                continue
            repl = rule["replace_value"].get(env)
            if repl is not None:
                out = out.replace(rule["find_value"], repl)
        print("  " + out)
