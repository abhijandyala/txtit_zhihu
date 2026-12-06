#!/usr/bin/env bash
# Card 6.9: gives the demo a fresh shared AI budget for today (the budget is counted per UTC day, so it also
# resets by itself every day at 08:00 Beijing time). Shows what was spent first. Removes leftover guest accounts
# older than 24 hours too. Run it before judging starts.
#   scripts/reset_demo_budget.sh bridge@HOST
set -euo pipefail
HOST="${1:?usage: reset_demo_budget.sh bridge@HOST}"
ssh "$HOST" 'cd /srv/bridge/app && docker compose -f docker-compose.prod.yml --env-file /srv/bridge/deploy.env exec -T db \
  psql -U bridge -d bridge -v ON_ERROR_STOP=1 -c "SELECT day, round(usd::numeric, 2) AS usd_spent FROM demo_spend ORDER BY day DESC LIMIT 5;" \
  -c "DELETE FROM demo_spend WHERE day = (now() AT TIME ZONE '"'"'utc'"'"')::date;" \
  -c "DELETE FROM users WHERE user_id LIKE '"'"'user_guest_%'"'"' AND created_at < now() - interval '"'"'24 hours'"'"';" \
  -c "SELECT count(*) AS guests_now FROM users WHERE user_id LIKE '"'"'user_guest_%'"'"';"'
echo "demo budget reset for today (limit: DEMO_DAILY_USD in the server's backend/.env)"
