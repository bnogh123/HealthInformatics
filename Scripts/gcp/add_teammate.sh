#!/usr/bin/env bash
# Gives one teammate access to the project (their own Google account) and creates their MySQL login.
#
#   PROJECT_ID=my-project bash Scripts/gcp/add_teammate.sh teammate@example.com teammate_mysql_user
#
# GCP roles granted (none can delete the instance or change billing):
#   Cloud SQL Client, Storage Object Admin, Secret Manager Secret Accessor, Viewer.
# The MySQL password is prompted for, so it never lands in shell history or the repo.
set -euo pipefail

: "${PROJECT_ID:?Set PROJECT_ID}"
EMAIL="${1:?usage: add_teammate.sh <google-email> <mysql-username>}"
DB_USER="${2:?usage: add_teammate.sh <google-email> <mysql-username>}"
INSTANCE="${INSTANCE:-fitbit-mysql}"
DATABASE="${DATABASE:-fitbit}"

for ROLE in cloudsql.client storage.objectAdmin secretmanager.secretAccessor viewer; do
  gcloud projects add-iam-policy-binding "$PROJECT_ID" \
      --member="user:$EMAIL" --role="roles/$ROLE" --condition=None --quiet >/dev/null
  echo "granted roles/$ROLE to $EMAIL"
done

read -r -s -p "MySQL password for $DB_USER: " DB_PASS; echo
gcloud sql users create "$DB_USER" --instance="$INSTANCE" --host=% --password="$DB_PASS"

cat <<MSG

The MySQL user exists but has no privileges yet. Connect once as root through the Auth Proxy and run:
  GRANT ALL PRIVILEGES ON $DATABASE.* TO '$DB_USER'@'%'; FLUSH PRIVILEGES;
Then give $EMAIL the password privately (not in the repo, not by email).
MSG
