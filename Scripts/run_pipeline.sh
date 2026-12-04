set -euo pipefail
case "${1:-all}" in
  all)    python Automated_Ingestion.py
          python EDA.py eda        # profile the raw data first
          python EDA.py clean
          python load_to_mysql.py;;
          #python Scripts/validate_mysql.py ;;
  export) export_to_lakehouse.py ;;
esac