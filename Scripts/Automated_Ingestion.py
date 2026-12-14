"""
Automated ingestion of the Kaggle Fitbit dataset (arashnic/fitbit).

Automated extraction (API): dataset pulled from the Kaggle API, no manual downloads
Batch ingestion: every CSV processed in a single run
Error handling: download retries, per-file isolation, non-zero exit on failure
Schema validation: required columns checked, empty files rejected
Record counts + schema docs: reports/ingestion_report.csv (rows, columns, nulls, column names)
"""
import re
import sys
import time
from pathlib import Path
import kagglehub
import pandas as pd
from kagglehub.exceptions import KaggleApiHTTPError
import config

KAGGLE_DATASET = "arashnic/fitbit"
SESSION_1_START_DATE = "3.12.16"
REQUIRED_COLUMNS = {"Id"}
MAX_RETRIES = 3
BACKOFF_SECONDS = 5

OUTPUT_DIR = Path(config.DATA_DIR)
REPORT_PATH = OUTPUT_DIR.parent / "reports" / "ingestion_report.csv"

def download_dataset():
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            print(f"Downloading {KAGGLE_DATASET} (attempt {attempt}/{MAX_RETRIES})")
            return Path(kagglehub.dataset_download(KAGGLE_DATASET))
        except KaggleApiHTTPError as e:
            status = getattr(getattr(e, "response", None), "status_code", None)
            if status in (401, 403):
                raise RuntimeError(
                    "Kaggle authentication failed. Check KAGGLE_USERNAME / KAGGLE_KEY.") from e
            error = e
        except Exception as e:
            error = e

        if attempt == MAX_RETRIES:
            raise RuntimeError(
                f"Kaggle download failed after {MAX_RETRIES} attempts. Check network access and that kagglehub is installed.") from error
        wait = BACKOFF_SECONDS * 2 ** (attempt - 1)
        print(f"Download failed ({error}). Retrying in {wait}s...")
        time.sleep(wait)

def ingest_file(f):
    dates = re.findall(r"\d+\.\d+\.\d+", f.parent.name)
    if len(dates) < 2:
        return "invalid_folder", None

    try:
        df = pd.read_csv(f, encoding="cp1252")
    except pd.errors.EmptyDataError:
        return "empty", None
    if df.empty:
        return "empty", None

    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        print(f"Schema anomaly in {f.name}: missing columns {sorted(missing)}")
        return "schema_error", None

    report = {
        "file": None,
        "rows": len(df),
        "columns": df.shape[1],
        "null_cells": int(df.isna().sum().sum()),
        "column_names": "|".join(df.columns),
    }

    session = 1 if dates[0] == SESSION_1_START_DATE else 2
    df["session"] = session
    output_path = OUTPUT_DIR / f"s{session}_{f.name}"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)

    report["file"] = output_path.name
    report["session"] = session
    return "ingested", report

def main():
    folder = download_dataset()
    print("Kaggle Ingestion Complete!")

    results = {"ingested": 0, "invalid_folder": 0, "empty": 0, "schema_error": 0, "failed": 0}
    report_rows = []
    for f in sorted(folder.rglob("*.csv")):
        try:
            status, report = ingest_file(f)
        except Exception as e:
            print(f"FAILED {f.name}: {e}")
            status, report = "failed", None
        results[status] += 1
        if report:
            report_rows.append(report)
        print(f"{status}: {f.name}")
    if report_rows:
        REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
        report_df = pd.DataFrame(report_rows)[
            ["file", "session", "rows", "columns", "null_cells", "column_names"]]
        report_df.to_csv(REPORT_PATH, index=False)
        print(f"Total records ingested: {report_df['rows'].sum():,} "
              f"across {len(report_df)} files -> {REPORT_PATH}")
    print(f"DataFrame Ingestion Complete! {results}")
    if results["ingested"] == 0 or results["failed"] or results["schema_error"]:
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())