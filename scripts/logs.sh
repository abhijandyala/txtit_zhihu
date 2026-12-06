#!/usr/bin/env bash
# The last lines of the server's logs.  scripts/logs.sh bridge@HOST [backend|web|db] [lines]
set -euo pipefail
HOST="${1:?usage: logs.sh bridge@HOST [service] [lines]}"
ssh "$HOST" "cd /srv/bridge/app && docker compose -f docker-compose.prod.yml --env-file /srv/bridge/deploy.env logs --no-color --tail ${3:-200} ${2:-}"
