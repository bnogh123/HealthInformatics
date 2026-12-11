# Scope Approval Document (Milestone 2)

> This restates the project scope as built. If it differs from the one-page document submitted on Canvas for Milestone 2, replace this file with the approved version.

**Team:** Team 7 (4 members). **Domain:** consumer health technology: wellness-program analytics on fitness-tracker data.

## Problem statement

A wellness-program manager cannot tell from raw tracker exports who is engaged, when activity happens, or how reliable the data is. We build an end-to-end cloud data platform that answers those questions.

## Data census

| Source | Type | Volume | Notes |
|---|---|---|---|
| [Fitbit Fitness Tracker Data](https://www.kaggle.com/datasets/arashnic/fitbit) (Kaggle) | Batch CSV files, two collection sessions (12 Mar to 12 Apr 2016, 12 Apr to 12 May 2016) | 30 files, about 600 MB, about 15 million rows after cleaning (17 tables) | Daily, hourly, minute and second-level activity, calories, intensity, METs, steps, heart rate, sleep and weight; 35 participants |

Meets the volume rule (more than 50,000 records). The two sessions have different file layouts, which have to be cleaned, unioned and joined. Participants are identified only by the dataset's anonymous IDs, so no PII is ingested.

## Architecture and stack

| Layer | Choice |
|---|---|
| Ingestion | Python (`kagglehub`, pandas): automated download, cleaning and profiling |
| Relational (OLTP) | MySQL 8.0 on Google Cloud SQL, 3NF with keys and foreign keys |
| Analytical (Lakehouse) | Databricks (Delta Lake) with Bronze, Silver and Gold layers; Gold is a star schema with aggregates |
| Interactive application | Streamlit dashboard on the Gold layer |
| Packaging | Docker and Docker Compose; `gcloud` scripts for the cloud resources |
| Cloud | Google Cloud Platform plus Databricks Free Edition |

See `Docs/Architecture.md` for diagrams and the OLTP versus lakehouse trade-offs.

## Core business questions

1. Who is engaged and who is not?
2. Is activity trending up or down for each person?
3. Which days and hours should challenges and nudges target?
4. Does a poor night's sleep reduce next-day activity?
5. Is weight changing for those who log it?

## Deliverables mapped to the course layers

| Course layer | Where |
|---|---|
| Ingestion engine | `Scripts/Automated_Ingestion.py`, `Scripts/EDA.py clean` |
| Relational layer | `Scripts/DDL.sql`, `DML.sql`, `load_to_mysql.py`, `validate_mysql.py`; `Docs/EER.png` |
| Analytical layer | `Scripts/databricks/bronze.py`, `silver.py`, `gold.py` |
| Interactive application | `BI/app.py` |
| DevOps and delivery | `Docker/`, `Scripts/gcp/`, `run_pipeline.sh`, `tests/` |

## Scope decisions

- **CI/CD:** the course instructor confirmed that a CI/CD pipeline (GitHub Actions) is not required for this project, so none is included. Automated tests (`pytest`) and Docker packaging are provided and run locally.
- **Optional extensions:** none (no streaming, LLM or data-quality framework).
- **Platform:** GCP for Cloud SQL; Databricks Free Edition for the lakehouse.
