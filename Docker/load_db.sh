#!/usr/bin/env bash
# Builds the schema (DDL.sql) and loads the cleaned CSVs (DML.sql) into MySQL.
# Runs inside the `loader` container (mysql:8.0 image = has the mysql client).
# DML.sql uses RELATIVE paths ('ingested_data_1/...'), so we cd into the repo root.
set -euo pipefail

WORK_DIR="${WORK_DIR:-/work}"
export MYSQL_PWD="${MYSQL_ROOT_PASSWORD:-}"
MYSQL=(mysql --host="${MYSQL_HOST:-db}" --user=root --local-infile=1 --table)

cd "$WORK_DIR"

if ! compgen -G "ingested_data_1/s[12]_*.csv" > /dev/null; then
  echo "ERROR: no ingested_data_1/s1_*.csv / s2_*.csv found." >&2
  echo "Run the pipeline first:  docker compose run --rm pipeline" >&2
  exit 1
fi

echo "==> Creating schema (Scripts/DDL.sql)"
"${MYSQL[@]}" < Scripts/DDL.sql

echo "==> Loading data + validation + analytics (Scripts/DML.sql)"
"${MYSQL[@]}" < Scripts/DML.sql

echo
echo "Done. Connect with:  mysql -h 127.0.0.1 -P \${MYSQL_PORT:-3306} -u root -p fitbit"
