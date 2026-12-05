# Phase 4: The AI call (cards)

**Goal:** Bridge makes the call itself, in the contact's language, and **every call teaches the playbook**.
1. Before dialing, Bridge builds the call plan from the **briefing**: the lessons for this person,
   company and country, plus what the emails already said.
2. It talks through **OpenAI Realtime voice**, either:
   - over a **real phone call** (Twilio), or
   - in a **browser call** (a "talk now" link, with no phone cost; the way judges in China can try it).
3. It opens with **"I'm an AI assistant calling for …"** and can check times and book the meeting during the call.
4. After hanging up, the transcript goes through the **learning loop**: new lessons, stronger lessons,
   and the web grows. The next call to someone in that country uses them.
5. **Rehearsal:** an AI buyer (for example, a cautious Japanese purchasing manager) can play the other
   side, so the agent can practise and the whole loop can be tested without a human.

**Time budget:** about 6.5 hours (Sat ~5:15–11:45 pm Eastern; Phase 4 was planned for Sunday 11 am, so we're well ahead).

**Tested with our keys (Dec 5):**
| Piece | Result |
|---|---|
| `gpt-realtime-2.1` over WebSocket | Accepts phone audio directly (`audio/pcmu`, Twilio's 8 kHz μ-law) and live transcription (`gpt-live-transcribe`). First audio after **1.6 s**. Said the exact Spanish line it was given. |
| `gpt-realtime-mini` | Faster (0.6 s) but added its own lines. Kept as a fallback. |
| Events we rely on | `session.updated`, `response.output_audio.delta`, `response.output_audio_transcript.done`, `conversation.item.input_audio_transcription.completed`, `input_audio_buffer.speech_started` (to stop talking when interrupted), function calls |
| SSL | python.org's Python needs an explicit `certifi` context for WebSockets (`ssl.create_default_context(cafile=certifi.where())`) |
| Twilio | Account **Full**, number **+1 510 373 7662** with voice |
| Public URL for Twilio | `cloudflared` is installed, so a quick tunnel needs no account |

**Rules we keep:**
- **Test mode covers calls too.** Phone calls dial **your own phone** (`CALL_TEST_TO`), never the real contact. Browser calls are always safe.
- A real phone call to a contact is only allowed once they've agreed: a reply asking for a call, a proposed time, or a meeting.
- The first sentence of every call says it's an AI assistant and that the call is transcribed (EU AI Act, US rules on AI voice calls).
- Lessons learned from **rehearsals** are marked "from practice" so they never pass as real buyer experience.

**You need to do (2 minutes):**
- [ ] Put your own mobile number (with country code, e.g. `+1415…`) in `backend/.env` as `CALL_TEST_TO`. It's only used for test calls to you.

---

## Card 4.1: Call records + settings (25 min)
- [ ] Table `calls`:
  - `id`, `owner_id`, `contact_id`, `channel` (phone / browser / rehearsal), `status` (queued / ringing / in_progress / completed / failed / no_answer)
  - `language`, `voice`, `model`, `twilio_sid`, `started_at`, `ended_at`, `duration_s`
  - `transcript` (JSON list: who, text, time), `summary`, `summary_zh`, `outcome`
  - `briefing_lesson_ids`, `learned` (JSON), `meeting_id`, `error`
- [ ] Settings:

  | Setting | Default |
  |---|---|
  | `PUBLIC_BASE_URL` (the tunnel or server URL Twilio calls back to) | — |
  | `CALL_MODEL` | `gpt-realtime-2.1` |
  | `CALL_VOICE` | `marin` |
  | `CALL_TEST_TO` | — |
  | `CALL_MAX_MINUTES` | 10 |

  Test mode for calls follows `OUTREACH_TEST_MODE`.
- [ ] `backend/calls/rules.py`, `may_call(contact)`: browser and rehearsal always; phone only with consent (above) and never to the do-not-contact list; in test mode always `CALL_TEST_TO`
- **Done when:** the table exists, and `may_call` gives the right answer for: a booked contact, a cold contact, a blocked contact, and test mode

## Card 4.2: The call brain (40 min)
- [ ] `backend/calls/brain.py`, `call_plan(contact)` gives the instructions for the voice model:
  - **who and why:** profile facts only, the contact, the company, what discovery found, and what the emails said (the last reply, the meeting time)
  - **language:** the country's language (and switch if they do)
  - **first sentence:** "Hi, this is Bridge, an AI assistant calling for {sender} at {company}. This call is transcribed. Is now a good time?", in their language
  - **playbook:** the briefing lessons as short do/avoid bullets, closest first
  - **style:** short turns, one question at a time, never invent prices, certificates or customers, and say "I'll confirm by email" when unsure
  - **goal + ending:** agree a next step (samples, a quote, a follow-up with their team), then close politely
- [ ] Tools the voice model can call:

  | Tool | Purpose |
  |---|---|
  | `check_times()` | the Phase 3 slots |
  | `book_meeting(start, minutes)` | creates a **pending** meeting; the invite still needs the owner's approval |
  | `note(fact)` | e.g. "they buy 2,000 units/quarter" |
  | `end_call(outcome)` | hang up |
- [ ] Records which lessons went into the plan
- **Done when:** the plan for a Japanese contact is in Japanese with the AI disclosure and the Japan lessons; the Spanish one in Spanish with the Spain lessons; and no invented facts

## Card 4.3: The realtime voice bridge (60 min)
- [ ] `backend/calls/realtime.py`, `CallBridge` connects one audio side to OpenAI Realtime:
  - **phone side** (Twilio μ-law 8 kHz) or **browser side** (PCM16 24 kHz)
  - `session.update`: plan, voice, audio formats, server VAD, transcription, tools
  - the agent speaks first (the disclosure line)
  - **interruptions:** when the person starts talking, stop playback (Twilio `clear` / browser flush) and truncate the agent's turn
  - runs tool calls and returns their results
  - collects the transcript of both sides with timestamps
  - enforces `CALL_MAX_MINUTES`; closes cleanly on hang-up, error or `end_call`
- [ ] SSL through `certifi`; one OpenAI session per call
- **Done when:** a test feeds pre-recorded buyer audio (made with OpenAI text-to-speech) into the bridge: the agent answers in that language, and the transcript has both sides

## Card 4.4: Phone calls through Twilio (45 min)
- [ ] `POST /api/calls {contact_id, channel: "phone"}`:
  - checks `may_call`
  - creates the Twilio call: `to` is your phone in test mode, `from` is our number
  - uses TwiML `<Connect><Stream url="wss://PUBLIC_BASE_URL/api/calls/twilio/stream?call=<id>&t=<token>"/>`
  - sets `statusCallback`
- [ ] The WebSocket `/api/calls/twilio/stream`:
  - accepts only the per-call token
  - handles Twilio's `start` / `media` / `mark` / `stop` events
  - runs the bridge
- [ ] The status callback route: checks Twilio's signature, then updates status, duration, or "no answer"
- [ ] `scripts/tunnel.sh` starts a `cloudflared` quick tunnel to the backend and prints the URL to put in `PUBLIC_BASE_URL`
- **Done when:** in test mode, Bridge **calls your phone**, opens with the AI disclosure in the contact's language, you can talk with it, and hanging up saves the transcript

## Card 4.5: Browser calls ("talk now") (50 min)
- [ ] The WebSocket `/api/calls/browser/stream?call=<id>` (signed-in owner only) carries PCM16 24 kHz audio both ways, with no outside requests (works from China)
- [ ] Frontend: microphone capture through an AudioWorklet (16-bit PCM at 24 kHz), smooth playback queue, playback stops instantly when you start talking, mute and end buttons
- [ ] **Practice mode:** you play the buyer (any language) and the agent calls as it would for real
- **Done when:** in Chrome on localhost, you can have a natural Spanish or Japanese conversation with the agent, including interrupting it

## Card 4.6: Rehearsal: an AI buyer on the other end (40 min)
- [ ] `backend/calls/rehearsal.py`: a second Realtime session plays a buyer persona, with the two sessions' audio piped into each other
- [ ] Personas, from the country notes:
  - Japan: cautious, team decides
  - Spain: warm, design first
  - UAE: relationship first
  - Brazil: price and samples
- [ ] Ends after N turns or `end_call`; a full transcript; lessons marked `source: practice`
- [ ] `POST /api/calls/rehearse {contact_id, persona}`
- **Done when:** a Japan rehearsal runs on its own for 1–2 minutes with a readable transcript in Japanese and English

## Card 4.7: After the call: summary + learning (35 min)
- [ ] When a call ends:
  - a summary (EN + ZH), the outcome (meeting booked, samples requested, quote requested, not interested, no answer), and the notes taken
  - the transcript goes through `learn_from` (channel `call`), so lessons are created or strengthened and the interaction node is linked to the contact
  - a suggested follow-up email in their language (a Phase 3 draft for approval)
- [ ] Meetings booked during the call show as pending, with Approve & send invite
- **Done when:** after a rehearsal or test call, the call shows its summary, the lessons it taught, and a follow-up draft

## Card 4.8: Calls screens (60 min)
- [ ] The contact panel gets **Call in browser**, **Call my phone (test)** and **Rehearse with AI buyer**, plus each call in the thread
- [ ] Live call screen:
  - status and a timer
  - the **live transcript** of both sides, each line with an English / 中文 translation (fast model)
  - "**Lessons this call is using**" (a link that makes them glow in the Playbook)
  - mute and end buttons
- [ ] The Calls page (replaces the placeholder): every call with contact, channel, duration, outcome, lessons used / learned; click one to read the transcript
- **Done when:** in the browser: a rehearsal, then a browser call, both show live transcripts and end with summaries and lessons

## Card 4.9: Phase 4 smoke test + commit (30 min)
Using a clean demo user, test mode on:
- [ ] Seed Japan and save two Japanese contacts
- [ ] **Call 1:** a rehearsal with the cautious Japanese buyer; it teaches or strengthens a Japan lesson
- [ ] **Call 2,** to the other Japanese contact: its plan includes that lesson, and the transcript shows the agent applying it (e.g. offering a follow-up with their team instead of pushing)
- [ ] A test phone call to your phone (with you): disclosure, a short conversation, the transcript saved
- [ ] Commit "Phase 4: the AI call"
- **Done when:** every step passes (the phone step needs you, `CALL_TEST_TO`, and the tunnel)
