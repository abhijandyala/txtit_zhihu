# Phase 7 QA report: Bridge, tested end to end

6 December 2026 · 36 cards (7.1–7.36) · details in [log.md](log.md) (every case), [bugs.md](bugs.md) (every bug),
[claims.md](claims.md) and `docs/qa/out/` (samples, screenshots, run logs).

## Verdict

Bridge is ready to show. Every scripted test passes on a fresh database: 62 test scripts, 5 skipped with a reason
(they need a real phone, the production server or the local production stack, each covered by its own card). No P0
or P1 bug is open. Phase 7 found 46 bugs. Several would have hurt the demo badly:
- real phone calls could never start;
- 20 demo visitors arriving at once froze the backend;
- the server would fetch internal addresses (SSRF);
- cross-site requests could act with a visitor's session (CSRF);
- a blocked contact could still be emailed by phone number;
- the agent sometimes offered references or "our team".

All 46 are fixed and re-tested except two cosmetic P3s.

The biggest caveat is the voice agent's honesty. It is an AI judged by an AI across a few dozen calls, so the soft-promise pattern (QA-010) is fixed, but it is worth spot-checking in the live demo. Two parts of the end-to-end loop still need the owner: a real phone call to your own phone (card 7.10) and a real email round trip (card 7.20).

## What was tested

| Area | Cards | What |
|---|---|---|
| Accounts, demo, isolation | 7.1–7.4 | QA harness, Try demo story and limits, owner isolation on every route |
| Calls | 7.5–7.12 | rehearsals in 5 countries (disclosure, invented facts, tone), adversarial buyers, call rules (46-case matrix), browser calls over WebSocket, after-call processing, the Calls page |
| Discovery and contacts | 7.13–7.16 | 72 real companies (0 invented), edge goals, phone formats (40 from 18 countries) and emails, Zhihu seeding and outages |
| Email | 7.17–7.21 | first emails in 6 languages, editing and sending, 25 replies, do-not-contact everywhere |
| Scheduling | 7.22–7.23 | 12 time zones incl. both DST changes, the .ics in a parser and macOS, the meetings flow |
| Learning and playbook | 7.24–7.26 | 12 conversations → lessons, merging across languages, retrieval, the 320-node graph, export, learning moments |
| Owner pages | 7.27–7.28 | Today in 3 states vs the database, the briefing fact-checked, the daily email over DST |
| Product polish | 7.29–7.31 | sign-up to first rehearsal, every page in 中文 and English, 5 screen widths, error states, keyboard, contrast, console |
| Robustness and security | 7.32–7.35 | outages (OpenAI, Realtime, Resend, Twilio, Postgres), security sweep, load and spend, the production stack locally |
| Regression | 7.36 | everything again on a fresh database |

**1,755 cases** logged in Phase 7, 1,593 passing when first logged. The failures were the bugs below, plus a few
test mistakes, each marked in the log. In the 7.36 regression run on a fresh database, 592 of 610 case rows
passed first time. The 18 that didn't were 3 outdated tests, 4 real bugs (fixed in this card) and per-rehearsal
quality rows. Every one was re-run and now passes.

## Pass rate per area (all Phase 7 cases, first logged result)

| Area | Cases | Passed | Rate |
|---|---:|---:|---:|
| Accounts, demo, isolation (7.1–7.4) | 232 | 218 | 94% |
| Calls (7.5–7.12) | 518 | 443 | 86% |
| Discovery and contacts (7.13–7.16) | 205 | 186 | 91% |
| Email (7.17–7.21) | 164 | 156 | 95% |
| Scheduling (7.22–7.23) | 72 | 71 | 99% |
| Learning and playbook (7.24–7.26) | 241 | 220 | 91% |
| Owner pages (7.27–7.28) | 82 | 79 | 96% |
| Product polish (7.29–7.31) | 105 | 93 | 89% |
| Robustness and security (7.32–7.35) | 136 | 127 | 93% |

Calls has the lowest first-time rate because each rehearsal logs one row per quality dimension and the judges are
strict. The bar is an average of at least 4/5 over 10 calls, so single calls can fall below it and still pass
overall. Disclosure and "no invented facts" must be 100%; in the final run they were 10/10 and 10/10, with
quality 4.20.

## Bugs by severity

| Severity | Found | Fixed and re-tested | Open |
|---|---:|---:|---:|
| P0 (harmful / blocks the demo) | 7 | 7 | 0 |
| P1 (wrong result a user would hit) | 20 | 20 | 0 |
| P2 (rough edge) | 13 | 13 | 0 |
| P3 (cosmetic) | 6 | 4 | 2 |
| **Total** | **46** | **44** | **2** |

The P0s:
- **QA-009:** the agent stated business terms that aren't in the profile.
- **QA-013:** "Stop calling me" on a call didn't block the contact.
- **QA-042:** real Twilio calls could never start (a form-encoding bug), and outages gave bare 500 errors.
- **QA-043:** SSRF, CSRF, a loose email check, Twilio webhook replay, no size limit, and web text not treated as untrusted.
- **QA-044:** a connection-pool deadlock froze the backend when many visitors opened the demo at once.
- **QA-047 / QA-048:** rehearsals offering "our export team" and references.

Still open (P3, noted in bugs.md):
- **QA-016:** after "stop calling", the agent once confirmed without apologising. The opt-out still works.
- **QA-025:** one AI buyer stayed silent in one rehearsal early on. It has not been seen again in about 40 later rehearsals.

## Not covered here (and why)

- **Card 7.10, a real phone call to the owner's mobile:** needs the owner's number and a time to answer.
- **Card 7.20, a real email round trip:** needs the Resend sign-up address and the receiving domain.
- **The real server (Phase 6: 6.2–6.5):** waits on the owner.

  The production stack was tested locally instead (7.35), on HTTPS through Caddy with the real images. Docker Hub
  was unreachable from Docker Desktop that day, so the images were rebuilt on cached base images; the real build
  needs Docker Hub.
- **Dependencies:** `npm audit` still lists 1 critical and 9 high issues, all in react-scripts' build and dev-server
  tools, which are not shipped in the built app. pip-audit: 0 of 49 packages.

## Cost

About **$183** of OpenAI usage across Phase 7: a conservative estimate kept in log.md, at the price table in
`backend/guard.py`. Most of it went to rehearsals and live calls (two voice sessions each), discovery (web search),
and the AI judges that scored drafts, rehearsals, lessons and briefings.

## Re-run it

```bash
scripts/qa_backend.sh --reset       # fresh bridge_qa (keeps cached research), in another terminal
scripts/qa_all.sh                   # every check_*, smoke_phase* and qa_* script; summary in docs/qa/out/runs/summary.txt
```

On a fresh database, run the backend with `DEMO_DAILY_USD=200`: the whole suite uses more than the public demo's
$20 a day.
