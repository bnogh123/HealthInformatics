import re
import traceback
from pathlib import Path
import kagglehub
import pandas as pd
import config
from kagglehub.exceptions import KaggleApiHTTPError

KAGGLE_DATASET = "arashnic/fitbit"
OUTPUT_DIR = config.DATA_DIR

def main():
    try:
        folder = Path(kagglehub.dataset_download(KAGGLE_DATASET))
    except Exception as e:
        raise RuntimeError(
                "Kaggle download failed. Check KAGGLE_USERNAME / KAGGLE_KEY, network access "
                "and that kagglehub is installed.") from e

    print("Kaggle Ingestion Complete!")

    try:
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
            session_num = 1 if dates[0] == "3.12.16" else 2
            df['session'] = session_num
            output_path = config.DATA_DIR / f"s{session_num}_{file_name}"
            output_path.parent.mkdir(parents=True, exist_ok=True)
            df.to_csv(output_path, index=False)
    except KeyError:
        traceback.print_exc()
        raise KeyError("Dictionary assignment incorrect")
    except Exception as e:
        print(e)
        traceback.print_exc()
        raise

    print("DataFrame Ingestion Complete!")

if __name__ == "__main__":
    main()