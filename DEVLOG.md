# Dev log

One line per finished card. Times are local (Eastern), with Beijing time in brackets.

- 2026-12-05 15:20 EST (12-06 04:20 Beijing): Card 0.1 done. Baseline commit is the untouched Booked copy (185 files); added README with the prior-work disclosure, PLAN.md, docs/phase-0.md and this log.
- 2026-12-05 15:20 EST (12-06 04:20 Beijing): Card 0.2 done. Deleted Emergent leftovers (.emergent/, Emergent auto-tests and reports, unused mobile/ template, auth_testing.md, Emergent bot .gitconfig); moved Booked's product docs to docs/prior-work/booked/.
- 2026-12-05 15:21 EST (12-06 04:21 Beijing): Card 0.3 done. Deleted Emergent-backed and Booked-only backend files (storage, Jev, Stripe, email proxy, home-service onboarding, Booked tests, Emergent pytest config); core.py now uses Postgres (asyncpg) with users + sessions tables and the pgvector extension; server.py mounts only health + auth; Emergent sign-in exchange removed. requirements.txt is replaced in Card 0.5.
- 2026-12-05 15:22 EST (12-06 04:22 Beijing): Card 0.4 done. New sign-in: POST /api/auth/demo (one-click demo user), /register and /login (email + password, bcrypt), plus /me and /logout; sessions in Postgres; cookie Secure flag from COOKIE_SECURE. Tested all routes against a temporary Postgres (13/13 checks pass).
- 2026-12-05 15:23 EST (12-06 04:23 Beijing): Card 0.5 done. requirements.txt cut from 120+ packages (incl. Emergent's private ones) to 9 pinned ones (asyncpg + pgvector instead of motor); backend/settings.py reads .env and names any missing key; backend/.venv on Python 3.14 installs clean; .env.example now committed (real .env still ignored).
- 2026-12-05 15:24 EST (12-06 04:24 Beijing): Card 0.6 done. docker-compose.yml runs Postgres 16 + pgvector (bridge-db, port 5433 since 5432 was taken, saved volume); DATABASE_URL replaces MONGO_URL/DB_NAME in .env and .env.example; backend start enables pgvector 0.8.7 and creates users + sessions; demo login stored a user.
