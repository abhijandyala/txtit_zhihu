#!/usr/bin/env bash
# Copies the secrets to the server over SSH (never through git or chat), and makes deploy.env there if missing.
#   scripts/push_env.sh bridge@HOST DOMAIN
# - backend/.env from this Mac -> /srv/bridge/app/backend/.env (mode 600), with the production switches applied:
#   OUTREACH_DRY_RUN=false, test mode on, EMAIL_FROM on the domain (docker-compose.prod.yml sets the URLs and cookies)
# - /srv/bridge/deploy.env with DOMAIN and a new random POSTGRES_PASSWORD (kept if it already exists)
set -euo pipefail
HOST="${1:?usage: push_env.sh bridge@HOST DOMAIN}"
DOMAIN="${2:?usage: push_env.sh bridge@HOST DOMAIN}"
cd "$(dirname "$0")/.."
[ -f backend/.env ] || { echo "No backend/.env on this Mac"; exit 1; }
TMP="$(mktemp)"; trap 'rm -f "$TMP"' EXIT
# keep the keys, drop local-only lines, then set the production values
grep -vE '^(DATABASE_URL|CORS_ORIGINS|COOKIE_SECURE|PUBLIC_BASE_URL|OUTREACH_DRY_RUN|OUTREACH_TEST_MODE|EMAIL_FROM|ALLOW_SHARED_DEMO)=' backend/.env > "$TMP"
cat >> "$TMP" <<CONF

# --- production (scripts/push_env.sh) ---
OUTREACH_TEST_MODE=true
OUTREACH_DRY_RUN=false
EMAIL_FROM=bridge@$DOMAIN
CONF
ssh "$HOST" 'mkdir -p /srv/bridge/app/backend && umask 077 && cat > /srv/bridge/app/backend/.env && chmod 600 /srv/bridge/app/backend/.env' < "$TMP"
ssh "$HOST" "test -f /srv/bridge/deploy.env || { umask 077; printf 'DOMAIN=%s\nPOSTGRES_PASSWORD=%s\n' '$DOMAIN' \"\$(openssl rand -hex 24)\" > /srv/bridge/deploy.env; }; sed -i 's/^DOMAIN=.*/DOMAIN=$DOMAIN/' /srv/bridge/deploy.env; chmod 600 /srv/bridge/deploy.env; ls -l /srv/bridge/deploy.env /srv/bridge/app/backend/.env"
echo "secrets are on $HOST (keys: $(grep -cE '^[A-Z_]+=' "$TMP") settings; values not shown)"
