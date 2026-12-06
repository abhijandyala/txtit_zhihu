#!/usr/bin/env bash
# Runs the demo checks on the server, inside the backend container, against the PUBLIC address
# (so every request goes through DNS, HTTPS, Caddy and the WebSockets the way a visitor's does).
#   scripts/remote_checks.sh bridge@HOST
set -euo pipefail
HOST="${1:?usage: remote_checks.sh bridge@HOST}"
DOMAIN="$(ssh "$HOST" "grep '^DOMAIN=' /srv/bridge/deploy.env | cut -d= -f2")"
for check in check_demo check_safety "smoke_phase5 --demo-only"; do
  echo; echo "== $check (https://$DOMAIN)"
  ssh "$HOST" "cd /srv/bridge/app && docker compose -f docker-compose.prod.yml --env-file /srv/bridge/deploy.env exec -T -e BRIDGE_API=https://$DOMAIN/api backend python -m scripts.$check"
done
