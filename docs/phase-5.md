# Phase 5: Owner side + demo polish (cards)

**Goal:** the owner (a Chinese exporter) opens Bridge and in one glance, **in Chinese**, sees what happened and what
to do next. A judge who clicks **Try demo** sees the **"it learned"** moment in 30 seconds:
1. **Today / 今日:** a daily briefing in Chinese (and English): new replies, drafts waiting for approval, meetings,
   calls and what they taught, and the best next actions.
2. **The whole app in English or 中文** with one switch.
3. **The learning story made visible:** every lesson shows the call that taught it and the later call that used it.
4. **A rich, instant demo:** each visitor gets their own demo account, loaded in about 2 seconds from a saved
   snapshot of real runs (countries, contacts, emails, calls, lessons), with no AI cost to open it.
5. **Safe to share:** demo accounts can't send real emails or dial phones, and have limits on costly AI actions.

**Time budget:** about 7 hours (Sat ~6:45 pm onward; Phase 5 was planned for Sunday 3 pm, so we're well ahead).

**Follow-ups from earlier phases, folded in here:**
| From | Problem | Card |
|---|---|---|
| Phase 1 | The country clusters in the graph float apart (nothing joins them) | 5.4 |
| Phase 2 | One UAE phone number was two numbers stuck together (`+97120551064732`) | 5.4 |
| Phase 2 | Team contacts use the full legal company name ("Prismica, S.L. (efectoLED) team") | 5.4 |
| Phase 4 | The agent says a short filler line before using a tool ("let me organise this…") | 5.9 |
| Phase 4 | A browser call closed before it connected stays "queued" forever | 5.9 |
| Phase 4 | The agent apologised for calling "on a Sunday morning": real phone calls should respect the contact's hours | 5.7 |
| Phase 4 | Follow-up drafts contain `[confirm …]` placeholders that could be sent by mistake | 5.9 |

**Rules we keep:** test mode stays on; nothing sends without the owner's approval; the AI disclosure opens every call;
practice lessons stay apart from real ones; no outside requests from the page (works from China).

**You need to do:** nothing new for this phase. (Still open from before: `CALL_TEST_TO` for the real phone test;
`OUTREACH_TEST_TO` + `RESEND_INBOUND_DOMAIN` for real email tests.)

---

## Card 5.1: Today page + daily briefing in Chinese (60 min)
- [ ] `backend/owner/today.py`, `today(owner)` gathers, in the owner's time zone:
  - **needs you:** replies waiting for an answer, drafts waiting for approval (first emails, suggested replies,
    follow-ups), meeting invites waiting for approval
  - **today's meetings:** time in their city and in Beijing time, with the contact and the agreed topic
  - **since yesterday:** emails sent, replies received (by intent), calls made (outcome, length), lessons learned
    (new / stronger, real vs practice)
  - **best next actions (max 5):** e.g. "reply to Lumina (proposed a time)", "approve the invite for Tue 10:00",
    "rehearse before Thursday's call with Ishigaki", "call Raito: they asked for a call"; each one links to the
    place to do it
- [ ] An AI-written briefing of 5–8 short lines in **Chinese** with an English version, using only the numbers and
  items above (no invented facts); cached per owner per day, with a **Refresh** button
- [ ] `GET /api/today`
- [ ] Frontend **Today / 今日** page, the first page after login: the briefing on top, then "Needs you" cards with
  one-click buttons (open draft, approve invite, open contact), today's meetings, and the activity since yesterday
- **Done when:** with the Phase 4 smoke data, Today shows the correct counts, the Chinese briefing matches them, and
  every button opens the right place

## Card 5.2: Daily briefing email (30 min)
- [ ] Every day at the owner's `work_start` (their time zone), email the Today briefing (Chinese first, English
  below) with links back to the app; skipped if nothing happened
- [ ] Sent to the owner's own address: `OUTREACH_TEST_TO` in test mode; a new profile field `owner_email` otherwise
- [ ] Runs from the backend's existing background loop; remembers the last day it sent so restarts don't send twice
- [ ] Settings: "Email me the daily briefing" on/off, and **Send it now** to try it
- **Done when:** **Send it now** delivers the briefing to the test inbox (dry run records it), and the schedule picks
  the right local time for a Shanghai owner

## Card 5.3: The whole app in English or 中文 (60 min)
- [ ] `frontend/src/i18n/`: a small dictionary (`en`, `zh`) and a `t("key")` hook; a language switch (EN / 中文) in
  the sidebar, remembered in the browser and in the profile (`ui_language`)
- [ ] Every fixed label on every page in both languages: sidebar, Today, Playbook, Discover, Contacts (panel,
  drafts, meetings, call buttons), Calls, Settings, Landing, toasts and empty states
- [ ] Where the content exists in both languages, show the chosen one: email translations (`body_zh`), call
  summaries (`summary_zh`), transcript lines (`zh`), lesson text (Chinese from the Zhihu seed where present), the
  briefing; dates and times in the chosen locale (`12月8日（周二）10:00`)
- [ ] Missing keys fall back to English and are listed in the browser console during development
- **Done when:** switched to 中文, every page shows Chinese labels with no stray English (except names and the
  buyer's own words), and switching back restores English

## Card 5.4: Playbook graph polish (45 min)
- [ ] A **"Your company"** hub node (from the profile: name, products) linked to every country you work in, so the
  web is one connected picture; shown larger, in the centre
- [ ] Short names for team contacts: "efectoLED team" instead of "Prismica, S.L. (efectoLED) team" (keep the legal
  name on the company node); a one-time fix for existing contacts
- [ ] Phone numbers: split numbers that were stuck together and keep the first valid one (fixes
  `+97120551064732`); test with the Phase 2 pages
- [ ] Lesson cleanup: lessons written as one-off to-dos (naming a company in a country / everyone lesson) are
  flagged in the node panel with "Rewrite as advice" (AI suggests a reusable version; the owner accepts)
- **Done when:** the graph is one connected web around your company, contact names are short, the UAE number is
  right, and a to-do lesson can be rewritten from the panel

## Card 5.5: The "it learned" story (60 min)
- [ ] Record use, not just teaching: when a call plan or an email draft uses a lesson, add a `used_in` link from the
  lesson to that interaction (calls: `briefing_lesson_ids`; emails: `lesson_ids`)
- [ ] The node panel for a lesson shows its **timeline**: taught by (call / email / Zhihu, date, the quote that
  taught it) → confirmed by → used in (each later call or email, with the line where the agent applied it)
- [ ] "Applied here": after a call, the fast model marks which used lessons the agent actually followed and quotes
  the line (stored on the call); the transcript highlights those lines
- [ ] **Learning moments** card on Today and on the Playbook page: the newest lesson that was taught in one
  conversation and applied in a later one, with both quotes side by side and a **Show in Playbook** glow link
- **Done when:** after the Phase 4 smoke calls, the Japan lesson's timeline shows Call 1 (taught) → Call 2 (used and
  applied, with the quote), and Today shows it as a learning moment

## Card 5.6: Instant demo from a snapshot (75 min)
- [ ] `backend/scripts/build_demo.py` runs the real flows once with a clean owner (Japan, Spain and UAE notes from
  Zhihu; cached discoveries; contacts; first emails with simulated replies in each language; a booked meeting; three
  or four calls including the Japan taught → applied pair; translations, summaries, follow-ups) and saves everything
  to `backend/demo/snapshot.json` (committed; no keys or private addresses in it)
- [ ] `demo.load(owner)` copies the snapshot into an owner in about 2 seconds with **no AI calls**: new ids, links
  kept, and times shifted so "yesterday" is still yesterday
- [ ] **Try demo** creates a fresh guest account per visitor (`user_demo_<random>`), loaded from the snapshot and
  deleted after 24 hours by the background loop; the old shared `user_demo` keeps working for our own tests
- [ ] **Reset demo** in Settings reloads the snapshot
- **Done when:** two browsers clicking Try demo get separate accounts, each opens a full Today page, graph, contacts
  and calls in under 3 seconds, and the learning moment is visible without starting anything

## Card 5.7: Safe to share (40 min)
- [ ] Demo accounts: test mode and dry run are forced on (no email ever leaves), phone calls are disabled with a
  clear note (browser calls and rehearsals still work)
- [ ] Limits per demo account per day on costly actions: 3 discoveries, 5 rehearsals, 15 minutes of browser calls,
  30 AI drafts; a friendly message when one is reached; our own accounts are not limited
- [ ] A global daily cap on OpenAI spend from demo accounts (estimated from token counts and call minutes), so one
  busy day can't drain the credits
- [ ] Real phone calls respect the contact: only on their weekdays between 09:00 and 18:00 local time (the
  scheduler's rules), otherwise refused with the next good time; test calls to your own phone are exempt
- **Done when:** a demo account can't send email or dial, hits the rehearsal limit on the 6th try, and a live-mode
  phone call outside the contact's hours is refused with the next allowed time

## Card 5.8: Landing page + first-run guide (45 min)
- [ ] Landing page in EN / 中文: what Bridge does in three steps (find → email → call and learn), a short animated
  picture of the learning web, the AI-disclosure promise, **Try demo** and **Sign in**
- [ ] A 4-step guided tour on first visit (skippable, remembered): Today's briefing → the learning moment in the
  Playbook (glows) → a contact's emails and calls → "Rehearse with AI buyer" to watch a call live
- [ ] Friendly empty states everywhere for a fresh real account (no profile yet → Settings first, then Discover)
- **Done when:** a first-time visitor gets from the landing page to seeing a lesson glow in under 30 seconds, in
  either language

## Card 5.9: Agent and safety polish (40 min)
- [ ] No filler before tools: the agent calls `note`, `check_times` and `book_meeting` silently, and only speaks
  results (tested with the bridge check: no "let me organise this" lines)
- [ ] Browser calls that never connect are marked `failed` ("never connected") after 2 minutes, so the Calls page has
  no stuck "queued" rows
- [ ] Drafts with `[confirm …]` placeholders: highlighted in the editor, and **Approve & send** is blocked until they
  are filled in (the backend refuses too)
- [ ] The call plan gets the contact's local date and time, so the agent never comments on the day unless asked
- **Done when:** a rehearsal transcript has no filler lines before tools, a stuck browser call turns `failed`, and a
  follow-up draft with a placeholder can't be sent until it's edited

## Card 5.10: Phase 5 smoke test + commit (30 min)
Using a fresh **Try demo** account and our own clean demo user:
- [ ] Try demo loads in under 3 seconds with Today, the graph (one connected web), contacts, calls and a learning
  moment; the tour runs; switching to 中文 changes every page
- [ ] Today's counts match the data; the Chinese briefing matches the counts; **Send it now** records the email
- [ ] The demo account can't send or dial, and stops at the rehearsal limit
- [ ] Our own account: a new rehearsal records `used_in` links and "applied here" quotes, and the Japan lesson's
  timeline shows taught → used
- [ ] Commit "Phase 5: owner side + demo"
- **Done when:** every step passes
