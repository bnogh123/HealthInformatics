"""
Configuration file: Set up the configurations of all files and common variables through this file.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# --- folders / SQL scripts ---
DATA_DIR = BASE_DIR / "ingested_data_1"
DDL_FILE = BASE_DIR / "Scripts/DDL.sql"
DML_FILE = BASE_DIR / "Scripts/DML.sql"

# --- MySQL connection (override with environment variables / docker-compose) ---
DB_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("MYSQL_PORT", "3306"))
DB_USER = os.getenv("MYSQL_USER", "root")
DB_PASSWORD = os.getenv("MYSQL_PASSWORD", "Dbookworm")
DB_NAME = os.getenv("MYSQL_DATABASE", "fitbit")  # created by DDL.sql