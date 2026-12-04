"""
Export the MySQL tables to a Databricks Unity Catalog Volume as Parquet (Bronze landing).

Layout:  <volume>/<Table>/batch_id=<timestamp>/part-0000.parquet

Databricks never connects to MySQL: this script pushes the files.
Needs DATABRICKS_HOST and DATABRICKS_TOKEN in the environment (read by databricks-sdk).
"""
import io
import time

import numpy as np
import pandas as pd
from databricks.sdk import WorkspaceClient
from sqlalchemy import text

import config
from load_to_mysql import make_engine

TABLES = ["CollectionSession", "Participant", "DailyActivity", "DailyCalories",
          "DailyIntensities", "DailySteps", "SleepDay", "HeartrateSeconds",
          "HourlyCalories", "HourlyIntensities", "HourlySteps",
          "MinuteCaloriesNarrow", "MinuteIntensitiesNarrow", "MinuteMETsNarrow",
          "MinuteStepsNarrow", "MinuteSleep", "WeightLogInfo"]
CHUNK_ROWS = 500_000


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

    with make_engine().connect() as conn:
        conn = conn.execution_options(stream_results=True)  # don't buffer millions of rows in memory
        for table in TABLES:
            query = text(f"SELECT * FROM `{config.DB_NAME}`.`{table}`")
            rows = 0
            for part, df in enumerate(pd.read_sql(query, conn, chunksize=CHUNK_ROWS)):
                path = f"{config.DATABRICKS_VOLUME_PATH}/{table}/batch_id={batch}/part-{part:04d}.parquet"
                w.files.upload(path, to_parquet(df), overwrite=True)
                rows += len(df)
            print(f"exported {table}: {rows:,} rows")

    print(f"done: batch_id={batch}")


if __name__ == "__main__":
    main()