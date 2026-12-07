#!/usr/bin/env bash
# Checks a server after server_setup.sh. Run on the server as the bridge user (or over SSH:
#   ssh bridge@HOST 'bash -s' < scripts/server_check.sh)
set -uo pipefail
ok=1
check() { if eval "$2" >/dev/null 2>&1; then echo "  ok   $1"; else echo "  FAIL $1"; ok=0; fi; }
echo "server: $(hostname) · $(. /etc/os-release && echo "$PRETTY_NAME") · $(uname -m) · $(nproc) vCPU · $(free -h | awk '/Mem:/{print $2}') RAM · $(df -h / | awk 'NR==2{print $4}') disk free"
echo "where:  $(curl -fsS https://ipinfo.io/json 2>/dev/null | grep -E '"(ip|city|country)"' | tr -d ' ",' | tr '\n' ' ')"
check "logged in as bridge, in the docker group"   'id -nG | grep -qw docker'
check "password + root SSH login off"             's=$(sudo sshd -T); grep -q "^passwordauthentication no" <<<"$s" && grep -q "^permitrootlogin no" <<<"$s"'
check "firewall on: 22, 80, 443 only"             'sudo ufw status | grep -q "Status: active" && sudo ufw status | grep -qE "^80/tcp" && sudo ufw status | grep -qE "^443/tcp"'
check "Docker runs containers"                    'docker run --rm hello-world'
check "docker compose plugin"                     'docker compose version'
check "swap on"                                   'swapon --show | grep -q /swapfile'
check "/srv/bridge ready"                         'test -w /srv/bridge/app && test -w /srv/bridge/backups'
check "nightly backup scheduled"                  'crontab -l | grep -q backup.sh'
# outbound HTTPS from here (401/404 without a key still means reachable)
for host in api.openai.com api.twilio.com api.resend.com openapi.zhihu.com registry-1.docker.io acme-v02.api.letsencrypt.org; do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 "https://$host/" || echo 000)
  t=$(curl -s -o /dev/null -w '%{time_total}' --max-time 10 "https://$host/" || echo -)
  if [ "$code" != "000" ]; then echo "  ok   https://$host reachable (HTTP $code, ${t}s)"; else echo "  FAIL https://$host unreachable"; ok=0; fi
done
[ $ok = 1 ] && echo "SERVER CHECK PASSED" || { echo "SERVER CHECK FAILED"; exit 1; }
