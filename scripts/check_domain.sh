#!/usr/bin/env bash
# Card 6.3 check: the domain points at the server and serves Bridge over valid HTTPS.
#   scripts/check_domain.sh DOMAIN SERVER_IP
set -uo pipefail
DOMAIN="${1:?usage: check_domain.sh DOMAIN SERVER_IP}"
IP="${2:?usage: check_domain.sh DOMAIN SERVER_IP}"
ok=1
pass() { echo "  ok   $*"; }
fail() { echo "  FAIL $*"; ok=0; }

echo "DNS"
for name in "$DOMAIN" "www.$DOMAIN"; do
  for resolver in 1.1.1.1 8.8.8.8 223.5.5.5; do   # Cloudflare, Google, AliDNS (mainland China)
    got="$(dig +short A "$name" @"$resolver" | tail -1)"
    [ "$got" = "$IP" ] && pass "$name -> $got (via $resolver)" || fail "$name -> '${got:-nothing}' via $resolver (want $IP)"
  done
done

echo "HTTPS"
health="$(curl -fsS --max-time 15 "https://$DOMAIN/api/health" 2>&1)"
[ "$health" = '{"ok":true}' ] && pass "https://$DOMAIN/api/health -> $health (certificate verified by curl)" || fail "health: $health"
issuer="$(echo | openssl s_client -connect "$DOMAIN:443" -servername "$DOMAIN" 2>/dev/null | openssl x509 -noout -issuer -enddate 2>/dev/null | tr '\n' ' ')"
echo "$issuer" | grep -qiE "Let's Encrypt|O = Let's Encrypt|R1[0-9]|E[0-9]" && pass "certificate: $issuer" || fail "certificate: ${issuer:-none}"
hsts="$(curl -fsSI --max-time 15 "https://$DOMAIN/" | grep -i '^strict-transport-security' | tr -d '\r')"
[ -n "$hsts" ] && pass "$hsts" || fail "no HSTS header"
www="$(curl -sSI --max-time 15 "https://www.$DOMAIN/some/path" | grep -iE '^(HTTP|location)' | tr -d '\r' | tr '\n' ' ')"
echo "$www" | grep -qE "30[18].*location: https://$DOMAIN/some/path" && pass "www redirects: $www" || fail "www redirect: $www"
http="$(curl -sSI --max-time 15 "http://$DOMAIN/" | grep -iE '^(HTTP|location)' | tr -d '\r' | tr '\n' ' ')"
echo "$http" | grep -qiE "30[18].*location: https://$DOMAIN" && pass "http -> https: $http" || fail "http redirect: $http"

[ $ok = 1 ] && echo "DOMAIN CHECK PASSED" || { echo "DOMAIN CHECK FAILED"; exit 1; }
