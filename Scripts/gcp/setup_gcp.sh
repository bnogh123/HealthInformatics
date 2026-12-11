#!/usr/bin/env bash
# Creates the GCP resources for the project: Cloud SQL (MySQL 8.0) + a Cloud Storage bucket.
#
#   PROJECT_ID=my-project MYSQL_ROOT_PASSWORD='...' bash Scripts/gcp/setup_gcp.sh
#
# Prerequisites: gcloud installed and `gcloud auth login` done; the project exists and has billing.
# Cloud SQL bills while the instance runs: see teardown_gcp.sh and the README "Cost Control" section.
set -euo pipefail

: "${PROJECT_ID:?Set PROJECT_ID}"
: "${MYSQL_ROOT_PASSWORD:?Set MYSQL_ROOT_PASSWORD}"
REGION="${REGION:-us-central1}"
INSTANCE="${INSTANCE:-fitbit-mysql}"
DATABASE="${DATABASE:-fitbit}"
BUCKET="${BUCKET:-${PROJECT_ID}-fitbit-raw}"

gcloud config set project "$PROJECT_ID"

echo "==> Enabling APIs"
gcloud services enable sqladmin.googleapis.com storage.googleapis.com \
    secretmanager.googleapis.com iam.googleapis.com

if gcloud sql instances describe "$INSTANCE" >/dev/null 2>&1; then
  echo "==> Cloud SQL instance $INSTANCE already exists, skipping"
else
  echo "==> Creating Cloud SQL instance $INSTANCE (5-10 minutes)"
  # local_infile=on is required: Scripts/DML.sql uses LOAD DATA LOCAL INFILE.
  gcloud sql instances create "$INSTANCE" \
      --database-version=MYSQL_8_0 --edition=ENTERPRISE --tier=db-f1-micro \
      --region="$REGION" --storage-size=10GB \
      --root-password="$MYSQL_ROOT_PASSWORD" --database-flags=local_infile=on
fi

gcloud sql databases describe "$DATABASE" --instance="$INSTANCE" >/dev/null 2>&1 \
  || gcloud sql databases create "$DATABASE" --instance="$INSTANCE"

if gcloud storage buckets describe "gs://$BUCKET" >/dev/null 2>&1; then
  echo "==> Bucket gs://$BUCKET already exists, skipping"
else
  gcloud storage buckets create "gs://$BUCKET" --location="$REGION" --uniform-bucket-level-access
fi

cat <<MSG

Done. Next:
  1. In a second terminal:  cloud-sql-proxy $PROJECT_ID:$REGION:$INSTANCE --port 3308
  2. In .env set:           MYSQL_HOST=127.0.0.1  MYSQL_PORT=3308  MYSQL_USER=root  MYSQL_PASSWORD=<password>
  3. Run:                   python Scripts/check_connections.py
MSG
