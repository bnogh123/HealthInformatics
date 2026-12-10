"""Data access for the dashboard.

Reads the Gold tables from Databricks through a SQL warehouse when DATABRICKS_HOST,
DATABRICKS_TOKEN and DATABRICKS_HTTP_PATH are set; otherwise reads the CSV snapshots in
BI/sample_data/ so the app runs without cloud credentials.
"""
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
SAMPLE_DIR = Path(__file__).resolve().parent / "sample_data"
load_dotenv(BASE_DIR / ".env")

CATALOG = os.getenv("DATABRICKS_CATALOG", "workspace")
GOLD_TABLES = ["agg_participant_summary", "agg_daily_trends", "agg_weekly_activity",
               "agg_weekday_pattern", "agg_hourly_profile", "agg_sleep_next_day",
               "agg_weight_progress"]


def databricks_configured() -> bool:
    return all(os.getenv(k) for k in ("DATABRICKS_HOST", "DATABRICKS_TOKEN", "DATABRICKS_HTTP_PATH"))


def fetch_from_databricks(table: str) -> pd.DataFrame:
    from databricks import sql   # imported lazily: not needed in sample-data mode
    if table not in GOLD_TABLES:
        raise ValueError(f"unknown table {table}")   # table name is interpolated below
    with sql.connect(server_hostname=os.environ["DATABRICKS_HOST"].replace("https://", "").rstrip("/"),
                     http_path=os.environ["DATABRICKS_HTTP_PATH"],
                     access_token=os.environ["DATABRICKS_TOKEN"]) as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {CATALOG}.gold.{table}")
            return cur.fetchall_arrow().to_pandas()


def load_table(table: str, live: bool) -> pd.DataFrame:
    if live:
        return fetch_from_databricks(table)
    return pd.read_csv(SAMPLE_DIR / f"{table}.csv")
