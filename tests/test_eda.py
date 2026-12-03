# unit tests for Scripts/EDA.py
# each test builds a tiny fake ingested_data_1 folder, so no real Fitbit data is needed

import pandas as pd
import pytest

import EDA

DATA = "ingested_data_1"


# write one fake s1_/s2_ CSV into the fake data folder
def write_csv(folder, name, rows):
    pd.DataFrame(rows).to_csv(folder / name, index=False)


# fake workspace: tmp folder with ingested_data_1/ inside, used as the working directory
@pytest.fixture
def workspace(tmp_path, monkeypatch):
    data = tmp_path / DATA
    data.mkdir()
    monkeypatch.chdir(tmp_path)                       # EDA.py uses relative paths
    monkeypatch.setattr(EDA, "OUTPUT_DIR", tmp_path / "eda_output")

    # dailyActivity: participant 1 has 4/12 in BOTH sessions (different values),
    # and a non-wear day (0 steps, 1440 sedentary minutes) on 4/14
    def day(pid, date, steps, cal, sed, very):
        return {"Id": pid, "ActivityDate": date, "TotalSteps": steps, "Calories": cal,
                "SedentaryMinutes": sed, "VeryActiveMinutes": very}
    write_csv(data, "s1_dailyActivity_merged.csv", [
        day(1, "4/11/2016", 5000, 1800, 900, 10),
        day(1, "4/12/2016", 1000, 1500, 1300, 0),     # partial day in the old export
        day(2, "4/11/2016", 12000, 2600, 700, 60),
    ])
    write_csv(data, "s2_dailyActivity_merged.csv", [
        day(1, "4/12/2016", 9000, 2200, 800, 30),     # full day in the newer export
        day(1, "4/13/2016", 7000, 2000, 850, 20),
        day(1, "4/14/2016", 0, 1400, 1440, 0),        # non-wear day
        day(2, "4/12/2016", 15000, 2900, 600, 80),
        day(2, "4/13/2016", 3000, 1700, 1100, 5),
    ])

    write_csv(data, "s2_sleepDay_merged.csv", [
        {"Id": 1, "SleepDay": "4/12/2016 12:00:00 AM", "TotalMinutesAsleep": 420},
        {"Id": 1, "SleepDay": "4/13/2016 12:00:00 AM", "TotalMinutesAsleep": 60},   # under 2 hours
        {"Id": 2, "SleepDay": "4/12/2016 12:00:00 AM", "TotalMinutesAsleep": 800},  # over 12 hours
        {"Id": 2, "SleepDay": "4/13/2016 12:00:00 AM", "TotalMinutesAsleep": 390},
    ])

    # heart rate: includes one reading above 200 and one below 40
    write_csv(data, "s1_heartrate_seconds_merged.csv", [
        {"Id": 1, "Time": "4/11/2016 7:00:00 AM", "Value": 70},
        {"Id": 1, "Time": "4/11/2016 7:00:05 AM", "Value": 250},   # too high
    ])
    write_csv(data, "s2_heartrate_seconds_merged.csv", [
        {"Id": 1, "Time": "4/12/2016 7:00:00 AM", "Value": 60},
        {"Id": 1, "Time": "4/12/2016 7:00:05 AM", "Value": 80},
        {"Id": 1, "Time": "4/13/2016 7:00:00 AM", "Value": 65},
        {"Id": 2, "Time": "4/12/2016 7:00:00 AM", "Value": 30},    # too low
        {"Id": 2, "Time": "4/12/2016 7:00:05 AM", "Value": 75},
        {"Id": 2, "Time": "4/13/2016 7:00:00 AM", "Value": 90},
    ])
    return tmp_path


# ---------- loading ----------

def test_load_table_combines_both_sessions(workspace):
    df = EDA.load_table("heartrate_seconds", "Time")
    assert len(df) == 8                                   # 2 rows from s1 + 6 from s2
    assert set(df["session_id"]) == {1, 2}


def test_load_table_keeps_newer_session_on_overlap(workspace):
    df = EDA.load_table("dailyActivity", "ActivityDate")
    overlap = df[(df["Id"] == 1) & (df["ActivityDate"] == "2016-04-12")]
    assert len(overlap) == 1                              # the duplicate day is stored once
    assert overlap["TotalSteps"].iloc[0] == 9000          # ...and it's session 2's version
    assert overlap["session_id"].iloc[0] == 2


def test_load_table_parses_dates(workspace):
    df = EDA.load_table("dailyActivity", "ActivityDate")
    assert pd.api.types.is_datetime64_any_dtype(df["ActivityDate"])


# ---------- daily dataset ----------

def test_daily_dataset_flags_non_wear_day(workspace):
    daily, _ = EDA.daily_dataset()
    flagged = daily[daily["non_wear_day"]]
    assert len(flagged) == 1
    assert flagged["ActivityDate"].iloc[0] == pd.Timestamp("2016-04-14")


def test_daily_dataset_adds_sleep_and_resting_hr(workspace):
    daily, _ = EDA.daily_dataset()
    row = daily[(daily["Id"] == 1) & (daily["ActivityDate"] == "2016-04-12")].iloc[0]
    assert row["TotalMinutesAsleep"] == 420
    assert 60 <= row["RestingHR"] <= 80                   # 10th percentile of that day's readings


# ---------- EDA outputs ----------

def test_key_distributions_excludes_non_wear_days(workspace):
    EDA.OUTPUT_DIR.mkdir()
    daily, hr = EDA.daily_dataset()
    EDA.key_distributions(daily, hr)
    summary = pd.read_csv(EDA.OUTPUT_DIR / "distributions_summary.csv", index_col=0)
    assert summary.loc["TotalSteps", "count"] == 6        # 7 days minus 1 non-wear day
    assert (EDA.OUTPUT_DIR / "dist_daily_steps.png").exists()
    assert (EDA.OUTPUT_DIR / "dist_heart_rate.png").exists()


def test_anomalies_flag_out_of_range_heart_rate_and_sleep(workspace):
    EDA.OUTPUT_DIR.mkdir()
    daily, hr = EDA.daily_dataset()
    EDA.statistical_anomalies(daily, hr)
    result = pd.read_csv(EDA.OUTPUT_DIR / "anomalies_summary.csv").set_index("check")
    assert result.loc["Heart rate outside 40-200 bpm", "flagged"] == 2     # 250 and 30
    assert result.loc["Non-wear days (0 steps, 1,440 sedentary min)", "flagged"] == 1
    assert result.loc["Sleep under 2 hours", "flagged"] == 1
    assert result.loc["Sleep over 12 hours", "flagged"] == 1


def test_correlations_are_valid_and_saved(workspace):
    EDA.OUTPUT_DIR.mkdir()
    daily, _ = EDA.daily_dataset()
    EDA.correlations(daily)
    corr = pd.read_csv(EDA.OUTPUT_DIR / "correlations_spearman.csv", index_col=0)
    values = corr.stack()
    assert values.between(-1, 1).all()                   # correlations must be in [-1, 1]
    assert corr.loc["TotalSteps", "TotalSteps"] == 1
    assert (EDA.OUTPUT_DIR / "correlation_heatmap.png").exists()


def test_run_eda_end_to_end(workspace):
    EDA.run_eda()
    for name in ["distributions_summary.csv", "anomalies_summary.csv",
                 "correlations_spearman.csv", "correlation_heatmap.png"]:
        assert (EDA.OUTPUT_DIR / name).exists()


# ---------- profiling + cleaning ----------

def test_record_counts_lists_every_file(workspace, capsys):
    EDA.record_counts()
    out = capsys.readouterr().out
    assert "s1_dailyActivity_merged.csv" in out
    assert "s2_heartrate_seconds_merged.csv" in out


def test_deduplication_removes_duplicates_in_each_session(workspace):
    data = workspace / DATA
    s1 = [{"Id": 1, "date": "4/11/2016 1:00:00 AM", "value": 1, "logId": 10}] * 3   # 3 identical rows
    s2 = [{"Id": 2, "date": "4/20/2016 1:00:00 AM", "value": 2, "logId": 20}] * 2   # 2 identical rows
    write_csv(data, "s1_minuteSleep_merged.csv", s1)
    write_csv(data, "s2_minuteSleep_merged.csv", s2)

    EDA.deduplication()

    out1 = pd.read_csv(data / "s1_minuteSleep_merged.csv")
    out2 = pd.read_csv(data / "s2_minuteSleep_merged.csv")
    assert len(out1) == 1
    assert len(out2) == 1
    assert out2["Id"].iloc[0] == 2          # session 2 must keep its OWN data
