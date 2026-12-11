# Docker

Containerized pipeline: Python ingestion/cleaning/EDA -> MySQL 8.0 (OLTP). Requires Docker with Compose v2.

## One-time setup
```bash
cd Docker
cp .env.example .env          # set MYSQL_ROOT_PASSWORD and your Kaggle credentials
mkdir -p ../ingested_data_1 ../eda_output
```

## Run
```bash
docker compose run --rm pipeline     # Kaggle download -> EDA.py clean -> EDA.py eda
docker compose up -d db              # start MySQL (waits for healthcheck)
docker compose run --rm loader       # runs Scripts/DDL.sql then Scripts/DML.sql
```
Individual pipeline steps: `docker compose run --rm pipeline ingest|clean|eda`.

## Dashboard
```bash
docker compose --profile dashboard up --build dashboard    # http://localhost:8501
```
Uses live Databricks data if the repo-root `.env` has `DATABRICKS_HOST`, `DATABRICKS_TOKEN` and `DATABRICKS_HTTP_PATH`; otherwise the CSV snapshot in `BI/sample_data/`.

Connect from Workbench or the CLI: host `127.0.0.1`, port `MYSQL_PORT` (default 3306), user `root`, database `fitbit`.

## Reset
```bash
docker compose down        # stop containers, keep the database
docker compose down -v     # also delete the database volume and Kaggle cache
```

## Files
| File | Purpose |
|---|---|
| `Dockerfile` | Python 3.12 image with requirements, `Scripts/` and `BI/` |
| `docker-compose.yml` | `db` (MySQL), `loader` (DDL+DML), `pipeline` (Python) and `dashboard` (Streamlit) services |
| `run_pipeline.sh` | Pipeline entrypoint inside the container |
| `load_db.sh` | Runs DDL.sql / DML.sql inside the loader container |
| `.env.example` | Config template; copy to `.env` (never commit `.env`) |
