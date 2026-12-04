#!/usr/bin/env bash
# Runs the Python pipeline steps inside the container.
#   all    (default)  ingest -> clean -> eda
#   ingest            Scripts/Automated_Ingestion.py  (downloads from Kaggle)
#   clean             Scripts/EDA.py clean
#   eda               Scripts/EDA.py eda
set -euo pipefail
cd /app

step() { echo; echo "==> $*"; }

case "${1:-all}" in
  ingest) step "Ingest";  python Scripts/Automated_Ingestion.py ;;
  clean)  step "Clean";   python Scripts/EDA.py clean ;;
  eda)    step "EDA";     python Scripts/EDA.py eda ;;
  all)
    step "Ingest"; python Scripts/Automated_Ingestion.py
    step "Clean";  python Scripts/EDA.py clean
    step "EDA";    python Scripts/EDA.py eda
    ;;
  *) echo "Unknown step '$1' (use: all | ingest | clean | eda)" >&2; exit 2 ;;
esac
echo; echo "Done."
