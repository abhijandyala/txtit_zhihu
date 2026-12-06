#!/usr/bin/env bash
# Phase 7 QA: runs every check_*.py, smoke_phase*.py and qa_*.py against the QA backend + bridge_qa database.
#   scripts/qa_all.sh            everything (start scripts/qa_backend.sh first, in another terminal or in the background)
#   scripts/qa_all.sh smoke      only scripts whose name contains "smoke" (any filter text works)
# One line per script: PASS / FAIL / SKIP (needs …) and seconds. Full output: docs/qa/out/runs/<script>.log.
# Summary saved to docs/qa/out/runs/summary.txt. Exit code 1 if anything failed.
set -uo pipefail
cd "$(dirname "$0")/.."
source scripts/qa_env.sh
FILTER="${1:-}"
LIMIT_S="${QA_SCRIPT_TIMEOUT:-1200}"
RUNS=docs/qa/out/runs
mkdir -p "$RUNS"
curl -sf -m 3 "${BRIDGE_API}/health" >/dev/null || { echo "The QA backend isn't up at $BRIDGE_API: run scripts/qa_backend.sh first"; exit 1; }

# Scripts that can't run in a plain local QA run, and the card that covers them.
skip_reason() {
  case "$1" in
    check_prod_local|qa_prod) [ "${QA_PROD:-}" = 1 ] || echo "needs the production stack running locally (card 7.35, QA_PROD=1)";;
    check_real_loop)  echo "runs on the production server with your inbox and phone (card 6.5)";;
    check_phone)      [ -n "${PUBLIC_BASE_URL:-}" ] || echo "needs the tunnel: scripts/tunnel.sh + PUBLIC_BASE_URL (card 7.10)";;
    check_vault)      echo "a helper smoke_phase1 runs on its exported vault (not standalone)";;
  esac
}

scripts=$( (cd backend/scripts && ls check_*.py; ls smoke_phase*.py | sort -V; ls qa_*.py 2>/dev/null | grep -v '^qa_common.py$') | sed 's/\.py$//')
pass=0; fail=0; skip=0; failed=()
summary="$RUNS/summary.txt"
echo "QA run $(date '+%Y-%m-%d %H:%M') on database $QA_DB${FILTER:+ (filter: $FILTER)}" | tee "$summary"
for s in $scripts; do
  [ -n "$FILTER" ] && [[ "$s" != *"$FILTER"* ]] && continue
  why="$(skip_reason "$s")"
  if [ -n "$why" ]; then
    printf '  SKIP  %-24s       %s\n' "$s" "$why" | tee -a "$summary"; skip=$((skip + 1)); continue
  fi
  t0=$(date +%s)
  (cd backend && perl -e 'alarm shift; exec @ARGV' "$LIMIT_S" .venv/bin/python -u -m "scripts.$s") > "$RUNS/$s.log" 2>&1
  rc=$?; dt=$(( $(date +%s) - t0 ))
  if [ $rc -eq 0 ]; then
    note="$(grep -E 'NOT RUN|skipped|except the phone' "$RUNS/$s.log" | head -1 | sed 's/^ *//' | cut -c1-90)"
    printf '  PASS  %-24s %4ss %s\n' "$s" "$dt" "${note:+ (part not run: $note)}" | tee -a "$summary"; pass=$((pass + 1))
  else
    last="$(grep -v -E ' INFO | WARNING ' "$RUNS/$s.log" | grep -v '^\s*$' | tail -1 | cut -c1-110)"
    [ $rc -eq 142 ] && last="timed out after ${LIMIT_S}s"
    printf '  FAIL  %-24s %4ss  %s\n' "$s" "$dt" "$last" | tee -a "$summary"; fail=$((fail + 1)); failed+=("$s")
  fi
done
echo "pass $pass · fail $fail · skip $skip${failed:+ · failed: ${failed[*]}}" | tee -a "$summary"
[ $fail -eq 0 ]
