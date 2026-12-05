# Databricks notebook source
# MAGIC %md
# MAGIC # 01 - Bronze: raw Parquet (Volume) -> Delta tables
# MAGIC * Source layout (written by `export_to_lakehouse.py`): `<volume>/<Table>/batch_id=<ts>/part-NNNN.parquet`
# MAGIC * Append-only and idempotent: a batch that is already in the table is skipped, so re-runs are safe.
# MAGIC * Data is stored as received. The only additions are lineage columns:
# MAGIC   `_batch_id`, `_source_table`, `_ingested_at`.
# MAGIC * Because the export is a full snapshot per run, Bronze keeps every snapshot; Silver de-duplicates.

# COMMAND ----------

from pyspark.sql import functions as F
from pyspark.sql.types import NullType

dbutils.widgets.text("catalog", "workspace")
dbutils.widgets.text("volume", "landing")

CATALOG = dbutils.widgets.get("catalog")
VOLUME = dbutils.widgets.get("volume")
LANDING = f"/Volumes/{CATALOG}/bronze/{VOLUME}"

# Keep in sync with TABLES in export_to_lakehouse.py
TABLES = ["CollectionSession", "Participant", "DailyActivity", "DailyCalories",
          "DailyIntensities", "DailySteps", "SleepDay", "HeartrateSeconds",
          "HourlyCalories", "HourlyIntensities", "HourlySteps",
          "MinuteCaloriesNarrow", "MinuteIntensitiesNarrow", "MinuteMETsNarrow",
          "MinuteStepsNarrow", "MinuteSleep", "WeightLogInfo"]

# COMMAND ----------

def landed_batches(table):
    """batch_id values present in the landing zone for a table, oldest first."""
    try:
        entries = dbutils.fs.ls(f"{LANDING}/{table}")
    except Exception:
        return []
    return sorted(e.name.rstrip("/").split("=", 1)[1]
                  for e in entries if e.name.startswith("batch_id="))


def loaded_batches(target):
    if not spark.catalog.tableExists(target):
        return set()
    return {r["_batch_id"] for r in spark.table(target).select("_batch_id").distinct().collect()}


def load_batch(table, batch_id, target):
    df = spark.read.parquet(f"{LANDING}/{table}/batch_id={batch_id}/")

    # A column that is entirely NULL (e.g. the dropped `Fat`) is written as Parquet "null" type,
    # which Delta cannot store. Nothing is lost by dropping it.
    null_cols = [f.name for f in df.schema.fields if isinstance(f.dataType, NullType)]
    if null_cols:
        print(f"   {table}: dropping all-null columns {null_cols}")
        df = df.drop(*null_cols)

    df = (df.withColumn("_batch_id", F.lit(batch_id))
            .withColumn("_source_table", F.lit(table))
            .withColumn("_ingested_at", F.current_timestamp()))
    (df.write.format("delta").mode("append")
       .option("mergeSchema", "true")
       .saveAsTable(target))
    return df.count()

# COMMAND ----------

summary = []
for table in TABLES:
    target = f"{CATALOG}.bronze.{table.lower()}"
    batches = landed_batches(table)
    if not batches:
        print(f"!! {table}: nothing in landing zone, skipped")
        continue
    new = [b for b in batches if b not in loaded_batches(target)]
    rows = sum(load_batch(table, b, target) for b in new)
    summary.append((table, len(batches), len(new), rows))
    print(f"{table:<26} batches={len(batches)} new={len(new)} rows_added={rows:,}")

display(spark.createDataFrame(summary, "table string, batches_in_landing int, batches_loaded int, rows_added long"))