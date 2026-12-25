# DP-700 Episode 04 Practice Questions: Lifecycle Management

## Question 1

Northwind Trail Outfitters connects the development workspace to a Git branch. A developer changes the notebook `NorthwindSales` in the workspace, and at the same time a colleague merges a different change to the same notebook into the branch. The Git status shows **Conflict**. What should the team do?

- A. Commit the workspace changes, which overwrites the branch
- B. Open **Resolve Conflicts** and choose **Accept incoming changes** or **Keep current content** for the notebook
- C. Disconnect the workspace from Git and reconnect it
- D. Delete the notebook and sync again

**Answer: B**

When the same item changes in both the workspace and the remote branch, the status is Conflict and Commit is disabled. **Resolve Conflicts** lets you accept the incoming Git version or keep the current workspace version for each item. You can also revert to the last synced state or resolve the conflict in Git. Disconnecting loses the connection history and does not merge anything.

## Question 2

A developer wants an isolated workspace to build a new KPI view without affecting colleagues in the shared development workspace. Which Git integration option should the developer use?

- A. Branch out to new workspace
- B. Backward deployment
- C. Deployment rules
- D. Schema Compare

**Answer: A**

**Branch out to new workspace** creates a new workspace connected to a new or existing branch, so the developer can work in isolation and later merge through a pull request. Backward deployment moves content between deployment pipeline stages. Deployment rules change configuration between stages. Schema Compare belongs to database projects.

## Question 3

Northwind manages the schema of `wh_northwind_analytics` as code. The team wants to build a validated artifact in CI and deploy it to each environment with a command line tool. Which combination is correct?

- A. Build with `dotnet build` to produce a `.dacpac`, then deploy with `SqlPackage /Action:Publish`
- B. Export the warehouse as a `.pbix`, then import it in each environment
- C. Use **Update all** in Git integration to deploy the schema
- D. Use `OPTIMIZE` to write the schema to each environment

**Answer: A**

An SDK-style SQL database project builds with `dotnet build` and produces a `.dacpac`, a compiled model of the desired schema. `SqlPackage /Action:Publish` compares the dacpac with the target and applies the changes. `/Action:Script` generates the script for review first.

## Question 4

In a deployment pipeline, a notebook in the Test stage must use the Test Lakehouse as its default Lakehouse, but the notebook deployed from Development points to the Development Lakehouse. What should you configure?

- A. A default Lakehouse deployment rule on the notebook in the Test stage
- B. A Git conflict resolution
- C. A post-deployment script
- D. Branch out to new workspace

**Answer: A**

Deployment rules are configured on the **target** stage. For notebooks, a **default Lakehouse rule** changes the default Lakehouse during deployment. Variable libraries are another option for environment specific values in supported items.

## Question 5

Northwind deploys items from Git to Test and Production with `fabric-cicd`. The committed notebook contains the Development Lakehouse name. What is the recommended way to replace it per environment?

- A. Edit the notebook by hand in each workspace after every deployment
- B. Add a `find_replace` rule in `parameter.yml` with TEST and PROD replacement values
- C. Rename the `.platform` file for each environment
- D. Turn off Git integration

**Answer: B**

`parameter.yml` in the repository directory lets `fabric-cicd` replace values based on the `environment` passed to `FabricWorkspace`. `find_replace` replaces text values such as Lakehouse names or IDs. `.platform` files are intentionally excluded from parameterization.

## Question 6

A production workspace already contains finished content, and the team creates a new deployment pipeline. They want to fill the Development and Test stages from Production. Which feature do they use?

- A. Backward deployment
- B. Branch out to new workspace
- C. Schema Compare
- D. Undo in Git integration

**Answer: A**

Backward deployment deploys content from a later stage to an earlier stage, and is commonly used to populate empty earlier stages when a pipeline is created from an existing production workspace.
