# Phase 3: Outreach + scheduling (cards)

**Goal:** turn a saved match into a real conversation, with the owner in control:
1. Bridge **drafts the first email in the contact's language** (Spanish for Spain, Japanese for Japan…),
   using what discovery found and what the playbook already knows. The owner sees it with an English and
   Chinese translation, edits it if they want, and **approves every email before it sends**.
2. **Replies come back** into the app. Bridge reads each one (interested? wants a call? a time? stop?),
   and **learns from it**: every reply becomes a conversation in the playbook, with lessons and a mood.
3. When they want to talk, Bridge **proposes times that work in both time zones** and sends a
   **calendar invite** once they pick one.

**Time budget:** about 5.5 hours (Sat ~4:45–10:15 pm Eastern; Phase 3 was planned for Sunday morning, so we're well ahead).

**What we know about Resend (our email service):**
| Topic | Detail |
|---|---|
| Sending | Our key works. Without our own domain yet, Resend only delivers to **the address the Resend account signed up with**, from `onboarding@resend.dev`. Phase 6 adds a domain. |
| Receiving | Replies to any address at the account's `<id>.resend.app` subdomain are received. We list them with `GET /emails/receiving` and read each with the retrieve endpoint. |
| Local testing | Webhooks need a public URL, so Bridge **checks for new replies every 30 seconds** (plus a "Check replies" button). The webhook route is added for production. |

**Safety rules (built in, not optional):**
- **Test mode is on by default.** Every email goes to the owner's own test inbox (the Resend signup address), never to the real company. The subject shows who it *would* have gone to: `[TEST → ventas@gascon.es] …`. Turning test mode off is a Phase 6 decision, made by the owner.
- **Nothing sends without the owner's approval click.** One first email per contact, and at most 20 emails a day.
- Every first email says **where we found their address** (the source page) and how to **opt out**. A "stop" reply puts them on a do-not-contact list that blocks any further email.
- Role addresses (sales@, info@) are preferred; data-protection inboxes (lopd@, rgpd@) are never used.

**You need to do (5 minutes):**
- [ ] In Resend: **Emails → Receiving**, copy your receiving address domain (ends in `.resend.app`) into `backend/.env` as `RESEND_INBOUND_DOMAIN`.
- [ ] Put your Resend signup email in `backend/.env` as `OUTREACH_TEST_TO` (the test inbox).

---

## Card 3.1: Outreach settings, tables and safety (30 min)
- [ ] Profile gets `timezone` (default `Asia/Shanghai`), `work_start` / `work_end` (default 9:00–21:00, since export teams often take evening calls), `sender_name` (e.g. "Li Wei, Shenzhen Brightway Lighting"); editable in Settings
- [ ] Settings: `OUTREACH_TEST_MODE` (default true), `OUTREACH_TEST_TO`, `RESEND_INBOUND_DOMAIN`, `OUTREACH_DAILY_LIMIT` (default 20); `settings.require` names what's missing
- [ ] Table `messages`: `id`, `owner_id`, `contact_id`, `direction` (out / in), `status` (draft / sent / failed / received), `language`, `subject`, `body`, `body_en`, `body_zh`, `to_email`, `real_to_email`, `reply_token`, `provider_id`, `in_reply_to`, `classification` (JSON), `lesson_ids` (JSON), `created_at`, `sent_at`
- [ ] Table `do_not_contact`: `owner_id`, `email`, `reason`, `created_at`
- [ ] Country → time zone + language + weekend table (Spain: Europe/Madrid, Spanish, Sat–Sun; UAE: Asia/Dubai, English, Sat–Sun; Japan: Asia/Tokyo, Japanese; Brazil: America/Sao_Paulo, Portuguese; plus about 20 more)
- **Done when:** the server starts, the tables exist, and Settings saves the time zone and hours

## Card 3.2: The email writer (45 min)
- [ ] `backend/outreach/write.py`, `draft_first_email(contact)` uses:
  - the profile
  - discovery data (fit reasons, talking point, website, the email's source page)
  - the contact's **briefing lessons** (e.g. Spain: open by getting to know them; attach certificates)
- [ ] Output: `subject` + `body` in the contact's language, plus English and Chinese translations of both
- [ ] Rules:
  - under 150 words, one specific reference to their business, one clear ask (a short call)
  - sign-off with `sender_name`
  - a footer saying where we found their address and "reply 'no' / 'stop' and we won't write again", in their language
- [ ] Records which lessons were used (so the web can light them up)
- **Done when:** drafts for the saved Spain and UAE matches read naturally in Spanish and English, follow the Spain lessons, and include the source + opt-out footer

## Card 3.3: Approve and send (40 min)
- [ ] `backend/outreach/send.py` + routes:
  - `POST /api/outreach/drafts {contact_id}` → draft message
  - `PUT /api/outreach/messages/{id}` → edit a draft
  - `POST /api/outreach/messages/{id}/send` → the owner's approval
- [ ] Sending through Resend:
  - **test mode** reroutes to `OUTREACH_TEST_TO` with the `[TEST → real address]` subject
  - `Reply-To: reply+<token>@<RESEND_INBOUND_DOMAIN>`, so replies match the thread
  - stores the Resend id
- [ ] Refuses to send:
  - to the do-not-contact list
  - a second first-email to the same contact
  - past the daily limit
  - with no address
- **Done when:** approving the Spain draft puts a Spanish email in your test inbox (Resend shows it delivered), with the reply-to set

## Card 3.4: Receiving replies (40 min)
- [ ] `backend/outreach/inbox.py`: a background loop every 30 s (and `POST /api/outreach/check`) lists Resend received emails, fetches new ones, and matches each to its thread:
  - by the `reply+<token>` address first
  - then by `In-Reply-To`
  - then by sender address
- [ ] Stores inbound messages once (dedupe by Resend id), keeping only the new text (quoted history removed)
- [ ] `POST /api/outreach/dev/simulate-reply {message_id, text}` (test mode only) feeds a reply through the same path, so it can be tested without a second inbox
- **Done when:** replying to the test email from your inbox shows up as an inbound message on the right thread within a minute

## Card 3.5: Understanding replies + learning from them (40 min)
- [ ] `backend/outreach/understand.py` classifies each reply:
  - **intent:** interested / wants_call / proposes_time / question / not_now / stop / out_of_office / other
  - **proposed times** (with their time zone), language, one-line summary, and the mood
- [ ] `stop` → do-not-contact, no more emails; `out_of_office` → nothing learned
- [ ] Every real reply runs the **playbook learning** (`learn_from` with `channel="email"`), so emails teach lessons exactly like calls do
- [ ] A **suggested reply** in their language (with English and Chinese), ready for the owner to approve
- **Done when:** sample replies in Spanish ("Me interesa, ¿podemos hablar el martes por la tarde?"), English ("Not now, maybe Q2") and "no gracias" are classified correctly, the first two add lessons, and the stop blocks sending

## Card 3.6: Time-zone scheduler + calendar invite (45 min)
- [ ] `backend/outreach/schedule.py`, `propose_slots(owner, contact, n=3)`:
  - the next 7 days where the owner's hours and the contact's business hours (9:00–18:00 local, their weekend skipped) overlap
  - follows country lessons when present (e.g. "avoid Friday calls" for the UAE, "10:00–13:00" for Spain)
  - each slot shown in **both time zones**
- [ ] A reply that picks a slot or names a time → `book(...)`:
  - a meetings table row (UTC start/end, status)
  - a `.ics` invite (`METHOD:REQUEST`, UTC times, organizer + attendee, stable UID) emailed to the contact (test mode → your inbox) and to the owner
- **Done when:** for Spain the slots are 30-minute times inside 9–18 Madrid and 9–21 Shanghai, and booking "Tuesday 17:00 Madrid" sends an invite that opens in Gmail/Apple Calendar at the right times

## Card 3.7: Outreach screens (75 min)
- [ ] Contacts page: click a contact → a side panel with the **thread**: sent and received emails as bubbles, each with English / 中文 tabs, plus reply intent chips
- [ ] **Write first email** → the draft editor: their language on the left, the translation on the right
  - editable subject and body
  - a clear **Test mode: goes to your inbox** badge
  - **Approve & send**
- [ ] For a reply: the suggested reply editor plus **3 time slots** (both time zones) to include, then **Approve & send**
- [ ] A booked meeting card: time in both zones, "Invite sent"
- [ ] **Check replies** button and a last-checked time; new replies show a dot in the Contacts list
- [ ] New lessons from a reply glow in the Playbook
- **Done when:** in the browser: write → approve → (simulated) reply → suggested reply with slots → booked meeting, all on one contact

## Card 3.8: Phase 3 smoke test + commit (25 min)
Using a clean demo user, test mode on:
- [ ] Save a Spain match (cached discovery), draft the Spanish email (checking the lessons and footer), approve it: it's delivered to the test inbox
- [ ] Simulate the reply "Me interesa. ¿El martes a las 17:00?": classified as proposes_time, lessons added to the playbook, a suggested reply with slots, booking sends the `.ics` invite
- [ ] Simulate "no gracias" on a second contact → do-not-contact, and sending to them is refused
- [ ] Optional, with you: reply for real from your inbox and see it arrive
- [ ] Commit "Phase 3: outreach + scheduling"
- **Done when:** every step passes
