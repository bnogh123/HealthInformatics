"""Static checks on the OLTP scripts: DDL and DML agree with each other and with the lakehouse export."""
import re

import config
import export_to_lakehouse
import load_to_mysql

DDL = config.DDL_FILE.read_text(encoding="utf-8")
DML = config.DML_FILE.read_text(encoding="utf-8")


def ddl_tables():
    return re.findall(r"CREATE TABLE\s+(\w+)", DDL, flags=re.I)


def test_ddl_defines_17_tables():
    assert len(ddl_tables()) == 17


def test_every_table_has_a_primary_key():
    code = re.sub(r"--[^\n]*", "", DDL)                      # comments may contain ';'
    for block in re.split(r"CREATE TABLE", code, flags=re.I)[1:]:
        assert re.search(r"PRIMARY KEY", block.split(";")[0], flags=re.I), block[:60]


def test_dml_only_loads_tables_that_ddl_creates():
    loaded = set(re.findall(r"INTO TABLE\s+(\w+)", DML, flags=re.I))
    assert loaded and loaded <= set(ddl_tables())


def test_lakehouse_export_covers_exactly_the_ddl_tables():
    assert set(export_to_lakehouse.TABLES) == set(ddl_tables())


def test_split_statements_strips_comments_and_splits():
    stmts = load_to_mysql.split_statements("-- hello\nSELECT 1; -- trailing\nSELECT 2;")
    assert stmts == ["SELECT 1", "SELECT 2"]


def test_prepare_dml_makes_csv_paths_absolute():
    out = load_to_mysql.prepare_dml("LOAD DATA LOCAL INFILE 'ingested_data_1/x.csv'")
    assert config.DATA_DIR.as_posix() in out
