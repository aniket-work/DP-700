"""Deploy the Northwind Trail Outfitters Fabric items with fabric-cicd.

Usage (in a pipeline or locally, after signing in with Azure CLI or a service principal):
    python deploy.py TEST

The environment name selects the replacement values in parameter.yml.
Install first:  pip install fabric-cicd
"""
import os
import sys

from azure.identity import AzureCliCredential
from fabric_cicd import FabricWorkspace, publish_all_items, unpublish_all_orphan_items

environment = sys.argv[1] if len(sys.argv) > 1 else "DEV"

# Workspace IDs come from environment variables or pipeline secrets, never from source control.
workspace_id = os.environ[f"FABRIC_WORKSPACE_ID_{environment}"]

workspace = FabricWorkspace(
    workspace_id=workspace_id,
    repository_directory=os.path.dirname(os.path.abspath(__file__)),
    environment=environment,
    item_type_in_scope=["Notebook", "DataPipeline"],
    token_credential=AzureCliCredential(),
)

publish_all_items(workspace)
unpublish_all_orphan_items(workspace)
print(f"Deployment to {environment} finished")
