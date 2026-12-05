# Phase 0: Clean slate (cards)

**Goal:** the copied Booked code runs on localhost with **zero Emergent code**, a lean set of
packages, no outside scripts that China blocks, and a one-click "Try demo" login.

**Database:** Postgres + pgvector (hosted on Railway later), not MongoDB.
**Time budget:** about 2 hours (Sat ~3:00–5:00 pm Eastern).
**Working name:** "Bridge" (the team name is "Bridge出海"; we can rename later).

---

## Card 0.1: Baseline commit + disclosure (10 min)
**Why:** proves which code came from Booked and which we wrote during the hackathon (originality rule).
- [ ] First commit = the untouched Booked copy, message "Baseline: imported from Vibecon project Booked (prior work, disclosed)"
- [ ] `README.md`: one-paragraph product description + a **Prior work** section naming Booked, the repo and what we reuse
- [ ] `DEVLOG.md`: a timestamped log, one line per finished card
- **Done when:** `git log` shows the baseline commit, and README has the disclosure

## Card 0.2: Delete Emergent platform leftovers (10 min)
Delete:
- [ ] `.emergent/` (Emergent's internal run records)
- [ ] `e1_test_reports/`, `test_reports/`, `backend/e1_tests/` (Emergent's auto-generated tests)
- [ ] `mobile/` (unused Expo template from Emergent)
- [ ] `auth_testing.md`, `.gitconfig`

Move:
- [ ] `memory/` (Booked's product docs) → `docs/prior-work/booked/`, kept for the disclosure
- **Done when:** none of those folders exist at the root

## Card 0.3: Backend: remove Emergent services (35 min)
| File | Action | Why |
|---|---|---|
| `storage.py` | Delete | Emergent object storage |
| `jev.py`, `junk_rules.py` | Delete | Jev classifier through Emergent (replaced by OpenAI in Phase 3) |
| `payments_routes.py`, `catalog.py` | Delete | Stripe through the Emergent proxy + Booked plans/voices |
| `emailer.py` | Delete | Emergent email proxy (rebuilt with Resend in Phase 3) |
| `files_routes.py`, `onboarding_routes.py`, `contacts_routes.py`, `business.py`, `csv_parser.py` | Delete | Booked's home-service onboarding; new routes come in Phases 1–3 |
| `tests/` | Delete | Tests for the deleted Booked features |
| `auth_routes.py` | Rewrite | See card 0.4 |
| `server.py` | Rewrite | Mount only health + auth; indexes only for users/sessions |
| `core.py` | Rewrite for Postgres (asyncpg) | We switched from MongoDB to Postgres + pgvector |
| `validation.py`, `models.py` | Keep (trim models) | Input checks |
- **Done when:** `grep -ri emergent backend/` returns nothing

## Card 0.4: New login: "Try demo" + email/password (30 min)
- [ ] `POST /api/auth/demo`: creates (or reuses) a demo user and sets the session cookie. One click for judges.
- [ ] `POST /api/auth/register` and `POST /api/auth/login`: email + password, hashed with bcrypt
- [ ] Keep `GET /api/auth/me` and `POST /api/auth/logout`
- [ ] Cookie `secure` flag comes from settings (off on http://localhost, on in production)
- [ ] Zhihu login added in Phase 6 (needs your verification approved)
- **Done when:** demo login returns a user, and `/api/auth/me` works with the cookie

## Card 0.5: Lean packages + settings (15 min)
- [ ] Replace the 100+ line `requirements.txt` (with Emergent's private packages) with only what we use:
  `fastapi`, `uvicorn[standard]`, `asyncpg`, `pgvector`, `python-dotenv`, `httpx`, `passlib[bcrypt]`,
  `pydantic`, `openai` (Twilio and Resend get added in their phases)
- [ ] `backend/settings.py`: reads `.env`, gives a clear error naming any missing key
- [ ] Python virtual environment in `backend/.venv` (the Mac has Python 3.14)
- **Done when:** `pip install -r requirements.txt` finishes clean

## Card 0.6: Local database (10 min)
- [ ] `docker-compose.yml` with Postgres 16 + pgvector (`pgvector/pgvector:pg16`) and a saved data volume, matching what Railway hosts
- [ ] `DATABASE_URL` in `backend/.env` and `.env.example` (replaces MONGO_URL / DB_NAME)
- [ ] `docker compose up -d db`
- **Done when:** the backend connects, enables the `vector` extension, and creates the users and sessions tables on start

## Card 0.7: Frontend cleanup (35 min)
| Item | Action | Why |
|---|---|---|
| `public/index.html` | Remove `emergent-main.js`, PostHog tracking, the Google Fonts link and the "emergent.sh" description | Emergent code; Google and PostHog are blocked or slow in China |
| Fonts | Self-host Inter (`@fontsource/inter`) | No Google Fonts |
| `craco.config.js` | Remove the Emergent overlay + health-check plugin | Emergent dev tools |
| `package.json` | Remove `@emergentbase/overlay`, `@emergentbase/visual-edits`, the `packageManager` pin | Emergent private packages; this Mac has npm, not yarn |
| `Landing.jsx` | Remove the image hosted on Emergent's servers and "Sign in with Google"; add **Try demo** + an email login | New login |
| `AuthCallback.jsx`, `Onboarding.jsx`, `components/onboarding/` | Delete | Emergent login callback + Booked onboarding |
| New app shell | Sidebar: **Playbook**, **Discover**, **Contacts**, **Calls**, **Settings** (empty pages for now) | Phases 1–4 fill these in |
| Keep | `components/ui/` (shadcn), Tailwind, `lib/api.js`, `AuthContext` (rewired) | Reusable UI kit |
- **Done when:** `npm install` + `npm start` works, and the browser's network tab shows **no requests to anything except localhost**

## Card 0.8: Smoke test + commit (10 min)
- [ ] `grep -ri emergent` across the repo (excluding `docs/prior-work`) → 0 results
- [ ] Backend `GET /api/health` → `{"ok": true}`
- [ ] Open localhost → click **Try demo** → land on the empty Playbook page
- [ ] Commit "Phase 0: remove Emergent, lean stack, demo login" + a DEVLOG line
- **Done when:** all four pass

---

**Risks**
- Python 3.14 is very new: if a package fails to install, use Python 3.12 via Homebrew.
- Booked's old Create React App setup is dated, but we keep it in Phase 0 (switching to Vite costs time and gains nothing now).
