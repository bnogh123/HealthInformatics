"""The Streamlit app runs end to end on the committed sample data (no Databricks needed)."""
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

import db

APP = str(Path(__file__).resolve().parent.parent / "BI" / "app.py")

EXPECTED_COLUMNS = {
    "agg_participant_summary": {"participant_id", "avg_daily_steps", "non_wear_pct", "engagement_segment"},
    "agg_daily_trends": {"participant_id", "activity_date", "total_steps", "steps_7d_avg"},
    "agg_weekly_activity": {"participant_id", "week_start", "avg_daily_steps", "wow_change_pct"},
    "agg_weekday_pattern": {"day_name", "day_of_week_iso", "avg_steps"},
    "agg_hourly_profile": {"hour_of_day", "is_weekend", "avg_steps"},
    "agg_sleep_next_day": {"sleep_bucket", "bucket_order", "nights", "avg_next_day_steps"},
    "agg_weight_progress": {"participant_id", "weigh_ins", "weight_change_kg"},
}


@pytest.mark.parametrize("table", db.GOLD_TABLES)
def test_sample_snapshot_has_expected_columns(table):
    df = pd.read_csv(db.SAMPLE_DIR / f"{table}.csv")
    assert not df.empty
    assert EXPECTED_COLUMNS[table] <= set(df.columns)


def test_snapshot_is_internally_consistent():
    summary = pd.read_csv(db.SAMPLE_DIR / "agg_participant_summary.csv")
    daily = pd.read_csv(db.SAMPLE_DIR / "agg_daily_trends.csv")
    assert summary["participant_id"].is_unique and len(summary) == 35
    assert set(daily["participant_id"]) <= set(summary["participant_id"])


def test_app_renders_on_sample_data(no_cloud):
    at = AppTest.from_file(APP, default_timeout=120).run()
    assert not at.exception
    assert [t.label[0] for t in at.tabs] == list("12345")
    assert len(at.metric) == 4
