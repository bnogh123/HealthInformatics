#!/usr/bin/env bash
# Stops or deletes the paid GCP resources.
#
#   PROJECT_ID=my-project bash Scripts/gcp/teardown_gcp.sh stop      # pause Cloud SQL (data kept)
#   PROJECT_ID=my-project bash Scripts/gcp/teardown_gcp.sh start     # resume it
#   PROJECT_ID=my-project bash Scripts/gcp/teardown_gcp.sh delete    # DELETES instance and bucket (asks first)
set -euo pipefail

: "${PROJECT_ID:?Set PROJECT_ID}"
INSTANCE="${INSTANCE:-fitbit-mysql}"
BUCKET="${BUCKET:-${PROJECT_ID}-fitbit-raw}"
gcloud config set project "$PROJECT_ID" >/dev/null

case "${1:-}" in
  stop)  gcloud sql instances patch "$INSTANCE" --activation-policy=NEVER --quiet ;;
  start) gcloud sql instances patch "$INSTANCE" --activation-policy=ALWAYS --quiet ;;
  delete)
    read -r -p "Delete Cloud SQL instance '$INSTANCE' and bucket 'gs://$BUCKET' permanently? Type DELETE: " ANS
    [ "$ANS" = "DELETE" ] || { echo "aborted"; exit 1; }
    gcloud sql instances delete "$INSTANCE" --quiet
    gcloud storage rm -r "gs://$BUCKET" || true
    echo "Optionally delete the whole project:  gcloud projects delete $PROJECT_ID"
    ;;
  *) echo "usage: $0 stop|start|delete" >&2; exit 2 ;;
esac
