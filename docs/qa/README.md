# QA (Phase 7): how it works

The plan and all 36 cards: [../phase-7.md](../phase-7.md). Results: [log.md](log.md). Bugs: [bugs.md](bugs.md).
Final report (card 7.36): `report.md`.

## The rules
1. **A separate database.** QA runs against `bridge_qa` in the same Postgres container, never the dev database
   (`bridge`) or the demo snapshot. `qa_common.py` refuses to run against any other database.
2. **Never contact a real company.** Test mode is on and email is a dry run. Only cards 7.10 (a real call to your
   phone) and 7.20 (a real email to your inbox) send anything real, and only to you.
3. **Write it down.** Every case is a row in `log.md`; every failure is a `QA-###` entry in `bugs.md`
   (P0 unsafe or demo-breaking, P1 wrong, P2 confusing, P3 nice to have).
4. **Fix as you go.** P0 and P1 bugs under ~30 minutes get fixed inside the card and re-run. Never weaken a safety
   rule to make a test pass.
5. **Leave a check behind.** Cases become `backend/scripts/qa_<area>.py`, so `qa_all.sh` re-runs everything.
6. **AI-judged cases** use `judge(rubric, text, facts)` (the brain model), and the rubric is written in the log.
7. **Cost:** each card adds its OpenAI estimate with `add_cost()`; the running total is at the top of `log.md`.

## Running it
```bash
scripts/qa_backend.sh --reset     # fresh bridge_qa (keeps cached Zhihu answers + web research), backend on :8010
```
Leave it running (it stays in the foreground), then in another terminal:
```bash
scripts/qa_all.sh                 # every check_*, smoke_phase* and qa_* script: PASS / FAIL / SKIP per line
scripts/qa_all.sh smoke           # only the scripts whose name contains "smoke"
```
- One script by hand: `source scripts/qa_env.sh && cd backend && .venv/bin/python -m scripts.qa_demo`.
- The app in the browser: http://localhost:3001 (the frontend dev server talks to :8010, so it uses the QA database
  while the QA backend runs).
- Stop the QA backend: `scripts/qa_backend.sh --stop`. Restart your normal dev backend afterwards as usual.

**Files:**
- `docs/qa/out/runs/<script>.log`: the full output of each script (not committed)
- `docs/qa/out/backend.log`: the backend log (not committed)
- `docs/qa/out/`: screenshots and samples (committed)

**Skipped by `qa_all.sh` unless set up:**
- `check_phone`: needs the tunnel (card 7.10)
- `check_prod_local`: needs the production stack (card 7.35, `QA_PROD=1`)
- `check_real_loop`: needs the production server (card 6.5)

## Writing a QA script
```python
from scripts.qa_common import fresh_owner, fresh_guest, judge, log_case, new_bug, add_cost
owner, c = await fresh_owner("isolation")
r = await c.get("/playbook/graph")
log_case("7.4", "owner sees own graph", "200", r.status_code, r.status_code == 200)
```
