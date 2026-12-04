"""
Using the config.py file, load ingested_data_1/ to MySQL using PyMySQL and SQLAcademy.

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

""" LOCAL VERSION
def make_engine():
    # No database in the URL: DDL.sql does CREATE DATABASE + USE fitbit.
    url = URL.create(
        "mysql+pymysql",
        username=config.DB_USER,
        password=config.DB_PASSWORD,
        host=config.DB_HOST,
        port=config.DB_PORT,
    )
    return create_engine(
        url,
        connect_args={"local_infile": 1, "charset": "utf8mb4"},
        pool_pre_ping=True,
    )"""

def make_engine():
    # No database in the URL: DDL.sql does CREATE DATABASE + USE fitbit.
    url = URL.create("mysql+pymysql", username=config.DB_USER,
                     password=config.db_password(), host=config.DB_HOST,
                     port=config.DB_PORT)
    connect_args = {"local_infile": 1, "charset": "utf8mb4"}
    if config.MYSQL_SSL_CA:
        connect_args["ssl"] = {"ca": config.MYSQL_SSL_CA}
    return create_engine(url, connect_args=connect_args, pool_pre_ping=True)


def split_statements(sql: str):
    sql = re.sub(r"--[^\n]*", "", sql)
    return [s.strip() for s in sql.split(";") if s.strip()]


def prepare_dml(sql: str) -> str:
    sql = re.sub(r"LOAD DATA\s+INFILE", "LOAD DATA LOCAL INFILE", sql)
    sql = sql.replace("'ingested_data_1/", "'" + config.DATA_DIR.as_posix() + "/")
    if os.linesep == "\r\n":
        sql = sql.replace("LINES TERMINATED BY '\\n'", "LINES TERMINATED BY '\\r\\n'")
    return sql


def preflight():
    """Stop before touching the database if the CSVs are missing or were not cleaned.

    DML.sql maps CSV columns by position, so a weight file that still has `Fat`
    would silently shift BMI / IsManualReport / LogId into the wrong columns.
    """
    sql = config.DML_FILE.read_text(encoding="utf-8")
    files = sorted(set(re.findall(r"'ingested_data_1/([^']+)'", sql)))
    missing = [f for f in files if not (config.DATA_DIR / f).exists()]
    if missing:
        sys.exit("Missing input files (run Automated_Ingestion.py and 'EDA.py clean'):\n  " + "\n  ".join(missing))
    for f in files:
        if "weightLogInfo" in f:
            with open(config.DATA_DIR / f, encoding="utf-8") as fh:
                header = fh.readline().strip().split(",")
            if "Fat" in header:
                sys.exit(f"{f} still has a Fat column: run 'EDA.py clean' before loading.")


def run_script(engine, path, transform=lambda s: s):
    sql = transform(path.read_text(encoding="utf-8"))
    raw = engine.raw_connection()  # the underlying PyMySQL connection
    try:
        cur = raw.cursor()
        if path == config.DML_FILE:
            try:
                cur.execute("SET GLOBAL local_infile = 1")  # needs privilege; ignored if already on
            except Exception:
                pass
        for stmt in split_statements(sql):
            head = " ".join(stmt.split())[:80]
            cur.execute(stmt)  # no args -> PyMySQL does not %-format the '%m/%d/%Y' strings
            if stmt.upper().startswith("LOAD DATA"):
                inserted = cur.rowcount
                cur.execute("SHOW COUNT(*) WARNINGS")
                warns = cur.fetchone()[0]
                print(f"{inserted:>9,} rows | {warns:,} warnings | {head}")
                if warns:
                    cur.execute("SHOW WARNINGS LIMIT 2")
                    for _level, code, msg in cur.fetchall():
                        if code != 1262:   # 1262 = extra trailing CSV columns ignored on purpose
                            print(f"            [{code}] {msg}")
            elif stmt.upper().startswith("SELECT"):
                for row in cur.fetchall():
                    print(row)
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
    preflight()

    engine = make_engine()
    if not args.dml_only:
        run_script(engine, config.DDL_FILE)
    run_script(engine, config.DML_FILE, prepare_dml)


if __name__ == "__main__":
    main()