"""EDA.py cleaning rules on tiny synthetic files."""
import pandas as pd

import EDA


def test_remove_duplicates_drops_only_exact_duplicates(tmp_path):
    path = tmp_path / "minuteSleep.csv"
    pd.DataFrame({"Id": [1, 1, 1, 2], "date": ["a", "a", "b", "a"], "value": [1, 1, 1, 2]}).to_csv(path, index=False)
    EDA.remove_duplicates(path)
    assert len(pd.read_csv(path)) == 3


def test_remove_duplicates_ignores_missing_file(tmp_path):
    EDA.remove_duplicates(tmp_path / "does_not_exist.csv")   # must not raise


def test_merge_wide_narrow_unions_minutes_and_dedupes(tmp_path):
    narrow = tmp_path / "narrow.csv"
    wide = tmp_path / "wide.csv"
    pd.DataFrame({"Id": [1], "ActivityMinute": ["03/12/2016 12:00:00 AM"], "Steps": [5]}).to_csv(narrow, index=False)
    wide_cols = {f"Steps{m:02d}": [0] * 1 for m in range(60)}
    wide_cols["Steps00"] = [5]       # same minute as the narrow row -> must not be double counted
    wide_cols["Steps01"] = [7]
    pd.DataFrame({"Id": [1], "ActivityHour": ["03/12/2016 12:00:00 AM"], **wide_cols}).to_csv(wide, index=False)
    out = EDA.merge_wide_narrow(narrow, wide, "Steps")
    assert len(out) == 60
    assert out.loc[out["ActivityMinute"] == pd.Timestamp("2016-03-12 00:00"), "Steps"].item() == 5
    assert out.loc[out["ActivityMinute"] == pd.Timestamp("2016-03-12 00:01"), "Steps"].item() == 7
