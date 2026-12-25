# DP-700 Episode 04 Cheat Sheet: Lifecycle Management

## Git integration (version control)

- Configured at the **workspace** level. One workspace connects to **one branch** of one repository folder.
- Providers: **Azure DevOps** (cloud), **GitHub** and **GitHub Enterprise** (cloud).
- Supported items include notebooks, Lakehouses, Warehouses, pipelines, Dataflow Gen2, environments, semantic models, reports, SQL database, Eventhouse, Eventstream, KQL database and variable libraries. Some item types are still in preview.
- Item folder name: `<display name>.<item type>`, for example `NorthwindSales.Notebook`.
- System files: version 2 uses **`.platform`** (metadata plus `logicalId`). Version 1 used **`item.metadata.json`** and **`item.config.json`**. A folder has either `.platform` or the two v1 files, never all three.
- **`logicalId`** links the workspace item to its Git representation across workspaces. Never change it.
- **Commit** sends workspace changes to Git. **Update all** brings Git changes into the workspace. **Undo** reverts uncommitted workspace changes.
- **Branch out to new workspace**: creates a new workspace connected to a new or existing branch, for isolated development.
- **Conflict**: the same item changed in both the workspace and Git. Commit is disabled. Resolve by **Accept incoming changes** (Git wins), **Keep current content** (workspace wins), reverting to the last synced state, or resolving in Git.
- Best practice: each developer works in a separate branched workspace, and merges through pull requests.

## Deployment pipelines

- Move content between stages, typically **Development, Test, Production** (2 to 10 stages).
- Each stage is assigned one workspace. Deployment copies items from the source stage and overwrites the paired items in the target stage.
- **Compare** shows New, Different, Missing and Same items before you deploy. You can deploy selected items.
- **Deployment rules** change configuration during deployment: data source rules, parameter rules, and default Lakehouse rules for notebooks. Rules are set on the **target** stage.
- **Variable libraries** store variables with alternative **value sets** per stage or environment. Supported by pipelines, notebooks (NotebookUtils), shortcuts, dataflows and more. Variable libraries are supported by Git integration and deployment pipelines.
- **Backward deployment**: deploy from a later stage to an earlier empty stage, for example to bootstrap development from production.
- **Autobinding**: deployed items reconnect to their dependencies in the target stage. Use **Select related** to include dependencies.
- Automation: deployment pipelines **REST APIs**, or **fabric-cicd** and the Fabric REST APIs from Azure DevOps or GitHub Actions.

## Database projects

- **SQL database projects** in Visual Studio Code (SQL Database Projects extension plus SQL Server (mssql) extension) or Azure Data Studio / Visual Studio.
- Only **SDK-style** projects are supported for Fabric Data Warehouse: `<Sdk Name="Microsoft.Build.Sql" ... />`.
- Target platform for Fabric Data Warehouse: `Microsoft.Data.Tools.Schema.Sql.SqlDwUnifiedDatabaseSchemaProvider`.
- The project is the **desired state** of the schema. Source files are plain `.sql` definitions, ideal for Git.
- `dotnet build` validates the project and produces a **`.dacpac`**.
- **Schema Compare** compares project, dacpac or database and can generate a change script.
- **SqlPackage** `/Action:Publish` deploys the dacpac; `/Action:Script` produces the script; `/Action:Extract` creates a dacpac from a database.
- **Pre-deployment** scripts run before schema changes; **post-deployment** scripts run after, for example to seed reference data. Keep them idempotent.
- `DropObjectsNotInSource` can delete objects missing from the project. Be careful in production.

## fabric-cicd

- Open source Python library that publishes Fabric items from a Git repository to a workspace.
- `parameter.yml` sits in the root of `repository_directory` and replaces environment specific values based on the `environment` argument.
- `find_replace` replaces text in any file; `key_value_replace` replaces values found by JSONPath in JSON or YAML files; `.platform` files are excluded.

## Decision table

| Need | Best fit |
|---|---|
| Track history, review changes, collaborate with branches and pull requests | Git integration |
| Promote tested content from Dev to Test to Prod inside Fabric | Deployment pipelines |
| Manage Warehouse or SQL database schema as code, compare schemas, deploy dacpac | SQL database projects |
| Change environment specific values such as Lakehouse IDs or connection strings | Variable libraries, deployment rules, or fabric-cicd parameter.yml |
| Fully automated CI/CD from a repository | Git plus fabric-cicd or REST APIs in Azure DevOps or GitHub Actions |
