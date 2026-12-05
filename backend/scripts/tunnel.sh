#!/usr/bin/env bash
# A public https address for the local backend, so Twilio can reach it during development.
# Starts a Cloudflare quick tunnel (no account needed) to the backend, writes the address into
# backend/.env as PUBLIC_BASE_URL (the backend reads it without a restart), and keeps running.
# Ctrl+C stops the tunnel and clears PUBLIC_BASE_URL again.
#
#   backend/scripts/tunnel.sh            # tunnel to http://localhost:8010
#   backend/scripts/tunnel.sh 8011       # another port
set -euo pipefail

PORT="${1:-8010}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
ENV_FILE="$HERE/.env"
LOG="$(mktemp -t bridge-tunnel.XXXXXX)"

command -v cloudflared >/dev/null || { echo "cloudflared is not installed: brew install cloudflared"; exit 1; }
[ -f "$ENV_FILE" ] || { echo "No $ENV_FILE"; exit 1; }

set_url() {  # replace or add the PUBLIC_BASE_URL line, leaving every other line alone
  python3 - "$ENV_FILE" "$1" <<'EOF'
import re, sys
path, url = sys.argv[1], sys.argv[2]
text = open(path).read()
line = f"PUBLIC_BASE_URL={url}"
text = re.sub(r"(?m)^PUBLIC_BASE_URL=.*$", line, text) if re.search(r"(?m)^PUBLIC_BASE_URL=", text) else text.rstrip("\n") + "\n" + line + "\n"
open(path, "w").write(text)
EOF
}

cleanup() {
  set_url ""
  [ -n "${PID:-}" ] && kill "$PID" 2>/dev/null || true
  rm -f "$LOG"
  echo "Tunnel closed; PUBLIC_BASE_URL cleared."
}
trap cleanup EXIT INT TERM

cloudflared tunnel --no-autoupdate --url "http://localhost:$PORT" >"$LOG" 2>&1 &
PID=$!

URL=""
for _ in $(seq 1 60); do
  URL="$(grep -Eo 'https://[a-z0-9-]+\.trycloudflare\.com' "$LOG" | head -1 || true)"
  [ -n "$URL" ] && break
  kill -0 "$PID" 2>/dev/null || { cat "$LOG"; echo "cloudflared stopped"; exit 1; }
  sleep 0.5
done
[ -n "$URL" ] || { cat "$LOG"; echo "No tunnel address after 30 s"; exit 1; }

set_url "$URL"
echo "Tunnel ready: $URL -> http://localhost:$PORT"
echo "PUBLIC_BASE_URL is set in backend/.env. Twilio streams to ${URL/https:/wss:}/api/calls/twilio/stream"
echo "Leave this running during phone calls; Ctrl+C to stop."
wait "$PID"
