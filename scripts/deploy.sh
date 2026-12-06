#!/usr/bin/env bash
# Deploys this checkout to the server and restarts Bridge. No manual steps.
#   scripts/deploy.sh bridge@HOST
# 1. copies every file tracked by git (works whether the GitHub repo is public or private; secrets are not tracked)
# 2. builds the images on the server and restarts with docker compose (db data and certificates are kept)
# 3. waits for https://DOMAIN/api/health
set -euo pipefail
HOST="${1:?usage: deploy.sh bridge@HOST}"
cd "$(dirname "$0")/.."
echo "== code ($(git rev-parse --short HEAD)$(git diff --quiet || echo ', with uncommitted changes')) -> $HOST:/srv/bridge/app"
git ls-files -z | rsync -az --from0 --files-from=- --delete-missing-args . "$HOST:/srv/bridge/app/"
ssh "$HOST" "echo $(git rev-parse HEAD) > /srv/bridge/app/REVISION"
echo "== build + restart"
ssh "$HOST" 'cd /srv/bridge/app && docker compose -f docker-compose.prod.yml --env-file /srv/bridge/deploy.env up -d --build --remove-orphans && docker image prune -f >/dev/null'
DOMAIN="$(ssh "$HOST" "grep '^DOMAIN=' /srv/bridge/deploy.env | cut -d= -f2")"
echo "== waiting for https://$DOMAIN/api/health"
for i in $(seq 1 60); do
  if curl -fsS --max-time 5 "https://$DOMAIN/api/health" >/dev/null 2>&1; then
    echo "live: https://$DOMAIN ($(git rev-parse --short HEAD))"; exit 0
  fi
  sleep 3
done
echo "not answering yet; see: scripts/logs.sh $HOST"; exit 1
