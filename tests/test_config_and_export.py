import io

import pandas as pd
import pyarrow.parquet as pq
import pytest

import config
import export_to_lakehouse


def test_db_password_required(no_cloud):
    with pytest.raises(RuntimeError):
        config.db_password()


def test_db_password_read_from_environment(monkeypatch):
    monkeypatch.setenv("MYSQL_PASSWORD", "secret")
    assert config.db_password() == "secret"


def test_volume_path_matches_catalog_schema_volume():
    assert config.DATABRICKS_VOLUME_PATH == "/Volumes/{}/{}/{}".format(
        config.DATABRICKS_CATALOG, config.DATABRICKS_SCHEMA, config.DATABRICKS_VOLUME)


def test_to_parquet_avoids_unsigned_and_nanosecond_types():
    df = pd.DataFrame({"id": pd.Series([1, 2], dtype="uint64"),
                       "ts": pd.to_datetime(["2016-03-12 00:00:01", "2016-03-12 00:00:02"])})
    schema = pq.read_table(io.BytesIO(export_to_lakehouse.to_parquet(df).read())).schema
    assert str(schema.field("id").type) == "int64"          # Spark would read uint64 as decimal(20,0)
    assert str(schema.field("ts").type).startswith("timestamp[us")  # Spark rejects ns timestamps
