# Phase 7 QA: the environment every QA run uses. Source it:  source scripts/qa_env.sh
# Points the backend AND every test script at the separate bridge_qa database (never your dev data or the demo
# snapshot), with test mode on and email as a dry run (nothing is delivered). Real email / phone cards (7.10, 7.20)
# override OUTREACH_DRY_RUN, OUTREACH_TEST_TO, CALL_TEST_TO and PUBLIC_BASE_URL for their own run only.
QA_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")/.." && pwd)"
_dev_url="$(grep -E '^DATABASE_URL=' "$QA_ROOT/backend/.env" | cut -d= -f2-)"
export QA_DB=bridge_qa
export DATABASE_URL="${_dev_url%/*}/$QA_DB"
export OUTREACH_TEST_MODE=true
export OUTREACH_DRY_RUN="${OUTREACH_DRY_RUN:-true}"
export ALLOW_SHARED_DEMO="${ALLOW_SHARED_DEMO:-true}"
export BRIDGE_API="${BRIDGE_API:-http://localhost:8010/api}"
export QA_LOG="$QA_ROOT/docs/qa/log.md"
unset _dev_url
