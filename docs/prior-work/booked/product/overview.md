# Requirements: Mike's AI Salesperson (VibeCon SF 2026, Construction & field services)

Source docs: user-uploaded FLOW.md (13-step flow, source of truth) and HANDOFF.md.
Product name and assistant name: placeholder "Ava" (configurable at signup).

## Core Value
An AI salesperson that learns a small trade business, practices in a simulator until it passes a driving test, then calls customers, books them, collects a payment, and keeps improving. Hero: the simulator plus driving test before Go Live.

## Personas & Roles
- **Owner (Mike)**: small plumbing shop owner. Signs up, teaches the AI, sets rules, approves lessons, watches the dashboard. One owner per business account.
- **Customer (Sarah)**: lead or past customer contacted by the AI (later phases). No login.
- **Judge**: uses a test owner login on the published URL.

## Features
| id | feature | persona | phase |
|---|---|---|---|
| F-1 | Emergent-managed Google login | Owner | 1 |
| F-2 | Signup page: name, business name, cell phone, website URL | Owner | 1 |
| F-3 | Upload business files (PDF, images, docs) to Emergent Object Storage | Owner | 1 |
| F-4 | Optional customer CSV upload, parsed into a contact list | Owner | 1 |
| F-5 | Assistant voice + name pick (default "Ava, friendly and calm") | Owner | 1 |
| F-6 | Plan pick + Stripe test-mode payment ($99/mo, $10 per booked job, $19 founding) | Owner | 1 |
| F-7 | Welcome email via Resend after signup completes | Owner | 1 |
| F-8 | Changelog kept in the repo | Team | 1 |
| F-9 | AI studies website + files → draft business card with sources, missing + conflict lists | Owner | 2 |
| F-10 | Teaching call via Retell → final business card, owner edits/confirms | Owner | 3 |
| F-11 | Rules screen (who, offer, slots, hours, channels, flags, caller ID), enforced in code | Owner | 4 |
| F-12 | Simulator: pretend customers, text practice + few voice calls, grading, lessons, A/B | Owner | 5 |
| F-13 | Driving test report card, Go Live locked until pass | Owner | 6 |
| F-14 | Go Live: real calls to consenting people, booking, $89 Stripe link, confirmation | Owner/Customer | 7 |
| F-15 | Callbacks + reply handling | Customer | 8 |
| F-16 | Dashboard Live / Calls / Results + "This was wrong" | Owner | 9 |
| F-17 | Nightly practice, reminders, weekly email (stretch) | Owner | 10 |
| F-18 | Polish, judge test login, publish | Team | 11 |

## Phases
- **Phase 1** → Signup + onboarding (Step 1 of FLOW) → F-1..F-8. [requirement](phase1/requirement.md) · [journeys](phase1/journeys.md)
- Phase 2 → AI studies website + files → F-9
- Phase 3 → Teaching call (Retell; publish right after) → F-10
- Phase 4 → Rules → F-11
- Phase 5 → Simulator (hero) → F-12
- Phase 6 → Driving test → F-13
- Phase 7 → Go Live → F-14
- Phase 8 → Callbacks/replies → F-15
- Phase 9 → Dashboard → F-16
- Phase 10 → Stretch → F-17
- Phase 11 → Polish/submit → F-18
User said "go one by one": each phase starts only after the user approves.

## UI/UX Rules
- Plain English, non-technical owner. One simple page per step.
- Unfinished features labelled "Coming soon", never faked.
- No real private data on screen; synthetic data only.
- Every future call opens with the AI + recording disclosure line.

## Integrations
| need | choice |
|---|---|
| Login | Emergent-managed Google Auth |
| File storage | Emergent Object Storage (never base64 in Mongo) |
| Payments | Stripe TEST mode, key from pod env (no user key) |
| Email out | Resend (Emergent-managed) |
| AI (reading, grading, lessons, pretend customers) | Claude via Emergent Universal LLM key (strongest available) |
| Calls (phase 3+) | Retell AI, user's key + 2 numbers; live model Claude 4.5 Haiku, backup GPT-4.1 |
| Fast classification (only where fast yes/no/category decisions are needed) | Jev (TypeSafe) via Emergent Universal key. Uses: (1) CSV row sorting past_customer/open_quote + junk flag — follow-up right after phase 1; (2) emergency/angry detection in lead emails + replies → flag Mike — phases 4/8/9; (3) "stop contacting me" detection in texts/emails → do-not-call — phases 8/9; (4) reply intent confirm/reschedule/cancel/question — phases 9/10; (5) practice-call scoring: outcome, lost reason, AI disclosure yes/no — phases 5/6 |
| Texts (later, optional) | Twilio, verified numbers only |
| Lead email in (stretch) | SendGrid inbound; paste/upload built first |

## Edge Cases
- Payment cancelled → plan stays unpaid, owner can retry.
- Bad CSV → clear error, signup still continues (CSV optional).
- Unsupported/oversized file → rejected with message.
- Invalid website URL or phone → inline validation.

## Seed Data
None in phase 1. A synthetic sample customers CSV and sample price list may be provided as downloadable examples for demo.
