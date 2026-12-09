"""
Export the MySQL tables to a Databricks Unity Catalog Volume as Parquet (Bronze landing).

Also sets up the medallion layout first (idempotent, safe to re-run):

    <catalog>.bronze.<volume>   managed volume: raw Parquet landing zone (this script writes here)
    <catalog>.silver            empty schema: cleaned/typed Delta tables (built in a notebook)
    <catalog>.gold              empty schema: aggregates / analytics tables (built in a notebook)

Volume layout:  <volume>/<Table>/batch_id=<timestamp>/part-0000.parquet

Databricks never connects to MySQL: this script pushes the files.
Needs DATABRICKS_HOST and DATABRICKS_TOKEN in the environment (read by databricks-sdk).
"""
import io
import time

import numpy as np
import pandas as pd
from databricks.sdk import WorkspaceClient
from databricks.sdk.errors import DatabricksError, NotFound
from databricks.sdk.service.catalog import VolumeType
from sqlalchemy import text

import config
from load_to_mysql import make_engine

TABLES = ["CollectionSession", "Participant", "DailyActivity", "DailyCalories",
          "DailyIntensities", "DailySteps", "SleepDay", "HeartrateSeconds",
          "HourlyCalories", "HourlyIntensities", "HourlySteps",
          "MinuteCaloriesNarrow", "MinuteIntensitiesNarrow", "MinuteMETsNarrow",
          "MinuteStepsNarrow", "MinuteSleep", "WeightLogInfo"]
CHUNK_ROWS = 500_000

LAYERS = ("bronze", "silver", "gold")
FALLBACK_CATALOG = "workspace"     # default catalog in Free Edition; always exists


# ---- lakehouse setup ----------------------------------------------------------
def ensure_catalog(w: WorkspaceClient, name: str) -> str:
    """Return `name` if it exists or can be created, otherwise fall back to 'workspace'."""
    if name == FALLBACK_CATALOG:
        return name
    try:
        w.catalogs.get(name)
        return name
    except NotFound:
        pass
    except DatabricksError as e:                       # e.g. no permission to see it
        print(f"catalog {name} not readable ({str(e)[:80]}), using {FALLBACK_CATALOG} instead")
        return FALLBACK_CATALOG
    try:
        w.catalogs.create(name=name)
        print(f"created catalog {name}")
        return name
    except DatabricksError as e:                       # Free Edition may refuse custom catalogs
        print(f"catalog {name} refused ({str(e)[:80]}), using {FALLBACK_CATALOG} instead")
        return FALLBACK_CATALOG


def ensure_schema(w: WorkspaceClient, catalog: str, schema: str) -> None:
    try:
        w.schemas.get(f"{catalog}.{schema}")
    except NotFound:
        w.schemas.create(name=schema, catalog_name=catalog)
        print(f"created schema {catalog}.{schema}")


def ensure_volume(w: WorkspaceClient, catalog: str, schema: str, volume: str) -> None:
    try:
        w.volumes.read(f"{catalog}.{schema}.{volume}")
    except NotFound:
        w.volumes.create(catalog_name=catalog, schema_name=schema, name=volume,
                         volume_type=VolumeType.MANAGED)
        print(f"created volume {catalog}.{schema}.{volume}")


def setup_lakehouse(w: WorkspaceClient) -> str:
    """Create catalog, bronze/silver/gold schemas and the bronze volume. Returns the volume path."""
    catalog = ensure_catalog(w, config.DATABRICKS_CATALOG)
    for layer in LAYERS:
        ensure_schema(w, catalog, layer)
    ensure_volume(w, catalog, "bronze", config.DATABRICKS_VOLUME)

    volume_path = f"/Volumes/{catalog}/bronze/{config.DATABRICKS_VOLUME}"
    print("catalog :", catalog)
    print("volume  :", volume_path)
    print("silver  :", f"{catalog}.silver")
    print("gold    :", f"{catalog}.gold")
    return volume_path


# ---- export -------------------------------------------------------------------
def to_parquet(df: pd.DataFrame) -> io.BytesIO:
    for col in df.select_dtypes(np.unsignedinteger).columns:
        df[col] = df[col].astype("int64")                  # avoid decimal(20,0) in Spark
    buf = io.BytesIO()
    df.to_parquet(buf, index=False, coerce_timestamps="us",
                  allow_truncated_timestamps=True)         # Spark rejects ns timestamps
    buf.seek(0)
    return buf


def main():
    batch = time.strftime("%Y%m%dT%H%M%S")
    w = WorkspaceClient()                                  # reads DATABRICKS_HOST / DATABRICKS_TOKEN
    w.current_user.me()                                    # fail fast if host/token are wrong

    volume_path = setup_lakehouse(w)

    with make_engine().connect() as conn:
        conn = conn.execution_options(stream_results=True)  # don't buffer millions of rows in memory
        for table in TABLES:
            query = text(f"SELECT * FROM `{config.DB_NAME}`.`{table}`")
            rows = 0
            for part, df in enumerate(pd.read_sql(query, conn, chunksize=CHUNK_ROWS)):
                path = f"{volume_path}/{table}/batch_id={batch}/part-{part:04d}.parquet"
                w.files.upload(path, to_parquet(df), overwrite=True)
                rows += len(df)
            print(f"exported {table}: {rows:,} rows")

    print(f"done: batch_id={batch}")


if __name__ == "__main__":
    main()
    print("done exporting to lakehouse!")