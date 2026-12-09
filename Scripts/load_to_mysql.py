"""
Run DDL.sql and DML.sql against MySQL (PyMySQL + SQLAlchemy), loading ingested_data_1/.

Usage:  python load_to_mysql.py            (DDL + DML)
        python load_to_mysql.py --dml-only (keep schema, reload data)
"""
import argparse
import os
import re
import sys

from sqlalchemy import create_engine
from sqlalchemy.engine import URL

import config


def make_engine():
    # No database in the URL: DDL.sql does CREATE DATABASE + USE fitbit.
    url = URL.create("mysql+pymysql", username=config.DB_USER, password=config.db_password(),
                     host=config.DB_HOST, port=config.DB_PORT)
    connect_args = {"local_infile": 1, "charset": "utf8mb4"}
    if config.MYSQL_SSL_CA:
        connect_args["ssl"] = {"ca": config.MYSQL_SSL_CA}
    return create_engine(url, connect_args=connect_args, pool_pre_ping=True)


def split_statements(sql):
    sql = re.sub(r"--[^\n]*", "", sql)                     # strip comments
    return [s.strip() for s in sql.split(";") if s.strip()]


def prepare_dml(sql):
    sql = sql.replace("'ingested_data_1/", f"'{config.DATA_DIR.as_posix()}/")   # absolute CSV paths
    if os.linesep == "\r\n":
        sql = sql.replace("LINES TERMINATED BY '\\n'", "LINES TERMINATED BY '\\r\\n'")
    return sql


def run_script(engine, path, transform=lambda s: s):
    raw = engine.raw_connection()                          # underlying PyMySQL connection
    try:
        cur = raw.cursor()
        for stmt in split_statements(transform(path.read_text(encoding="utf-8"))):
            if stmt.upper().startswith("SELECT"):
                continue                                   # DML's checks/analytics: validate_mysql.py covers them
            cur.execute(stmt)                              # no args, so '%m/%d/%Y' is not %-formatted
            if stmt.upper().startswith("LOAD DATA"):
                print(f"{cur.rowcount:>9,} rows | {' '.join(stmt.split())[:80]}")
            raw.commit()
        print(f"Finished {path.name}")
    finally:
        raw.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dml-only", action="store_true")
    args = ap.parse_args()

    if not config.DATA_DIR.exists():
        sys.exit(f"{config.DATA_DIR} not found. Run Automated_Ingestion.py and 'EDA.py clean' first.")

    engine = make_engine()
    if not args.dml_only:
        run_script(engine, config.DDL_FILE)
    run_script(engine, config.DML_FILE, prepare_dml)


if __name__ == "__main__":
    main()
    print("Loaded to MySQL!")