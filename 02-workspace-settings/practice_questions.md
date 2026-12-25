# DP-700 Episode 02: Practice Questions

Five original scenario questions about workspace settings. Try each one before reading the answer. All companies are fictional.

---

## Question 1

Northwind Trail Outfitters runs a scheduled Spark job definition every night at 01:00. The job must start with a **predictable session start of about 5 seconds**, and its Environment libraries should already be installed when the session starts. Starter Pool starts are fast on most nights but occasionally take several minutes. What should you configure?

- A. A custom live pool with an active window that covers the nightly schedule, with the Environment published in Full mode
- B. The Starter Pool with a higher maximum node count
- C. High concurrency mode for notebooks
- D. A longer Spark session timeout in the Jobs settings

**Answer: A**

- **A is correct.** Custom live pools keep dedicated clusters warm during an active window that you control, so sessions start in about 5 seconds. In Full mode the Environment libraries are baked into the hydrated cluster, which removes per session library installation time.
- **B is wrong.** Starter Pools are pre-warmed on a best effort basis, so fast starts are not guaranteed. More nodes add scale, not predictable startup.
- **C is wrong.** High concurrency shares a running session between notebooks of the same user; it does not guarantee a warm cluster for a scheduled Spark job definition.
- **D is wrong.** The session timeout controls how long an idle interactive session stays alive, not how quickly a new session starts.

---

## Question 2

A data engineer at Northwind opens **five notebooks** during the morning. Each notebook uses the **same default Lakehouse** and the **same Spark compute settings**. The engineer wants the second to fifth notebooks to start quickly **without starting a new Spark session** for each one, and wants to reduce compute cost. Which feature should you enable in the workspace Spark settings?

- A. Dynamic executor allocation
- B. High concurrency mode for notebooks
- C. Optimistic job admission
- D. Autologging for machine learning models

**Answer: B**

- **B is correct.** High concurrency mode lets compatible notebooks share one running Spark session, each with its own isolated execution state. Sessions are shared when they belong to the same user, use the same default Lakehouse and use the same Spark compute settings. Only the notebook that starts the shared session is billed.
- **A is wrong.** Dynamic executor allocation changes how many executors a session uses, not how many sessions are started.
- **C is wrong.** Optimistic job admission controls how Spark jobs are admitted to the capacity.
- **D is wrong.** Autologging records machine learning parameters and metrics.

---

## Question 3

Northwind copies files from an **Amazon S3** bucket into a Lakehouse through a **shortcut**. The same files are read many times each day by notebooks and reports, and the team wants to **reduce egress costs** for these repeated cross cloud reads. What should you configure?

- A. Turn on OneLake diagnostics and send events to a Lakehouse
- B. Turn on the shortcut cache in the workspace OneLake settings and choose a retention period between 1 and 28 days
- C. Install OneLake file explorer on the engineers' computers
- D. Assign the workspace to a domain

**Answer: B**

- **B is correct.** Shortcut caching stores files read through external shortcuts in a cache for the workspace, so later reads are served from the cache. It supports GCS, S3, S3 compatible and on-premises data gateway shortcuts, and the retention period can be 1 to 28 days. Files larger than 1 GB are not cached.
- **A is wrong.** OneLake diagnostics records who accessed what and when; it does not cache data.
- **C is wrong.** OneLake file explorer is a Windows desktop integration for browsing and uploading files.
- **D is wrong.** Domains organize workspaces for discovery and governance; they do not affect caching.

---

## Question 4

A Fabric admin creates a domain named **Retail** and adds the Northwind workspace admins as **domain contributors**. One workspace admin wants to assign the workspace `test-lab` to the Retail domain. Where does the workspace admin do this, and what else must be true?

- A. In the admin portal Domains tab; the workspace admin must also be a domain admin
- B. In the workspace settings of `test-lab`; the user must have the Admin role in that workspace
- C. In the Lakehouse settings; the user must have the Contributor role in the workspace
- D. In the capacity settings; the user must be a capacity admin

**Answer: B**

- **B is correct.** Domain contributors assign the workspaces they administer in the settings of the workspace itself. They do not have access to the Domains tab in the admin portal, and they must have the Admin role in the workspace.
- **A is wrong.** The Domains tab is used by Fabric admins and domain admins, not by domain contributors.
- **C is wrong.** Domain assignment is a workspace setting, and the Contributor workspace role is not enough.
- **D is wrong.** Capacity settings do not assign domains, although admins can assign workspaces to a domain *by capacity* from the domain page.

---

## Question 5

Northwind plans to run **production** Apache Airflow DAGs in Fabric that must be ready at any time of day, including complex DAGs with many parallel tasks. The team does not want the Airflow runtime to shut down when it is idle. Which Apache Airflow runtime setting should you choose for the workspace?

- A. The Starter Pool, because it starts instantaneously
- B. A custom pool with a Large compute node, extra nodes and autoscale enabled
- C. A Spark custom pool with dynamic executor allocation
- D. High concurrency mode for pipeline activities

**Answer: B**

- **B is correct.** A custom Airflow pool is always on until it is manually paused and is suggested for production. It lets you choose the compute node size (Large for complex or production DAGs), add extra nodes (each adds capacity for three more workers) and enable autoscale.
- **A is wrong.** The Starter Pool starts quickly but shuts down after 20 minutes of inactivity, and it is suggested for development.
- **C is wrong.** Spark pools run Spark workloads, not the Apache Airflow runtime.
- **D is wrong.** High concurrency is a Spark session sharing feature for notebooks and pipeline activities.
