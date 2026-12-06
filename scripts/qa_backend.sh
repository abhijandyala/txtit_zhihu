#!/usr/bin/env bash
# Phase 7 QA: runs the backend on :8010 against the separate bridge_qa database (test mode on, email dry run).
#   scripts/qa_backend.sh           start (creates bridge_qa if missing), runs in the foreground, logs to docs/qa/out/backend.log
#   scripts/qa_backend.sh --reset   drop + recreate bridge_qa first (keeps the cached Zhihu answers and web research)
#   scripts/qa_backend.sh --stop    stop whatever backend is on :8010
# Stops any other backend on :8010 first (your dev backend uses the dev database; restart it later as usual).
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/qa_env.sh
PSQL=(docker exec -i bridge-db psql -U bridge -v ON_ERROR_STOP=1 -q)
stop() { pkill -f "uvicorn server:app.*--port 8010" 2>/dev/null && sleep 1 || true; }
[ "${1:-}" = "--stop" ] && { stop; echo "stopped"; exit 0; }
docker ps --format '{{.Names}}' | grep -qx bridge-db || { echo "bridge-db isn't running: docker compose up -d"; exit 1; }
stop

if [ "${1:-}" = "--reset" ]; then
  "${PSQL[@]}" -d bridge -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '$QA_DB' AND pid <> pg_backend_pid();" >/dev/null
  "${PSQL[@]}" -d bridge -c "DROP DATABASE IF EXISTS $QA_DB;"
  echo "dropped $QA_DB"
fi
if [ -z "$("${PSQL[@]}" -d bridge -Atc "SELECT 1 FROM pg_database WHERE datname = '$QA_DB'")" ]; then
  "${PSQL[@]}" -d bridge -c "CREATE DATABASE $QA_DB;"
  (cd backend && .venv/bin/python -c "import asyncio, core
async def m():
    await core.init_db(); await core.close_db()
asyncio.run(m())") 2>&1 | grep -v " INFO " || true
  # public data only: cached Zhihu answers (Zhida allows 100 a day) and fetched web pages / searches
  docker exec bridge-db pg_dump -U bridge -d bridge --data-only -t zhihu_cache -t research_cache | "${PSQL[@]}" -d "$QA_DB" >/dev/null
  echo "created $QA_DB with tables + $("${PSQL[@]}" -d "$QA_DB" -Atc "SELECT (SELECT count(*) FROM zhihu_cache) || ' Zhihu + ' || (SELECT count(*) FROM research_cache) || ' research'") cached answers"
fi

mkdir -p docs/qa/out
echo "QA backend on :8010 -> database $QA_DB (test mode, dry run). Log: docs/qa/out/backend.log"
cd backend
exec .venv/bin/uvicorn server:app --port 8010 >> ../docs/qa/out/backend.log 2>&1
