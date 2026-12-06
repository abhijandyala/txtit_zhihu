#!/usr/bin/env bash
# Card 6.9: the freeze, once the site is live. Fills in the placeholders, rebuilds the PDFs, runs the final checks
# against production, then commits, tags v1.0-submission and pushes.
#   scripts/freeze.sh DOMAIN bridge@HOST "TEAM NAME" VIDEO_LINK
# Stops before committing if any check fails. Nothing is submitted: you press Submit on the hackathon site.
set -euo pipefail
cd "$(dirname "$0")/.."
DOMAIN="${1:?usage: freeze.sh DOMAIN bridge@HOST \"TEAM NAME\" VIDEO_LINK}"; HOST="${2:?}"; TEAM="${3:?}"; VIDEO="${4:?}"
TAG=v1.0-submission
git rev-parse -q --verify "refs/tags/$TAG" >/dev/null && { echo "tag $TAG already exists"; exit 1; }

echo "== 1. fill in the placeholders"
FILES=$(grep -rlE '\[DOMAIN\]|\[Team name|\[团队名称\]|\[TEAM / REGISTRATION ID\]|\[VIDEO\]' README.md docs/submission docs/video docs/zhihu-oauth-email.md 2>/dev/null || true)
for f in $FILES; do
  DOMAIN="$DOMAIN" TEAM="$TEAM" VIDEO="$VIDEO" python3 - "$f" <<'PY'
import os, sys
p = sys.argv[1]; s = open(p, encoding="utf-8").read()
for a, b in [("[DOMAIN]", os.environ["DOMAIN"]), ("[Team name on the hackathon site]", os.environ["TEAM"]),
             ("[黑客松网站上的团队名称]", os.environ["TEAM"]), ("[Team name]", os.environ["TEAM"]),
             ("[团队名称]", os.environ["TEAM"]), ("[VIDEO]", os.environ["VIDEO"])]:
    s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)
PY
  echo "   $f"
done
python3 scripts/submission_pdf.py

echo "== 2. production checks"
scripts/check_domain.sh "$DOMAIN" "$(ssh -G "$HOST" | awk '/^hostname /{print $2}')"
scripts/check_no_external.sh "https://$DOMAIN"
scripts/page_weight.sh "https://$DOMAIN"
scripts/remote_checks.sh "$HOST"
backend/.venv/bin/python scripts/submission_shots.py "https://$DOMAIN" "https://$DOMAIN/api" >/dev/null && echo "   Try demo (中文 + English) screenshots retaken from production"
python3 scripts/submission_pdf.py
scripts/reset_demo_budget.sh "$HOST"

echo "== 3. key scan, commit, tag, push"
python3 scripts/scan_keys.py || { echo "stopping: a key would be committed"; exit 1; }
echo "   reminder: run a China speed test (17ce.com / boce.com) on https://$DOMAIN before you submit"
git add -A
git commit -m "Submission: live at https://$DOMAIN" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
git tag -a "$TAG" -m "Bridge出海: Zhihu Hackathon S3 submission (https://$DOMAIN)"
git push origin HEAD "$TAG"
echo "frozen: $TAG pushed. Now press Submit on the hackathon site (docs/submission/提交信息.md has every field)."
