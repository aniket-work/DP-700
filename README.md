# DP-700 Exam Prep: Implementing Data Engineering Solutions Using Microsoft Fabric

A hands-on study repository for **Exam DP-700: Implementing Data Engineering Solutions Using Microsoft Fabric**, the exam for **Microsoft Certified: Fabric Data Engineer Associate**.

The series has 12 episodes. Each episode pairs the exam skills for one topic with a lab you build yourself in Microsoft Fabric, using notebooks, SQL, KQL, pipelines and sample data stored in this repository. All labs follow one fictional scenario, **Northwind Trail Outfitters**, an outdoor retailer, in a lab workspace named `test-lab`.

> This is an independent study resource. It is not affiliated with, endorsed by or sponsored by Microsoft.

## Contents

- [Objective](#objective)
- [What you will get out of this](#what-you-will-get-out-of-this)
- [Exam domains](#exam-domains-skills-measured-as-of-october-19-2026)
- [Prerequisites](#prerequisites)
- [Episodes](#episodes)
- [Recommended study path](#recommended-study-path)
- [Repository structure](#repository-structure)
- [Official resources](#official-resources)

## Objective

The goal of this repository is to help you prepare for DP-700 by doing the work, not only reading about it. The exam tests whether you can implement, secure, ingest, transform, monitor and optimize data engineering solutions in Microsoft Fabric. Each episode therefore maps a group of skills from the official study guide to a concrete lab, so you can practise the task, see the result, and learn the rules and traps the exam tends to test.

By the end of the series you should be able to connect each exam skill to something you have built, and to choose the right Fabric item, tool or setting for a given scenario.

## What you will get out of this

- **Coverage of all three exam domains.** The 12 episodes follow the skills measured as of October 19, 2026, from workspace settings and security to ingestion, real-time intelligence, monitoring and optimization.
- **Step-by-step lab guides.** Every episode folder has a README that walks through the lab in Microsoft Fabric.
- **Ready-to-use lab files.** Notebooks, SQL and KQL scripts, pipeline and Dataflow Gen2 definitions, Apache Airflow DAG examples, a SQL database project and Git integration samples.
- **Synthetic sample data.** All sample data is fictional and safe to upload to your own workspace.
- **Exam notes and decision tables.** Cheat sheets in Episodes 01 to 05, exam rules, decision matrices and takeaways inside the episode READMEs, and a complete cheat sheet for Episodes 01 to 12 in Episode 12.
- **Practice questions with explanations.** Original practice questions are included for Episodes 01 to 05 and 11, plus 10 questions in the Episode 12 complete cheat sheet.
- **Offline practice.** Several episodes include Python simulators and demos that run locally without a Fabric workspace, for example permission evaluation, governance policies, audit log analysis, SCD and watermark loads, and orchestration.
- **Local checks.** Each episode folder has a `verify.py` script that checks the sample files.

## Exam domains (skills measured as of October 19, 2026)

| Domain | Weight | Episodes |
|---|---|---|
| Implement and manage an analytics solution | 30 to 35% | 02, 04, 05, 06, 10 |
| Ingest and transform data | 30 to 35% | 03, 07, 08, 09, 11 |
| Monitor and optimize an analytics solution | 30 to 35% | 12 |

Episode 01 is an orientation to the exam and to Microsoft Fabric foundations across all domains.

| Exam detail | Value |
|---|---|
| Passing score | 700 or greater (scaled score) |
| Exam time | 100 minutes |

## Prerequisites

The official study guide describes the expected candidate as someone with subject matter expertise in data loading patterns, data architectures and orchestration processes, who is skilled at working with data using SQL, PySpark and KQL. Before you start, it helps to have:

- **Basic SQL**, including SELECT queries, joins, aggregations and simple DDL.
- **Basic Python or PySpark**, enough to read a notebook and follow DataFrame transformations.
- **Familiarity with core data concepts**, such as tables, files, batch versus streaming data, and fact and dimension tables.
- **Access to Microsoft Fabric** with permission to create a workspace on a Fabric capacity you are allowed to use, so you can follow the labs.
- **Python 3** on your computer to run `verify.py` and the offline scripts. They use only the Python standard library.
- **Git**, to clone this repository.

If you are new to Fabric, start with Episode 01, which introduces the exam and the core Fabric building blocks.

## Episodes

| # | Episode | Length | Exam focus | Folder | YouTube Video |
|---|---|---|---|---| --- |
| 01 | DP-700 Exam Overview and Microsoft Fabric Foundations | 20 to 22 min | All domains (orientation) | [01-exam-overview-and-fabric-foundations](01-exam-overview-and-fabric-foundations/) | coming soon |
| 02 | Configuring Fabric Workspace Settings: Spark, OneLake, Domains and Apache Airflow | 20 to 22 min | Implement and manage | [02-workspace-settings](02-workspace-settings/) | coming soon |
| 03 | Lakehouse Essentials: Delta Tables, PySpark and SQL | 22 to 25 min | Ingest and transform | [03-lakehouse-pyspark-sql](03-lakehouse-pyspark-sql/) | coming soon |
| 04 | Lifecycle Management: Git Integration, Deployment Pipelines and Database Projects | 22 to 25 min | Implement and manage | [04-lifecycle-management](04-lifecycle-management/) | coming soon |
| 05 | Security and Governance Part 1: Workspace, Item and OneLake Security | 19 to 20 min | Implement and manage | [05-security-onelake-access](05-security-onelake-access/) | coming soon |
| 06 | Security and Governance Part 2: RLS, CLS, OLS, Dynamic Data Masking, Labels, Endorsement and Audit Logs | 18 to 19 min | Implement and manage | [06-security-masking-governance](06-security-masking-governance/) | coming soon |
| 07 | Data Pipelines and Dataflows Gen2: Batch Ingestion | 19 to 20 min | Ingest and transform | [07-pipelines-and-dataflows](07-pipelines-and-dataflows/) | coming soon |
| 08 | Loading Patterns: Full, Incremental, Dimensional Models and SCD | 22 to 25 min | Ingest and transform | [08-loading-patterns-dimensional-models](08-loading-patterns-dimensional-models/) | coming soon |
| 09 | OneLake Shortcuts, Mirroring and Choosing Data Stores and Tools | 22 to 25 min | Ingest and transform | [09-shortcuts-mirroring-data-stores](09-shortcuts-mirroring-data-stores/) | coming soon |
| 10 | Orchestration: Scheduling, Triggers, Parameters and Notebook/Pipeline Patterns | 22 to 25 min | Implement and manage | [10-orchestration](10-orchestration/) | coming soon |
| 11 | Real-Time Intelligence: Eventstreams, Eventhouse, KQL and Streaming | 24 to 25 min | Ingest and transform | [11-real-time-intelligence](11-real-time-intelligence/) | coming soon |
| 12 | Monitoring, Troubleshooting, Performance Optimization and Exam Strategy | 29 to 30 min | Monitor and optimize | [12-monitoring-optimization-exam-strategy](12-monitoring-optimization-exam-strategy/) | coming soon |

## Recommended study path

1. **Review the exam outline.** Read the [official DP-700 study guide](https://learn.microsoft.com/en-us/credentials/certifications/resources/study-guides/dp-700) and compare its skill list with the Episodes table above.
2. **Set up your environment.** Clone this repository and create your own Fabric workspace, for example `test-lab`, on a capacity you are allowed to use.
3. **Work through the episodes in order, 01 to 12.** Later labs reuse items built earlier, such as the Lakehouse `lh_northwind_bronze` from Episode 01 and the Warehouse `wh_northwind_analytics` from Episode 04.
4. **For each episode:**
   1. Read the episode README to see which exam skills it covers.
   2. Follow the lab guide in your own Fabric workspace: upload the sample data, import the notebook, and run the SQL or KQL scripts as described.
   3. Run the offline scripts if the episode includes them.
   4. Run `python verify.py` inside the episode folder to check the sample files.
   5. Review the cheat sheet or exam notes. If the episode includes practice questions, answer them before reading the explanations.
5. **Revise by domain.** Use the Exam focus column to revisit the episodes for any domain where you feel less confident.
6. **Finish with Episode 12.** Review the [complete cheat sheet](12-monitoring-optimization-exam-strategy/exam_prep/DP700_Complete_Cheat_Sheet.md), work through its 10 practice questions, and read the exam strategy notes.
7. **Check your readiness.** Try the official practice assessment linked below before you book the exam.

## Repository structure

| Path | What it contains |
|---|---|
| `README.md` in each episode folder | Exam skills covered, lab guide and file list for that episode |
| `data/` | Synthetic sample data (CSV, JSON, JSONL, Parquet) |
| `notebooks/` | Fabric notebooks in PySpark and Spark SQL |
| `sql/`, `warehouse/` | T-SQL scripts for the Warehouse and the SQL analytics endpoint |
| `kql/` | KQL scripts for the Eventhouse |
| `pipeline/`, `pipelines/`, `dataflow/` | Pipeline and Dataflow Gen2 definitions |
| `airflow/` | Apache Airflow DAG examples |
| `scripts/` | Data generators and offline simulators |
| `cheat_sheet.md`, `exam_prep/` | Exam notes, decision tables and practice questions |
| `practice_questions.md`, `practice-questions.md` | Practice questions with explanations |
| `verify.py` | Local check of the sample files |

Not every folder contains every type of file. Each episode README lists the files in its folder.

## Official resources

- [Study guide for Exam DP-700](https://learn.microsoft.com/en-us/credentials/certifications/resources/study-guides/dp-700)
- [Microsoft Certified: Fabric Data Engineer Associate](https://learn.microsoft.com/en-us/credentials/certifications/fabric-data-engineer-associate/)
- [Legacy practice assessment for DP-700 on Microsoft Learn](https://aka.ms/DP700-LearnPA)
