
import os
import sys
from pathlib import Path

# draw charts 
os.environ.setdefault("MPLBACKEND", "Agg")

#tests import EDA.py and Localized_Ingestion.py from the Scripts folder
SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "Scripts"
sys.path.insert(0, str(SCRIPTS_DIR))
