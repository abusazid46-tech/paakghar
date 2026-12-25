#!/usr/bin/env bash
# Automated PostgreSQL Backup Script with 30-day retention
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-/var/backups/paakghar}"
RETENTION_DAYS="${RETENTION_DAYS:-30}"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
FILENAME="paakghar_${TIMESTAMP}.sql.gz"

mkdir -p "${BACKUP_DIR}"
pg_dump "${DATABASE_SYNC_URL}" | gzip > "${BACKUP_DIR}/${FILENAME}"
find "${BACKUP_DIR}" -name "paakghar_*.sql.gz" -type f -mtime +"${RETENTION_DAYS}" -delete
echo "Backup created: ${BACKUP_DIR}/${FILENAME}"

