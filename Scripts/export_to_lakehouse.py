"""
Export MySQL content to Azure LakeHouse (Bronze Level)
"""

import io, time
import pandas as pd
from sqlalchemy import text
from databricks.sdk import WorkspaceClient
import config
from load_to_mysql import make_engine

TABLES = ["CollectionSession", "Participant", "DailyActivity", "DailyCalories",
          "DailyIntensities", "DailySteps", "SleepDay", "HeartrateSeconds",
          "HourlyCalories", "HourlyIntensities", "HourlySteps",
          "MinuteCaloriesNarrow", "MinuteIntensitiesNarrow", "MinuteMETsNarrow",
          "MinuteStepsNarrow", "MinuteSleep", "WeightLogInfo"]
VOL = f"/Volumes/{config.DATABRICKS_CATALOG}/bronze/landing"
batch = time.strftime("%Y%m%dT%H%M%S")
w = WorkspaceClient()                       # reads DATABRICKS_HOST / DATABRICKS_TOKEN

with make_engine().connect().execution_options(stream_results=True) as conn:
    for t in TABLES:
        q = text(f"SELECT * FROM `{config.DB_NAME}`.`{t}`")
        for i, df in enumerate(pd.read_sql(q, conn, chunksize=500_000)):
            for c in df.select_dtypes("uint").columns:
                df[c] = df[c].astype("int64")             # avoid decimal(20,0) in Spark
            buf = io.BytesIO()
            df.to_parquet(buf, index=False, coerce_timestamps="us",
                          allow_truncated_timestamps=True)  # Spark rejects ns timestamps
            buf.seek(0)
            w.files.upload(f"{VOL}/{t}/batch_id={batch}/part-{i:04d}.parquet", buf, overwrite=True)
        print("exported", t)