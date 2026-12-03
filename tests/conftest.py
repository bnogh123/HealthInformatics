# shared pytest setup -- runs before every test file

import os
import sys
from pathlib import Path

# draw charts without opening a window (needed on GitHub Actions, which has no screen)
os.environ.setdefault("MPLBACKEND", "Agg")

# let the tests import EDA.py and Localized_Ingestion.py from the Scripts folder
SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "Scripts"
sys.path.insert(0, str(SCRIPTS_DIR))
