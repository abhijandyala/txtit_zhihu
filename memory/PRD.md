# PRD: Mike's AI Salesperson ("Booked") — VibeCon SF 2026

## Original problem statement
AI salesperson for a small plumbing shop. It learns the business, practices in a simulator, must pass a driving test before Go Live, then calls customers, books them and takes payment. Phase 1 = Step 1 of FLOW: signup and onboarding only. Full specs: /app/memory/product/overview.md, phase1/requirement.md (REQ-1..31, Q-1..6), phase1/journeys.md (JRN-1..23).

## Personas
- Owner (Mike): non-technical plumbing shop owner, one owner per business.
- Customer (Sarah): contacted later, no login.
- Judge: uses a test owner login.

## Architecture
- FastAPI (modular: core, auth_routes, onboarding_routes, files_routes, contacts_routes, payments_routes, storage, emailer, validation, csv_parser, catalog) + MongoDB + React (CRA, shadcn, Tailwind).
- Auth: Emergent Google OAuth -> httpOnly `session_token` cookie (Bearer also accepted).
- Files: Emergent Object Storage, path `booked/uploads/{owner_id}/{uuid}.{ext}`, soft delete.
- Payments: Stripe test key from pod env (`sk_test_emergent` via the Emergent Stripe proxy), raw stripe SDK, Checkout subscription ($99/mo) + one-time payment ($19). Paid is set only after re-reading the session from Stripe (status poll, refresh, webhook `/api/webhook/stripe`).
- Email: Emergent-managed Resend, `EMAIL_FROM_NAME=Booked`, background task, result stored on business.welcome_email.
- OpenAPI: /api/openapi.json, Swagger /api/docs.

## Implemented (2026-10, Phase 1)
- Landing + Get started, Google login, protected /onboarding.
- 5-step stepper with autosave + resume: details (validation, https normalization, E.164 phone), files, customer CSV (sample, counts, preview, skip), voice + name, plan + Stripe.
- Completion screen with "Coming next" and summary; welcome email.
- Per-owner isolation (404 for other owners' ids).
- Tested: 29/29 backend pytest, frontend flows, real Stripe $99 card payment -> Paid, welcome email 202.

## Implemented (2026-10, Follow-up 1a: Jev CSV sorting)
- Jev classifies blank/unclear contact types and flags junk rows on CSV import (batched 25 rows/call, 5 parallel; 200 rows ~0.4-3.5s).
- Junk rows go to `flagged_rows`; Keep moves them to contacts. Failure path imports as-is with a banner; test hook header `X-Simulate-Jev-Failure: 1`.
- Tested: 10/10 new pytest (backend/tests/test_phase1_jev_csv.py) + UI at 390px.

## Backlog
- P0 Phase 2: AI studies website + files -> draft business card (Claude via Universal key).
- P1: Stripe webhook signature verification; remove seeded test tokens before go-live; dev reset endpoint.
- P2: Subscription lifecycle (cancel/renew) handling, per-job metered billing once bookings exist, real voice samples (Retell mapping via voice preset id).
