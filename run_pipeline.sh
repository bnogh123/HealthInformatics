#!/usr/bin/env bash

set -euo pipefail
cd "$(dirname "$0")/.."

run() { local script="$1"; shift; echo "==> python Scripts/${script} $*"; python "Scripts/${script}" "$@"; }

case "${1:-all}" in
  ingest)   run Automated_Ingestion.py ;;
  profile)  run EDA.py eda ;; # profile the raw data BEFORE cleaning
  clean)    run EDA.py clean ;;
  load)     run load_to_mysql.py ;;
  validate) run validate_mysql.py ;;
  export)   run export_to_lakehouse.py ;;
  all)      run Automated_Ingestion.py
            run EDA.py eda
            run EDA.py clean
            run load_to_mysql.py
            run validate_mysql.py 
            run export_to_lakehouse.py;;
  *)        echo "usage: $0 [all|ingest|profile|clean|load|validate|export]" >&2; exit 2 ;;
esac