# Architecture

## 1. End-to-end flow

```mermaid
flowchart LR
    K[Kaggle: Fitbit dataset<br/>2 collection sessions] -->|kagglehub<br/>Automated_Ingestion.py| CSV[ingested_data_1/<br/>raw CSVs]
    CSV -->|EDA.py clean<br/>dedupe, merge, cast| CLEAN[cleaned CSVs]
    CLEAN -->|DDL.sql + DML.sql<br/>load_to_mysql.py| SQL[(Cloud SQL MySQL 8.0<br/>OLTP, 3NF, 17 tables)]
    SQL -->|export_to_lakehouse.py<br/>Parquet batches| BR[Databricks Bronze<br/>volume workspace.bronze.landing]
    BR -->|bronze.py| B[Bronze Delta tables]
    B -->|silver.py<br/>dedupe, typing, DQ flags| S[Silver Delta tables]
    S -->|gold.py<br/>star schema + aggregates| G[Gold: 3 dims, 3 facts,<br/>7 aggregates]
    G -->|SQL warehouse| APP[Streamlit dashboard<br/>BI/app.py]
    G -.->|export_sample_data.py| SAMPLE[BI/sample_data CSVs<br/>offline fallback]
    SAMPLE -.-> APP
```

| Layer | Technology | Where it lives |
|---|---|---|
| Ingestion | Python, kagglehub, pandas | `Scripts/Automated_Ingestion.py`, `Localized_Ingestion.py` |
| Cleaning and profiling | pandas, matplotlib | `Scripts/EDA.py` (`clean`, `eda`), output in `eda_output/` |
| OLTP | MySQL 8.0 on Google Cloud SQL | `Scripts/DDL.sql`, `DML.sql`, `load_to_mysql.py`, `validate_mysql.py` |
| Lakehouse | Databricks (Delta Lake, Unity Catalog) Bronze, Silver, Gold | `Scripts/export_to_lakehouse.py`, `Scripts/databricks/*.py` |
| Dashboard | Streamlit, Altair | `BI/` |
| Packaging | Docker (one image for pipeline and dashboard), Compose | `Docker/` |
| Cloud deployment | `gcloud` scripts | `Scripts/gcp/` |

## 2. Relational model (OLTP)

17 tables in the `fitbit` database, normalized to third normal form (diagram: `Docs/EER.png`).

- **Parents:** `CollectionSession` (2 rows: 12 Mar to 12 Apr 2016, and 12 Apr to 12 May 2016) and `Participant` (35 rows).
- **Children (15 tables):** one per measurement grain: daily (`DailyActivity`, `DailyCalories`, `DailyIntensities`, `DailySteps`, `SleepDay`), hourly (`HourlyCalories`, `HourlyIntensities`, `HourlySteps`), minute (`MinuteCaloriesNarrow`, `MinuteIntensitiesNarrow`, `MinuteMETsNarrow`, `MinuteStepsNarrow`, `MinuteSleep`), second-level `HeartrateSeconds`, and `WeightLogInfo`.
- **Keys:** every table has a primary key (participant plus the time or log identifier, for example `WeightLogInfo(participantID, LogId)`). Every child has foreign keys to `Participant` and `CollectionSession`. `tests/test_sql_scripts.py` checks that each table has a primary key.
- **Why this shape:** each measurement is stored once, at its natural grain, with no repeated participant attributes. The source ships overlapping daily, hourly and minute files, so keeping them separate avoids update anomalies and lets constraints reject duplicate keys.

## 3. Lakehouse model (Medallion)

| Layer | Contents | Rules |
|---|---|---|
| Bronze | Parquet batches landed from MySQL (one folder per table and `batch_id`), loaded into Delta tables | Append only and idempotent (a batch already loaded is skipped), data as received plus `_batch_id`, `_source_table`, `_ingested_at` |
| Silver | Typed, cleaned Delta tables | Drop rows with a null key part, keep the latest snapshot per key, `snake_case` names, data-quality flags (`non_wear_day`, `bpm_out_of_range`, `sleep_implausible`) that mark rows but never delete them, row counts logged to `silver.dq_results` |
| Gold | Star schema plus dashboard aggregates | See below |

### Gold star schema (as implemented in `gold.py`)

```mermaid
erDiagram
    dim_participant ||--o{ fact_daily_activity : "participant_id"
    dim_participant ||--o{ fact_hourly_activity : "participant_id"
    dim_participant ||--o{ fact_heart_rate_daily : "participant_id"
    dim_date ||--o{ fact_daily_activity : "date_key"
    dim_date ||--o{ fact_hourly_activity : "date_key"
    dim_date ||--o{ fact_heart_rate_daily : "date_key"
    dim_session ||--o{ fact_daily_activity : "session_id"
    dim_session ||--o{ fact_hourly_activity : "session_id"

    dim_participant { string participant_id PK }
    dim_date { int date_key PK }
    dim_session { int session_id PK }
    fact_daily_activity { string participant_id FK
        int date_key FK
        int session_id FK }
    fact_hourly_activity { string participant_id FK
        int date_key FK
        int session_id FK }
    fact_heart_rate_daily { string participant_id FK
        int date_key FK }
```

- **Grain:** `fact_daily_activity` = participant x day (activity, sleep and heart rate joined); `fact_hourly_activity` = participant x hour; `fact_heart_rate_daily` = participant x day from second-level readings (out-of-range readings excluded, resting heart rate = 10th percentile).
- **Aggregates (one per business question):** `agg_participant_summary`, `agg_daily_trends`, `agg_weekly_activity`, `agg_weekday_pattern`, `agg_hourly_profile`, `agg_sleep_next_day`, `agg_weight_progress`. They use window functions: rolling 7-day average, running total, `rank`, `dense_rank`, `ntile`, `lag` and `lead`.
- **Integrity check:** `gold.py` ends with an assertion that no fact row lacks a matching `dim_date` or `dim_participant` row.
- **Slowly changing dimensions:** all dimensions are **Type 1 (overwrite)**. The data is a fixed two-month snapshot and participant IDs are pseudonymous, so there are no changing attributes worth versioning. If attributes such as age group or device model were added and could change, `dim_participant` would move to Type 2 (effective-from, effective-to and current-flag columns).
- **Relationship to `fitbit dimensional model.png` (repo root):** that diagram is the original design draft (a fact constellation with `dim_time`, `dim_import_batch` and minute-level facts). The Gold layer implements the part of it the dashboard needs (three dimensions, three facts). Minute-level facts and `dim_time` were left out because no business question needs minute grain; the minute data remains available in Silver.

## 4. OLTP versus Lakehouse: why both

| Concern | MySQL (OLTP) | Databricks Gold (OLAP / Lakehouse) |
|---|---|---|
| Purpose | Source of truth with enforced integrity (keys, foreign keys, types) | Analytical reads: scans and aggregations across millions of rows |
| Shape | Normalized (3NF), one table per measurement grain | Denormalized star schema and pre-aggregated tables |
| Writes | Row-level inserts and updates with constraints | Bulk, overwrite or append in batches |
| Reads | Point lookups and joins on keys | Wide scans, window functions, group-bys |
| Scale-out | Single instance (`db-f1-micro` here) | Distributed Spark, storage separate from compute |
| History | Current state | Delta tables keep versions (time travel) and batch lineage via `batch_id` |
| Cost model | Billed while the instance runs | Compute is started on demand and stops when idle |

**Trade-off we accepted:** two copies of the data, and an export step between them. In exchange, the analytical workload (about 15 million rows of minute and second-level data) never touches the transactional database, and the dashboard reads small pre-aggregated Gold tables instead of scanning raw measurements.

## 5. Platform choice and security

- **Cloud:** Google Cloud Platform (the course's primary platform) for Cloud SQL and the project, plus Databricks Free Edition for the lakehouse. Databricks Free Edition runs on Databricks-managed infrastructure rather than inside the GCP project, so data moves between the two with the workspace token.
- **Access:** teammates are added with narrow IAM roles on their own Google accounts (`Scripts/gcp/add_teammate.sh`), connect to Cloud SQL through the Cloud SQL Auth Proxy (encrypted, IAM-authorized), and have their own MySQL users.
- **Secrets:** `.env` holds passwords and the Databricks token and is git-ignored. `.env_example` documents the variables without values. The dashboard never needs the MySQL password.
- **Privacy:** the dataset contains no names or contact details; participant IDs are the dataset's own anonymous numbers.
- **Cost control:** `Scripts/gcp/teardown_gcp.sh stop|start|delete` pauses or removes Cloud SQL. The Databricks SQL warehouse stops itself when idle.
