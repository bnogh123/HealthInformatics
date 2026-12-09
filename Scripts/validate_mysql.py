"""
Post-load validation gate. Exit code 1 if any FAIL check trips (so run_pipeline.sh stops).

DML.sql loads with IGNORE, so rows that fail a conversion or FK are dropped with only a
warning. To catch that, each table's row count is compared with the number of distinct
primary keys found in the source CSVs (session 1 wins on overlap, exactly like the load).

  FAIL  empty table, row count != expected distinct keys, participant count mismatch
  WARN  DailySteps vs DailyActivity step totals differ, data outside its session window
"""
import sys

import pandas as pd
from sqlalchemy import text

import config
from load_to_mysql import make_engine

from databricks.sdk import WorkspaceClient
import config

# Timestamp formats of the source CSVs, and a parser that also accepts the ISO text that
# EDA.py clean writes for the merged session-2 minute files (US text is tried first).
US_DAY = "%m/%d/%Y"
US_TS = "%m/%d/%Y %I:%M:%S %p"


def parse_ts(s, fmt):
    return pd.to_datetime(s, format=fmt, errors="coerce").fillna(
        pd.to_datetime(s, format="ISO8601", errors="coerce"))

# table: (csv stem, key time column, "day" | "ts", sessions that ship the file)  -- mirrors DML.sql
SPECS = {
    "DailyActivity":           ("dailyActivity",           "ActivityDate",   "day", (1, 2)),
    "DailyCalories":           ("dailyCalories",           "ActivityDay",    "day", (2,)),
    "DailyIntensities":        ("dailyIntensities",        "ActivityDay",    "day", (2,)),
    "DailySteps":              ("dailySteps",              "ActivityDay",    "day", (2,)),
    "SleepDay":                ("sleepDay",                "SleepDay",       "day", (2,)),
    "HeartrateSeconds":        ("heartrate_seconds",       "Time",           "ts",  (1, 2)),
    "HourlyCalories":          ("hourlyCalories",          "ActivityHour",   "ts",  (1, 2)),
    "HourlyIntensities":       ("hourlyIntensities",       "ActivityHour",   "ts",  (1, 2)),
    "HourlySteps":             ("hourlySteps",             "ActivityHour",   "ts",  (1, 2)),
    "MinuteCaloriesNarrow":    ("minuteCaloriesNarrow",    "ActivityMinute", "ts",  (1, 2)),
    "MinuteIntensitiesNarrow": ("minuteIntensitiesNarrow", "ActivityMinute", "ts",  (1, 2)),
    "MinuteMETsNarrow":        ("minuteMETsNarrow",        "ActivityMinute", "ts",  (1, 2)),
    "MinuteStepsNarrow":       ("minuteStepsNarrow",       "ActivityMinute", "ts",  (1, 2)),
    "MinuteSleep":             ("minuteSleep",             "date",           "ts",  (1, 2)),
}
PARTICIPANT_SOURCES = [("dailyActivity", 1), ("dailyActivity", 2), ("sleepDay", 2),
                       ("weightLogInfo", 1), ("weightLogInfo", 2)]   # files DML.sql loads Participant from

results = []   # (severity, ok, name, detail)


def record(name, ok, detail, severity="FAIL"):
    results.append((severity, ok, name, detail))


def src(session, stem):
    path = config.DATA_DIR / f"s{session}_{stem}_merged.csv"
    if not path.exists():
        raise FileNotFoundError(path)
    return path


def read_keys(session, stem, col, kind):
    """Parse each file on its own: session 1 is raw US text, session 2 minute files are ISO text."""
    df = pd.read_csv(src(session, stem), usecols=["Id", col], dtype={col: "string"})
    if kind == "day":
        df[col] = parse_ts(df[col].str.split(" ").str[0], US_DAY)
    else:
        df[col] = parse_ts(df[col], US_TS)
    return df


def expected_distinct_keys(stem, col, kind, sessions):
    df = pd.concat([read_keys(s, stem, col, kind) for s in sessions], ignore_index=True)
    return len(df.drop_duplicates(["Id", col]))


def expected_weight_rows():
    """WeightLogInfo has two unique keys: (Id, LogId) and (Id, Date). Simulate row-by-row IGNORE."""
    seen_log, seen_date = set(), set()
    for s in (1, 2):
        df = pd.read_csv(src(s, "weightLogInfo"), usecols=["Id", "Date", "LogId"], dtype={"Date": "string"})
        df["Date"] = parse_ts(df["Date"], US_TS)
        for pid, d, log in zip(df["Id"], df["Date"], df["LogId"]):
            if (pid, log) in seen_log or (pid, d) in seen_date:
                continue
            seen_log.add((pid, log))
            seen_date.add((pid, d))
    return len(seen_log)


def expected_participants():
    ids = set()
    for stem, s in PARTICIPANT_SOURCES:
        ids |= set(pd.read_csv(src(s, stem), usecols=["Id"])["Id"].unique())
    return len(ids)


def main():
    engine = make_engine()
    db = config.DB_NAME

    with engine.connect() as conn:
        count = lambda t: conn.execute(text(f"SELECT COUNT(*) FROM `{db}`.`{t}`")).scalar()

        for table, (stem, col, kind, sessions) in SPECS.items():
            actual, expected = count(table), expected_distinct_keys(stem, col, kind, sessions)
            record(f"{table} row count", actual == expected and actual > 0, f"mysql={actual:,} expected={expected:,}")

        actual, expected = count("WeightLogInfo"), expected_weight_rows()
        record("WeightLogInfo row count", actual == expected and actual > 0, f"mysql={actual:,} expected={expected:,}")

        actual, expected = count("Participant"), expected_participants()
        record("Participant count", actual == expected and actual > 0, f"mysql={actual:,} expected={expected:,}")

        record("CollectionSession seeded", count("CollectionSession") == 2, f"rows={count('CollectionSession')}")

        mismatches = conn.execute(text(f"""
            SELECT COUNT(*) FROM `{db}`.DailySteps ds
            JOIN `{db}`.DailyActivity da
              ON da.participantID = ds.participantID AND da.ActivityDate = ds.ActivityDay
            WHERE da.TotalSteps <> ds.StepTotal""")).scalar()
        record("DailySteps = DailyActivity.TotalSteps", mismatches == 0, f"mismatches={mismatches}", "WARN")

        windows = conn.execute(text(f"""
            SELECT da.sessionID, MIN(da.ActivityDate), MAX(da.ActivityDate),
                   cs.date_collected_start, cs.date_collected_end
            FROM `{db}`.DailyActivity da JOIN `{db}`.CollectionSession cs USING (sessionID)
            GROUP BY da.sessionID, cs.date_collected_start, cs.date_collected_end""")).fetchall()
        for sid, lo, hi, start, end in windows:
            ok = pd.Timestamp(lo) >= pd.Timestamp(start).normalize() and pd.Timestamp(hi) <= pd.Timestamp(end)
            record(f"Session {sid} dates inside window", ok, f"data {lo}..{hi}, window {start}..{end}", "WARN")

    failed = 0
    for severity, ok, name, detail in results:
        status = "PASS" if ok else severity
        failed += (not ok) and severity == "FAIL"
        print(f"[{status:<4}] {name:<42} {detail}")
    print(f"\n{sum(1 for r in results if r[1])}/{len(results)} checks passed, {failed} failure(s).")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
    try:
        print(WorkspaceClient().current_user.me().user_name)
        print("Since your user name printed, proceed to the OLAP stage!")
    except ValueError:
        assert ValueError("Make sure you insert your credentials in the .env file!")