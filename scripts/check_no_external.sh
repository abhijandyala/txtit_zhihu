#!/usr/bin/env bash
# Fails if the built app (or a live page) would load anything from another site.
# Judges are in mainland China: Google Fonts, CDNs and the like can be blocked there, so the page must be self-contained.
#
#   scripts/check_no_external.sh                    # checks frontend/build
#   scripts/check_no_external.sh https://DOMAIN     # checks the live site's index.html, JS and CSS too
set -euo pipefail
cd "$(dirname "$0")/.."
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

if [ $# -ge 1 ]; then
  BASE="${1%/}"
  curl -fsSL -k "$BASE/" -o "$TMP/index.html"
  for asset in $(grep -oE '/static/[^"]+\.(js|css)' "$TMP/index.html" | sort -u); do
    curl -fsSL -k "$BASE$asset" -o "$TMP/$(basename "$asset")"
  done
  DIR="$TMP"
else
  [ -d frontend/build ] || { echo "No frontend/build: run the build first"; exit 1; }
  DIR="frontend/build"
fi

# 1. anything the browser loads by itself: src/href/url() pointing at another host (in HTML and CSS)
LOADS="$(grep -rhoE '(src|href)="https?://[^"]+"|url\((["'"'"']?)https?://[^)]+\)|@import[^;]*https?://[^;]+' "$DIR" --include='*.html' --include='*.css' || true)"
# 2. absolute URLs inside JS (most are harmless strings: SVG namespaces, React's error-page links)
ALLOWED='^https?://(www\.w3\.org|reactjs\.org|react\.dev|fb\.me|github\.com/(facebook|remix-run)|jsx\.dev|radix-ui\.com|tailwindcss\.com|ui\.shadcn\.com|zhuanlan\.zhihu\.com|www\.zhihu\.com|zhihu\.com|example\.com|reactrouter\.com|github\.com/ungap)'
URLS="$(grep -rhoE 'https?://[A-Za-z0-9.-]+\.[a-z]{2,}[^"'"'"' )<>\\]*' "$DIR" --include='*.js' | sort -u | grep -vE "$ALLOWED" || true)"

echo "checked: $DIR"
if [ -n "$LOADS" ]; then
  echo "FAIL: the page loads these from other sites:"; echo "$LOADS"; exit 1
fi
if [ -n "$URLS" ]; then
  echo "Absolute URLs in the JavaScript (check none is fetched on load):"; echo "$URLS" | sed 's/^/  /'
  if echo "$URLS" | grep -qiE 'fonts\.(googleapis|gstatic)|cdn|unpkg|jsdelivr|cloudflare|googletagmanager|google-analytics|sentry|segment'; then
    echo "FAIL: a CDN / font / tracking host is referenced"; exit 1
  fi
fi
echo "OK: nothing is loaded from other sites"
