import re
import traceback
from datetime import datetime
from pathlib import Path
import kagglehub
import pandas as pd
import config
from kagglehub.exceptions import KaggleApiHTTPError

KAGGLE_DATASET = "arashnic/fitbit"
OUTPUT_DIR = config.DATA_DIR
DATE_RE = re.compile(r"\d{1,2}\.\d{1,2}\.\d{2}")

def find_dates(path):
    for parent in path.parents:
        dates = DATE_RE.findall(parent.name)
        if len(dates) >= 2:
            return dates[0], dates[1]
    return None

def to_iso(d):
    return datetime.strptime(d, "%m.%d.%y").strftime("%Y-%m-%d")

def main():
    try:
        folder = Path(kagglehub.dataset_download(KAGGLE_DATASET))
    except KaggleApiHTTPError:
        raise KaggleApiHTTPError("Writer error: Please contact students for further instructions. Possible token error or other authentication error")
    except TypeError:
        raise TypeError("Attempting to access internal folder")
    except ModuleNotFoundError:
        raise ModuleNotFoundError("Kaggle module not found: Please run 'pip install kagglehub' on your laptop")
    except NameError:
        raise NameError("Kaggle Download failed!")
    except Exception as e:
        #print(e)
        #traceback.print_exc()
        raise Exception

    print("Kaggle Ingestion Complete!")

    try:
        session_df = pd.DataFrame(columns=['sessionID', 'start_date', 'end_date'])
        participant_df = pd.DataFrame(columns=['Id'])

        for f in sorted(folder.rglob("*.csv")):
            file_name = f.name 
            dates_folder = f.parent.name

            dates = re.findall(r"\d+\.\d+\.\d+", dates_folder)
            if len(dates) < 2:
                print(f"Skipping {file_name}: dates are not valid in folder '{dates_folder}'")
                continue

            try:
                df = pd.read_csv(f, encoding="cp1252")
            except pd.errors.EmptyDataError:
                print(f"Skipping {file_name}: file is empty")
                continue
            date_collected_start = to_iso(dates[0])
            date_collected_end = to_iso(dates[1])
            session_num = 1 if dates[0] == "3.12.16" else 2
            df['session'] = session_num
            if session_num not in session_df['sessionID'].values:
                new_row = {'sessionID': session_num, 'start_date': date_collected_start, 'end_date': date_collected_end}
                session_df.loc[len(session_df)] = new_row
            new_participant_ids = df[~df['Id'].isin(participant_df['Id'])][['Id']].drop_duplicates()
            participant_df = pd.concat([participant_df, new_participant_ids], ignore_index=True)
            output_path = config.DATA_DIR / f"s{session_num}_{file_name}"
            output_path.parent.mkdir(parents=True, exist_ok=True)
            df.to_csv(output_path, index=False)
        output_path = config.DATA_DIR / "session"
        session_df.to_csv(output_path, index=False) # ig write to the cloud mysql directly?
    except KeyError:
        traceback.print_exc()
        raise KeyError("Dictionary assignment incorrect")
    except Exception as e:
        print(e)
        traceback.print_exc()

    print("DataFrame Ingestion Complete!")

if __name__ == "__main__":
    main()
