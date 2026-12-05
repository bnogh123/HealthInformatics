# Databricks notebook source
# MAGIC %md
# MAGIC # 02 - Silver: cleaned, typed, de-duplicated
# MAGIC For every Bronze table:
# MAGIC 1. Drop rows with a NULL primary-key part.
# MAGIC 2. Keep the **latest** snapshot of each primary key (`_batch_id` desc).
# MAGIC 3. Rename columns to `snake_case`.
# MAGIC 4. Apply table-specific rules and add data-quality flags (flagged, never deleted).
# MAGIC 5. Log row counts and flag counts to `silver.dq_results`.
# MAGIC
# MAGIC Silver is rebuilt from Bronze on every run (overwrite), so the notebook is idempotent.

# COMMAND ----------

import re
from pyspark.sql import functions as F
from pyspark.sql.window import Window

dbutils.widgets.text("catalog", "workspace")
CATALOG = dbutils.widgets.get("catalog")

# Primary keys use the ORIGINAL (MySQL) column names.
PKS = {
    "CollectionSession":       ["sessionID"],
    "Participant":             ["participantID"],
    "DailyActivity":           ["participantID", "ActivityDate"],
    "DailyCalories":           ["participantID", "ActivityDay"],
    "DailyIntensities":        ["participantID", "ActivityDay"],
    "DailySteps":              ["participantID", "ActivityDay"],
    "SleepDay":                ["participantID", "SleepDay"],
    "HeartrateSeconds":        ["participantID", "Time"],
    "HourlyCalories":          ["participantID", "ActivityHour"],
    "HourlyIntensities":       ["participantID", "ActivityHour"],
    "HourlySteps":             ["participantID", "ActivityHour"],
    "MinuteCaloriesNarrow":    ["participantID", "ActivityMinute"],
    "MinuteIntensitiesNarrow": ["participantID", "ActivityMinute"],
    "MinuteMETsNarrow":        ["participantID", "ActivityMinute"],
    "MinuteStepsNarrow":       ["participantID", "ActivityMinute"],
    "MinuteSleep":             ["participantID", "date"],
    "WeightLogInfo":           ["participantID", "LogId"],
}

# Columns whose names would be mangled (or are ambiguous) by the generic snake_case rule.
OVERRIDES = {"METs": "mets", "BPM": "bpm", "Time": "reading_time",
             "date": "sleep_minute", "value": "sleep_state", "Date": "log_time"}

# Boolean flag column to count in the DQ log, per table.
FLAGS = {"dailyactivity": "non_wear_day", "heartrateseconds": "bpm_out_of_range",
         "sleepday": "sleep_implausible"}

# COMMAND ----------

def to_snake(name):
    if name in OVERRIDES:
        return OVERRIDES[name]
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name).lower()


def latest_per_key(df, keys):
    w = Window.partitionBy(*keys).orderBy(F.col("_batch_id").desc(), F.col("_ingested_at").desc())
    return df.withColumn("_rn", F.row_number().over(w)).filter("_rn = 1").drop("_rn")


# ---- table-specific rules (column names are already snake_case here) -------------------------
def t_dailyactivity(df):
    return (df
        # Fitbit not worn: zero steps and a full day of sedentary minutes (same rule as EDA.py)
        .withColumn("non_wear_day", (F.col("total_steps") == 0) & (F.col("sedentary_minutes") == 1440))
        .withColumn("total_active_minutes",
                    F.col("very_active_minutes") + F.col("fairly_active_minutes") + F.col("lightly_active_minutes")))


def t_heartrate(df):
    return df.withColumn("bpm_out_of_range", (F.col("bpm") < 40) | (F.col("bpm") > 200))


def t_sleepday(df):
    return (df
        .withColumn("sleep_efficiency",
                    F.round(F.col("total_minutes_asleep") / F.expr("nullif(total_time_in_bed, 0)"), 3))
        .withColumn("sleep_implausible", (F.col("total_minutes_asleep") < 120) | (F.col("total_minutes_asleep") > 720)))


def t_minutesleep(df):
    return df.withColumn("sleep_state_label",
                         F.when(F.col("sleep_state") == 1, "asleep")
                          .when(F.col("sleep_state") == 2, "restless")
                          .when(F.col("sleep_state") == 3, "awake")
                          .otherwise("unknown"))


def t_weight(df):
    # Fat is ~99% missing (MNAR) and was already dropped upstream in EDA.py; make sure it is gone.
    return (df.drop("fat")
              .withColumn("is_manual_report", F.col("is_manual_report").cast("boolean")))


TRANSFORMS = {"dailyactivity": t_dailyactivity, "heartrateseconds": t_heartrate,
              "sleepday": t_sleepday, "minutesleep": t_minutesleep, "weightloginfo": t_weight}

# COMMAND ----------

def build_silver(table):
    name = table.lower()
    bronze = spark.table(f"{CATALOG}.bronze.{name}")
    keys = PKS[table]

    bronze_rows = bronze.count()
    non_null = bronze.dropna(subset=keys)
    null_pk_rows = bronze_rows - non_null.count()

    deduped = latest_per_key(non_null, keys)
    deduped = deduped.drop("_source_table", "_ingested_at").withColumnRenamed("_batch_id", "_bronze_batch_id")
    renamed = deduped.toDF(*[c if c.startswith("_") else to_snake(c) for c in deduped.columns])

    silver = TRANSFORMS.get(name, lambda d: d)(renamed).withColumn("_silver_processed_at", F.current_timestamp())
    (silver.write.format("delta").mode("overwrite").option("overwriteSchema", "true")
           .saveAsTable(f"{CATALOG}.silver.{name}"))

    out = spark.table(f"{CATALOG}.silver.{name}")
    silver_rows = out.count()
    flag_col = FLAGS.get(name)
    flagged = out.filter(F.col(flag_col)).count() if flag_col else None

    # Hard checks: fail the job rather than publish a broken Silver table
    pk_snake = [to_snake(k) for k in keys]
    dup_pks = silver_rows - out.select(*pk_snake).distinct().count()
    assert silver_rows > 0, f"{name}: Silver is empty"
    assert dup_pks == 0, f"{name}: {dup_pks} duplicate primary keys survived de-duplication"

    return (name, bronze_rows, silver_rows, bronze_rows - null_pk_rows - silver_rows, null_pk_rows, flag_col, flagged)

# COMMAND ----------

results = []
for table in PKS:
    r = build_silver(table)
    results.append(r)
    print(f"{r[0]:<26} bronze={r[1]:>12,} silver={r[2]:>12,} dupes_removed={r[3]:>12,} null_pk={r[4]:,} {r[5] or ''}={r[6] if r[6] is not None else ''}")

# COMMAND ----------

# Data-quality audit log (append => history across runs)
dq = (spark.createDataFrame(
        results,
        "table_name string, bronze_rows long, silver_rows long, duplicates_removed long, "
        "null_pk_rows long, flag_column string, flagged_rows long")
      .withColumn("run_at", F.current_timestamp()))
dq.write.format("delta").mode("append").option("mergeSchema", "true").saveAsTable(f"{CATALOG}.silver.dq_results")
display(dq)