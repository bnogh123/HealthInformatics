# Databricks notebook source
# MAGIC %md
# MAGIC # 00 - Setup (run once, BEFORE `export_to_lakehouse.py`)
# MAGIC Creates the Unity Catalog schemas and the landing Volume that the export script uploads Parquet into.

# COMMAND ----------

dbutils.widgets.text("catalog", "workspace")
dbutils.widgets.text("volume", "landing")

CATALOG = dbutils.widgets.get("catalog")
VOLUME = dbutils.widgets.get("volume")

for schema in ("bronze", "silver", "gold"):
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS {CATALOG}.{schema}")

spark.sql(f"CREATE VOLUME IF NOT EXISTS {CATALOG}.bronze.{VOLUME}")
print(f"Ready: /Volumes/{CATALOG}/bronze/{VOLUME}")