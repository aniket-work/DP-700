# DP-700 Episode 04: Lifecycle Management: Git Integration, Deployment Pipelines and Database Projects

Hands-on lab files for Episode 04 of the DP-700 exam prep series. The scenario continues with **Northwind Trail Outfitters** (a fictional outdoor retailer). The live Fabric work happens only in the lab workspace **`test-lab`**, inside a new Warehouse **`wh_northwind_analytics`**. The Git, branching, SQL database project and `fabric-cicd` parts run locally in a terminal or in Visual Studio Code, so no second workspace is needed.

## Learning objectives

By the end of this episode you can:

1. Configure version control in Fabric: connect a workspace to Azure DevOps or GitHub, read the Git item folder structure (`.platform`, or the older `item.metadata.json` and `item.config.json`), use branches and **Branch out to new workspace**, and resolve conflicts.
2. Implement database projects for a Fabric Warehouse: an SDK-style project with `Microsoft.Build.Sql`, schema files, pre-deployment and post-deployment scripts, Schema Compare, the `.dacpac` build output, and `SqlPackage` for CI/CD.
3. Create and configure deployment pipelines: stages, workspace assignment, compare and deploy, deployment rules, variable libraries, backward deployment, and automation with `fabric-cicd` and the REST APIs.
4. Choose the right lifecycle tool for a scenario: Git integration, deployment pipelines, database projects, variable libraries, or a combination.

## Exam skills touched

Domain 1, **Implement and manage an analytics solution**, skill group **Implement lifecycle management in Fabric**:

| Skill | Where in this episode |
|---|---|
| Configure version control | `git_structure/`: `.platform`, `definition/notebook-content.py`, legacy v1 files; branching `feature/store-kpi` to `main` |
| Implement database projects | `sql_project/`: `NorthwindAnalytics.sqlproj`, tables, view, stored procedure, pre and post deployment scripts |
| Create and configure deployment pipelines | `git_structure/parameter.yml` and `deploy.py` for `fabric-cicd` Dev to Test to Prod; cheat sheet for stages, rules and variable libraries |

## Folder contents

```
04-lifecycle-management/
  warehouse/
    01_create_northwind_warehouse.sql     tables, stored procedure, seed data, KPI view (run in wh_northwind_analytics)
    02_verify_warehouse_objects.sql       metadata, row counts, KPI view, idempotent upsert checks
  sql_project/
    NorthwindAnalytics.sqlproj            SDK-style project, Microsoft.Build.Sql, Fabric Data Warehouse target
    dbo/Tables/dim_store.sql, dim_product.sql, fact_sales.sql
    dbo/Views/vw_regional_kpi.sql         version 2 of the view (adds units_sold and avg_basket)
    dbo/StoredProcedures/usp_upsert_dim_store.sql
    Scripts/PreDeployment.sql             creates dbo.deployment_log if missing
    Scripts/PostDeployment.sql            seeds reference rows idempotently
  git_structure/
    NorthwindSales.Notebook/.platform     version 2 system file
    NorthwindSales.Notebook/definition/notebook-content.py
    pl_northwind_daily.DataPipeline/.platform and pipeline-content.json
    legacy_v1_example/item.metadata.json, item.config.json
    parameter.yml                         fabric-cicd find_replace and key_value_replace rules
    deploy.py                             fabric-cicd deployment script
  cheat_sheet.md
  practice_questions.md
  verify.py
```

## Lab guide

### Part A: Warehouse in test-lab

1. Open the workspace **test-lab**.
2. If `wh_northwind_analytics` does not exist, select **New item** > **Warehouse**, and name it `wh_northwind_analytics`.
3. Open the Warehouse SQL query editor, paste `warehouse/01_create_northwind_warehouse.sql`, and run it.
4. Refresh the explorer: `dbo.dim_store`, `dbo.dim_product` and `dbo.fact_sales` appear under **Schemas > dbo > Tables**, `dbo.vw_regional_kpi` under **Views**, and `dbo.usp_load_dim_store` under **Stored procedures**.
5. Run `warehouse/02_verify_warehouse_objects.sql` query by query. Expected: 5 stores before the upsert check, 6 after adding Calgary, 5 products, 300 sales rows, and 3 regions in the KPI view.

### Part B: SQL database project (local)

1. Install Visual Studio Code, the .NET SDK, and the **SQL Database Projects** and **SQL Server (mssql)** extensions.
2. Open the `sql_project` folder. Review `NorthwindAnalytics.sqlproj`: SDK-style, `Microsoft.Build.Sql`, target `Microsoft.Data.Tools.Schema.Sql.SqlDwUnifiedDatabaseSchemaProvider` (Fabric Data Warehouse).
3. Build: `dotnet build NorthwindAnalytics.sqlproj`. The output is `bin/Debug/NorthwindAnalytics.dacpac`.
4. Use **Schema Compare** in the Database Projects pane to compare the project with a `.dacpac` or a database, and review the differences before publishing.
5. Publish from CI/CD with SqlPackage:

```bash
sqlpackage /Action:Publish /SourceFile:bin/Debug/NorthwindAnalytics.dacpac /TargetConnectionString:"<warehouse connection string>"
```

Use `/Action:Script` first to review the change script without applying it.

### Part C: Git structure, branching and fabric-cicd (local)

1. Inspect `git_structure/`: every Fabric item is a folder named `<display name>.<item type>` with a `.platform` file and its definition files.
2. Create a local repository, commit on `main`, create `feature/store-kpi`, change `vw_regional_kpi`, commit, and merge back with a pull request.
3. Review `parameter.yml`: `find_replace` swaps Lakehouse and Warehouse names per environment, and `key_value_replace` points the pipeline activity at the notebook and workspace of the target stage.
4. `deploy.py TEST` deploys with `fabric-cicd` using the TEST values.

## Check the files

```bash
python verify.py
```
