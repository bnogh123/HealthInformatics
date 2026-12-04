"""
Configuration file: Set up the configurations of all files and common variables through this file.

REPLACE THE BELOW WITH YOUR CONFIGURATIONS
"""

import os
from pathlib import Path
from dotenv import load_dotenv   # pip install python-dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "ingested_data_1"
DDL_FILE = BASE_DIR / "Scripts/DDL.sql"
DML_FILE = BASE_DIR / "Scripts/DML.sql"

DB_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("MYSQL_PORT", "3306"))
DB_USER = os.getenv("MYSQL_USER", "root")
DB_PASSWORD = os.environ["MYSQL_PASSWORD"]      # no default on purpose
DB_NAME = os.getenv("MYSQL_DATABASE", "fitbit")
MYSQL_SSL_CA = os.getenv("MYSQL_SSL_CA") 

DATABRICKS_CATALOG = os.getenv("DATABRICKS_CATALOG", "workspace")