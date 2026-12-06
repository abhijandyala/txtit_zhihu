#!/usr/bin/env bash
# Nightly database backup on the server (cron: 15 3 * * * /srv/bridge/app/scripts/backup.sh).
# Keeps the last 7 days in $BACKUP_DIR (default /srv/bridge/backups).
set -euo pipefail
cd "$(dirname "$0")/.."
BACKUP_DIR="${BACKUP_DIR:-/srv/bridge/backups}"
mkdir -p "$BACKUP_DIR"
STAMP="$(date -u +%Y%m%d-%H%M%S)"
OUT="$BACKUP_DIR/bridge-$STAMP.sql.gz"
docker compose -f docker-compose.prod.yml --env-file "${ENV_FILE:-deploy.env}" exec -T db \
  pg_dump -U bridge --no-owner bridge | gzip -9 > "$OUT"
[ -s "$OUT" ] || { echo "backup is empty: $OUT"; exit 1; }
find "$BACKUP_DIR" -name 'bridge-*.sql.gz' -mtime +7 -delete
echo "backup: $OUT ($(du -h "$OUT" | cut -f1))"
