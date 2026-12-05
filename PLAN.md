# Build plan: Zhihu Hackathon S3, Track 3 (AI x Going Global)

**Deadline:** Mon Dec 7, 10:00 Beijing = **Sun Dec 6, 9:00 pm Eastern** (6:00 pm Pacific).
**Started:** Sat Dec 5, ~3:00 pm Eastern.

**Product:** a worldwide AI agent for a Chinese business going global. It finds overseas
people you never knew, emails them first, books a call across time zones, calls them in
their language, and **learns from every call**. Each lesson is stored in a "playbook"
that you can see as an Obsidian-style web.

**Starting point:** code from our Vibecon project "Booked" (built on Emergent). We disclose
it as prior work, and all Emergent services are removed.

Every phase ends with something that works, plus a commit (that's our dev log).

---

## Phase 0: Clean slate (Sat 3–4:30 pm)
- Remove Emergent: Google login, storage, email proxy, LLM key, Stripe, Jev, `.emergent/`, the mobile app.
- Run MongoDB locally (Docker). Add a "Try demo" guest login.
- Backend + frontend both start; health check passes.
- **Done when:** the app opens on localhost with zero Emergent code.

## Phase 1: Playbook memory + graph, the moat (Sat 4:30–9 pm)
- Data: dots (country, company, contact, call/email, lesson) + links between them.
- Lesson writer: after each interaction, OpenAI writes rules ("fix next time") and wins
  ("keep doing"), plus the mood, filed under person / company / country / everyone.
- No duplicates: similar lessons get stronger; contradicted ones get weaker.
- Retrieval: before a contact, pull lessons by following links and by meaning search (OpenAI embeddings).
- Country starter notes seeded from Zhihu exporter posts (Zhihu search + Zhida).
- Graph page: clickable web, colors by type and mood, filters, grows live.
- Export as markdown with [[links]], so it opens in Obsidian.
- **Done when:** a fake call transcript creates lessons, and they show up in the graph and in the next briefing.

## Phase 2: Discovery, "people you never knew" (Sat 9 pm–midnight)
- Goal in plain words → OpenAI web search + Zhihu web search → candidate companies and people.
- "Why they match" for each one, plus the Chinese founder's lens (Zhihu search + Zhida).
- Public contact info (sales@, info@, phone) scraped from company websites.
- **Done when:** typing "LED distributors in Spain" returns ranked matches with reasons.

## Phase 3: Outreach + scheduling (Sun 8–11 am)
- Draft the first email in the contact's language; the owner approves each one before it sends (Resend).
- Replies come back to the Resend inbox → sorted (interested / wants a call / stop / question).
- Time-zone scheduler: overlap of owner's and contact's hours → 3 slots → calendar invite (.ics).
- **Done when:** an email to yourself, a reply of "Tuesday works", and a calendar invite in your inbox.

## Phase 4: The AI call (Sun 11 am–3 pm)
- Twilio call → audio streamed through our server → OpenAI Realtime voice, in the contact's language.
- The briefing gets the playbook lessons for that person, company and country.
- Says "I'm an AI assistant" at the start of every call.
- Browser "talk now" link option (no phone cost).
- After the call: transcript → lessons → graph grows. **This closes the learning loop.**
- **Done when:** the AI calls your phone, and a second call visibly uses a lesson from the first.

## Phase 5: Owner side + demo polish (Sun 3–5 pm)
- Daily briefing in Chinese; UI in English + Chinese.
- Demo data for "Try demo": countries, contacts, past calls, so judges see the "it learned" moment in 30 seconds.

## Phase 6: Deploy + submit (Sun 5–8 pm, 8–9 pm buffer)
- Tencent Cloud Lighthouse (Singapore) + domain + free HTTPS.
- Resend domain verified; Zhihu login; test that it opens from mainland China.
- Product description document in Chinese (+ English), a demo video, and disclosure of the Booked prior work.
- **Submit before 9 pm Eastern.**

---

## Things for you to do in parallel
- [ ] Sign up for Tencent Cloud International now (the ID check can be slow).
- [ ] Buy a domain (Namecheap / Porkbun, not .cn).
- [ ] When the passport is approved: create the team, then claim the $800 Kanshan Workbench credit.
