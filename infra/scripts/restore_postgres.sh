#!/usr/bin/env bash
# PostgreSQL Restoration Script (Staging / Recovery Verification)
set -euo pipefail

if [ $# -lt 1 ]; then
  echo "Usage: $0 <backup_file.sql.gz>"
  exit 1
fi

BACKUP_FILE="$1"
gunzip -c "${BACKUP_FILE}" | psql "${DATABASE_SYNC_URL}"
echo "Restored database from ${BACKUP_FILE}"

