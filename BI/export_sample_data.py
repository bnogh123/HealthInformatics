"""Snapshot the Gold aggregate tables to BI/sample_data/*.csv.

The dashboard (BI/app.py) falls back to these files when no Databricks credentials are
configured, so the project can be reviewed without access to the workspace.
Run after the Gold notebook:  python BI/export_sample_data.py
"""
from pathlib import Path

from db import GOLD_TABLES, fetch_from_databricks

OUT = Path(__file__).resolve().parent / "sample_data"


def main():
    OUT.mkdir(exist_ok=True)
    for table in GOLD_TABLES:
        df = fetch_from_databricks(table)
        df.to_csv(OUT / f"{table}.csv", index=False)
        print(f"{table:<26} {len(df):>6,} rows")


if __name__ == "__main__":
    main()
