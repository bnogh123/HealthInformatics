# unit tests for Scripts/Automated_Ingestion.py
# the Kaggle download is faked, so these run offline with tiny made-up files

import pandas as pd
import pytest
from kagglehub.exceptions import KaggleApiHTTPError

import Automated_Ingestion as ingestion

OUT = "ingested_data_1"
# same folder layout as the real Kaggle download
S1 = "mturkfitbit_export_3.12.16-4.11.16/Fitabase Data 3.12.16-4.11.16"
S2 = "mturkfitbit_export_4.12.16-5.12.16/Fitabase Data 4.12.16-5.12.16"
DAILY_ROWS = [{"Id": 1, "ActivityDate": "4/12/2016", "TotalSteps": 5000, "Calories": 1800},
              {"Id": 2, "ActivityDate": "4/12/2016", "TotalSteps": 9000, "Calories": 2400}]


# fake Kaggle download folder; kagglehub.dataset_download returns it instead of downloading
@pytest.fixture
def kaggle(tmp_path, monkeypatch):
    root = tmp_path / "kaggle_download"
    (root / S1).mkdir(parents=True)
    (root / S2).mkdir(parents=True)
    monkeypatch.setattr(ingestion.kagglehub, "dataset_download", lambda *args, **kwargs: str(root))
    monkeypatch.chdir(tmp_path)          # output folder is written to the working directory
    return root


def write_daily(folder):
    pd.DataFrame(DAILY_ROWS).to_csv(folder / "dailyActivity_merged.csv", index=False)


# ---------- helpers ----------

def test_to_iso_converts_folder_dates():
    assert ingestion.to_iso("3.12.16") == "2016-03-12"
    assert ingestion.to_iso("5.12.16") == "2016-05-12"


# ---------- happy path ----------

def test_files_are_ingested_with_session_prefix(kaggle, tmp_path):
    write_daily(kaggle / S1)
    write_daily(kaggle / S2)

    ingestion.main()

    s1 = pd.read_csv(tmp_path / OUT / "s1_dailyActivity_merged.csv")
    s2 = pd.read_csv(tmp_path / OUT / "s2_dailyActivity_merged.csv")
    assert (s1["session"] == 1).all()
    assert (s2["session"] == 2).all()
    assert len(s1) == len(DAILY_ROWS)            # no rows lost


def test_session_file_lists_both_collection_windows(kaggle, tmp_path):
    write_daily(kaggle / S1)
    write_daily(kaggle / S2)

    ingestion.main()

    sessions = pd.read_csv(tmp_path / OUT / "session").set_index("sessionID")
    assert sessions.loc[1, "start_date"] == "2016-03-12"
    assert sessions.loc[2, "start_date"] == "2016-04-12"


# ---------- download errors: clear message instead of a raw traceback ----------

def test_kaggle_http_error_gives_clear_message(kaggle, monkeypatch):
    def fail(*args, **kwargs):
        raise KaggleApiHTTPError("401 Unauthorized")
    monkeypatch.setattr(ingestion.kagglehub, "dataset_download", fail)

    with pytest.raises(KaggleApiHTTPError, match="token"):
        ingestion.main()


def test_any_other_download_failure_stops_the_run(kaggle, monkeypatch, tmp_path):
    def fail(*args, **kwargs):
        raise RuntimeError("network down")
    monkeypatch.setattr(ingestion.kagglehub, "dataset_download", fail)

    with pytest.raises(Exception):
        ingestion.main()
    assert not (tmp_path / OUT).exists()         # nothing half-written


# ---------- bad files: one bad file should not stop the others ----------

def test_bad_file_does_not_stop_the_other_files(kaggle, tmp_path):
    (kaggle / S1 / "aaa_empty_merged.csv").write_text("")   # sorts first, so it's read first
    write_daily(kaggle / S1)

    ingestion.main()

    assert (tmp_path / OUT / "s1_dailyActivity_merged.csv").exists()


def test_folder_without_dates_does_not_stop_the_other_files(kaggle, tmp_path):
    misc = kaggle / "aaa_misc"                               # sorts before the real folders
    misc.mkdir()
    write_daily(misc)
    write_daily(kaggle / S1)

    ingestion.main()

    assert (tmp_path / OUT / "s1_dailyActivity_merged.csv").exists()