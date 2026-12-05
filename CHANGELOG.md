# Changelog

## Follow-up 1a — Jev CSV row sorting (2026-10)
### Added
- Customer CSV import now runs Jev (TypeSafe `jev-latest`, Emergent Universal key, `backend/jev.py`): one batched call per
  25 rows (max 5 in parallel, 8 s total timeout). A 200-row CSV sorts in under 1 s.
  - Blank or unclear `type` → Jev picks past_customer / open_quote (`type_source: "auto"`, `auto_sorted: true`, "auto-sorted" tag
    in the preview). Explicit valid types from the CSV are always kept (`type_source: "csv"`).
  - Junk rows (yes-probability ≥ 0.85) are left out of `contacts` and go to the new `flagged_rows` collection, shown as
    "N rows flagged as junk". "Keep" (`POST /api/contacts/flagged/{flag_id}/keep`) moves a row into contacts.
  - If Jev fails or times out: CSV type or the past_customer default, nothing flagged, and the screen shows
    "Auto-sorting unavailable, imported as-is" (`auto_sorting: "unavailable"` on the import).
- Test hooks for the failure path: header `X-Simulate-Jev-Failure: 1` (honoured only when `JEV_ALLOW_SIMULATED_FAILURE=true`),
  or `JEV_FORCE_FAIL=true` in backend/.env (needs a backend restart).
- The sample CSV now has 10 rows: 2 junk rows and 4 with no type.
- Junk guard (fix for real rows being dropped): a row counts as junk only if Jev's score is above 0.9. Rows with a real-looking
  phone or email need a score of at least 0.97. Placeholder numbers (555-555-5555, 123-456-7890, 000…, all one digit) and
  keyboard-mash emails (asdf@asdf.com) don't count as real (`backend/junk_rules.py`). Every Jev batch also includes labelled
  reference examples (real vs junk), so 1-row uploads are judged with context.

### Fixed
- Autosave race: a pending voice/details save is now sent (and awaited) on Continue and on leaving the step.

## Phase 1 — Signup + onboarding (2026-10)
### Added
- Landing page (logged out) with "Get started"; Emergent-managed Google login (httpOnly cookie, Bearer also accepted).
- One onboarding page, 5-step stepper with autosave + resume:
  1. Your name, business name, cell phone (validated, stored formatted + E.164), website (validated, normalized to `https://`).
  2. Business files → Emergent Object Storage (PDF/PNG/JPG/JPEG/WEBP/HEIC/DOCX/TXT, ≤15 MB, ≤10 files), remove = soft delete.
  3. Optional customer CSV → `contacts` (name, phone, email, type past_customer/open_quote, notes); imported/skipped counts,
     5-row preview, synthetic sample CSV download, "Skip for now". Re-upload replaces the previous import.
  4. Assistant voice (4 preset ids, default `friendly_calm`, `retell_voice_id` placeholder) + assistant name (default "Ava").
  5. Plans: $99/month (Stripe Checkout subscription), $19 founding member (one-time Checkout), $10 per booked job (no charge).
     Prices server-side only; "Paid" set only after re-reading the Checkout session from Stripe (status endpoint, refresh, webhook).
- Completion screen with "Coming next" label and saved-data summary; welcome email via Emergent-managed Resend (background task;
  failures logged + stored on the business, never block completion).
- Strict per-owner isolation: every query filters by `owner_id`; other owners' ids return 404.
- OpenAPI at `/api/openapi.json`, Swagger at `/api/docs`.
- Seed script for two test owners (`backend/seed_test_users.py`).

### Data model (ready for later phases)
`users`, `user_sessions`, `businesses` (one per owner: details, voice, plan, progress, welcome_email),
`business_files` (`study_status` for phase 2), `contacts` (`consent_status` for go-live), `contact_imports`, `payment_transactions`.

### Not built (later phases)
Website/file studying, teaching call, Retell, Twilio, simulator, driving test, go-live.
