#!/usr/bin/env bash
# Sets (or replaces) settings in the server's backend/.env only, then restarts the backend.
#   scripts/set_server_env.sh bridge@HOST NAME=value [NAME=value ...]
# e.g. scripts/set_server_env.sh bridge@1.2.3.4 OUTREACH_TEST_TO=me@example.com CALL_TEST_TO=+14155550123
set -euo pipefail
HOST="${1:?usage: set_server_env.sh bridge@HOST NAME=value ...}"; shift
[ $# -ge 1 ] || { echo "nothing to set"; exit 1; }
for kv in "$@"; do
  name="${kv%%=*}"
  [[ "$name" =~ ^[A-Z_][A-Z0-9_]*$ ]] || { echo "bad setting name: $name"; exit 1; }
  printf '%s\n' "$kv" | ssh "$HOST" "f=/srv/bridge/app/backend/.env; read -r line; grep -v '^$name=' \"\$f\" > \"\$f.tmp\" || true; printf '%s\n' \"\$line\" >> \"\$f.tmp\"; chmod 600 \"\$f.tmp\"; mv \"\$f.tmp\" \"\$f\""
  echo "set $name on $HOST"
done
ssh "$HOST" 'cd /srv/bridge/app && docker compose -f docker-compose.prod.yml --env-file /srv/bridge/deploy.env up -d backend >/dev/null && echo "backend restarted"'
