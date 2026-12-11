# Data Profiling and Quality Report

Source: [Fitbit Fitness Tracker Data](https://www.kaggle.com/datasets/arashnic/fitbit) (Kaggle), two collection sessions: 12 Mar to 12 Apr 2016 and 12 Apr to 12 May 2016. Profiling code: `Scripts/EDA.py eda`; raw outputs in `eda_output/`. Counts below are from the MySQL load (`Scripts/validate_mysql.py`) unless noted.

## 1. Volume

| Grain | Table | Rows |
|---|---|---:|
| Participant | `Participant` | 35 |
| Collection session | `CollectionSession` | 2 |
| Daily | `DailyActivity` | 1,373 |
| Daily | `DailyCalories`, `DailyIntensities`, `DailySteps` (each) | 940 |
| Daily | `SleepDay` | 410 |
| Weight log | `WeightLogInfo` | 98 |
| Hourly | `HourlyCalories`, `HourlyIntensities`, `HourlySteps` (each) | 46,008 |
| Minute | `MinuteCaloriesNarrow`, `MinuteIntensitiesNarrow`, `MinuteStepsNarrow` (each) | 2,780,760 |
| Minute | `MinuteMETsNarrow` | 2,760,120 |
| Minute | `MinuteSleep` | 382,780 |
| Second-level | `HeartrateSeconds` | 3,614,915 |

About 15 million rows in total across 17 tables, well above the 50,000-record threshold. Every MySQL row count matched its source CSV (19 of 20 validation checks pass; see section 4).

## 2. Schema and missingness

`EDA.py eda` prints `info()` and a null count for every source file. Findings:

- **`WeightLogInfo.Fat`**: almost entirely missing (a handful of non-null values in 98 rows). Missingness is not random: people who log body fat are those whose scale reports it. The column is dropped during cleaning rather than imputed.
- **Heart rate** exists for only 15 of 35 participants.
- **Sleep logs** exist for 24 of 35 participants; weight logs for 13 of 35, and 6 of those logged weight only once.
- **Sparsity by design:** the dataset is a crowd-sourced export, so participants have different devices and logging habits. Dashboard and aggregate tables therefore report how many participants contribute to each number.

## 3. Cleaning and data quality rules

| Rule | Where | Detail |
|---|---|---|
| Exact duplicate rows removed | `EDA.py clean` | `minuteSleep` (about 525 exact duplicate rows in the raw files) and `sleepDay` (3 duplicates in session 2); the primary key would reject them otherwise |
| Wide and narrow minute files unioned | `EDA.py clean` | Session 2 ships minute data in both layouts; the wide files are melted to long form and merged with the narrow ones, keeping one row per participant and minute so nothing is double counted |
| Type casting | DDL types and `EDA.py clean` | Timestamps and dates to `DATETIME`/`DATE`; `IsManualReport` to boolean |
| Imputation | `EDA.py clean` | `Fat` dropped (see above); no other values are imputed |
| Schema validation | `DDL.sql`, `validate_mysql.py` | Primary and foreign keys, `NOT NULL`, row counts per table, session date windows |
| Latest snapshot per key | `silver.py` | The export is a full snapshot per run; Silver keeps the newest row for each primary key |
| Flag, never delete | `silver.py` | `non_wear_day`, `bpm_out_of_range`, `sleep_implausible` mark suspicious rows; analysis decides whether to exclude them |
| Row counts logged | `silver.py` | Counts and flag totals written to `silver.dq_results` |

### Flagged anomalies (`eda_output/anomalies_summary.csv`)

| Check | Flagged | Of | Share |
|---|---:|---:|---:|
| Non-wear days (0 steps and 1,440 sedentary minutes) | 122 | 1,373 | 8.9% |
| Heart rate outside 40-200 bpm | 50 | 3,614,915 | 0.001% |
| Daily steps IQR outliers | 19 | 1,251 | 1.5% |
| Daily calories IQR outliers | 15 | 1,251 | 1.2% |
| Sleep under 2 hours | 15 | 410 | 3.7% |
| Sleep over 12 hours | 4 | 410 | 1.0% |

Non-wear days are excluded from the Gold activity aggregates, so averages describe days the device was worn.

## 4. Known validation warning

`validate_mysql.py` reports 19 passes and 1 warning: **`DailySteps` equals `DailyActivity.TotalSteps` except on 24 rows**. The two source files record the same quantity separately and disagree on a small number of days. We keep both as received and use `DailyActivity` for analysis.

## 5. Distributions and correlations (`eda_output/`)

Non-wear days excluded (1,251 participant-days):

| Measure | Mean | Median | Std | Min | Max |
|---|---:|---:|---:|---:|---:|
| Daily steps | 8,097 | 7,711 | 4,881 | 0 | 36,019 |
| Calories | 2,353 | 2,211 | 721 | 52 | 4,900 |
| Sedentary minutes | 959 | 1,019 | 284 | 0 | 1,440 |
| Minutes asleep (410 nights) | 419 | 433 | 119 | 58 | 796 |
| Heart rate (bpm, 3.6M readings) | 78.1 | 74 | 19.2 | 36 | 203 |

Daily steps are right-skewed (skew 0.79) and heart rate more so (1.29); both histograms are in `eda_output/` (`dist_daily_steps.png`, `dist_heart_rate.png`).

Spearman correlations (`correlations_spearman.csv`, `correlation_heatmap.png`):

- Steps and very-active minutes: **0.73** (strongest positive).
- Steps and calories: 0.51.
- Sedentary minutes and minutes asleep: **-0.57** (days spent in bed are sedentary days).
- Sedentary minutes and resting heart rate: 0.39.
- Steps and minutes asleep: -0.23 (weak; see the sleep finding in the executive summary).

## 6. Governance

- No names, emails or contact data in the dataset; participant IDs are the dataset's own anonymous numbers, kept as-is in every layer. This satisfies the course rule against ingesting personal information.
- Credentials are kept in the git-ignored `.env`; the Cloud SQL connection is encrypted through the Cloud SQL Auth Proxy.
- Raw and cleaned CSVs (600 MB) are git-ignored and regenerated by `Scripts/Automated_Ingestion.py`; only small aggregate snapshots (`BI/sample_data/`) are committed.
