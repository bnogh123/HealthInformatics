"""
Central configuration. Every script imports this module, so paths and credentials live in one place.
"""

import os
from pathlib import Path

from dotenv import load_dotenv   # pip install python-dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

# ---- paths -----------------------------------------------------------------
SCRIPTS_DIR = BASE_DIR / "Scripts"
DATA_DIR = BASE_DIR / "ingested_data_1"
EDA_OUTPUT_DIR = BASE_DIR / "eda_output"
DDL_FILE = SCRIPTS_DIR / "DDL.sql"
DML_FILE = SCRIPTS_DIR / "DML.sql"

# ---- MySQL -----------------------------------------------------------------
DB_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("MYSQL_PORT", "3306"))
DB_USER = os.getenv("MYSQL_USER", "root")
DB_NAME = os.getenv("MYSQL_DATABASE", "fitbit")
MYSQL_SSL_CA = os.getenv("MYSQL_SSL_CA") or None   # empty string -> no SSL verification file


def db_password() -> str:
    password = os.getenv("MYSQL_PASSWORD")
    if not password:
        raise RuntimeError("MYSQL_PASSWORD is not set (put it in .env or the container environment).")
    return password


# ---- Databricks (Bronze landing volume) ---------------------------------------
DATABRICKS_CATALOG = os.getenv("DATABRICKS_CATALOG", "workspace")
DATABRICKS_SCHEMA = os.getenv("DATABRICKS_SCHEMA", "bronze")
DATABRICKS_VOLUME = os.getenv("DATABRICKS_VOLUME", "landing")
DATABRICKS_VOLUME_FULLNAME = f"{DATABRICKS_CATALOG}.{DATABRICKS_SCHEMA}.{DATABRICKS_VOLUME}"
DATABRICKS_VOLUME_PATH = f"/Volumes/{DATABRICKS_CATALOG}/{DATABRICKS_SCHEMA}/{DATABRICKS_VOLUME}"
DATABRICKS_JOB_ID = os.getenv("DATABRICKS_JOB_ID")