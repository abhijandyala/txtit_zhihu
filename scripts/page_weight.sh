#!/usr/bin/env bash
# First-load weight of the landing page (index.html + the JS/CSS it loads + fonts/images those pull in), gzip-compressed.
# Must stay under 1.5 MB for judges on slower links in mainland China.
#   scripts/page_weight.sh                  # frontend/build (gzip -9 per file)
#   scripts/page_weight.sh https://DOMAIN   # the live site, as served (bytes on the wire with Accept-Encoding: gzip)
set -euo pipefail
cd "$(dirname "$0")/.."
LIMIT=$((1536 * 1024))
total=0
row() { printf '  %-48s %9s B\n' "$1" "$2"; total=$((total + $2)); }
if [ $# -ge 1 ]; then
  BASE="${1%/}"
  wire() { curl -sk -H 'Accept-Encoding: gzip' -o /dev/null -w '%{size_download}' "$BASE$1"; }
  html="$(curl -fsSk "$BASE/")"
  row "/" "$(wire /)"
  for a in $(grep -oE '/static/[^"]+\.(js|css)' <<<"$html" | sort -u); do row "$a" "$(wire "$a")"; done
  for a in $(curl -fsSk "$BASE$(grep -oE '/static/css/[^"]+\.css' <<<"$html" | head -1)" | grep -oE '/static/media/[^)"]+' | sort -u); do
    row "$a" "$(wire "$a")"; done
else
  B=frontend/build
  gz() { gzip -9c "$B$1" | wc -c | tr -d ' '; }
  row "/index.html" "$(gz /index.html)"
  for a in $(grep -oE '/static/[^"]+\.(js|css)' "$B/index.html" | sort -u); do row "$a" "$(gz "$a")"; done
  for css in $(grep -oE '/static/css/[^"]+\.css' "$B/index.html"); do
    for a in $(grep -oE '/static/media/[^)"]+' "$B$css" | sort -u); do row "$a" "$(gz "$a")"; done
  done
fi
printf '  %-48s %9s B  (%.2f MB, limit 1.50 MB)\n' "TOTAL first load" "$total" "$(echo "$total/1048576" | bc -l)"
[ "$total" -lt "$LIMIT" ] && echo "PAGE WEIGHT OK" || { echo "PAGE WEIGHT TOO HIGH"; exit 1; }
