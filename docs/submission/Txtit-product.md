# Txtit 出海

**An AI sales agent for Chinese exporters that finds overseas buyers, speaks their language, and learns from every conversation.**

Zhihu Hackathon S3 · 湾区共创季 · Track 3: AI × Going Global
Live demo: **https://txtit.up.railway.app**. Press **Try demo**: no sign-up, about 30 seconds.

---

## 1. The problem

China has millions of small manufacturers with good products and no overseas sales team. Selling abroad, they hit the same four walls:

- **Finding buyers.** Trade shows are expensive and directories are out of date. The right distributor in Osaka or Madrid is invisible from Shenzhen.
- **Language.** A first email in English to a Japanese buyer, or a call in Mandarin to a Spanish one, usually ends the conversation.
- **Time zones.** When it's 10:00 in Madrid it's 17:00 in Shenzhen; Dubai and Tokyo each sit somewhere else. Booking one call takes days of back-and-forth.
- **No memory.** Every lesson ("Japanese buyers need the PSE mark", "never push for a decision on the first call") lives in one person's head and leaves with them.

## 2. Who it's for

The owner or the one-person export team of a Chinese SME (5–200 people) that makes something real, such as lighting, hardware, furniture or parts, and wants its first or next market abroad. They read Chinese first, may not speak the buyer's language, and don't have time to cold-call across eight time zones.

## 3. What Txtit does

**Find → Email → Book → Call → Learn.** The owner approves every step that reaches a real person.

| Step | What happens |
|---|---|
| **Find** | The owner types a goal in plain words ("LED distributors in Spain for small hotels"). Txtit researches real companies, explains *why each one matches*, finds the public business contact (sales@, info@, switchboard) and adds the **Chinese founder's lens**: what exporters on Zhihu say about selling this product in this country. |
| **Email** | Txtit drafts the first email **in the buyer's language** (Japanese, Spanish, Arabic, English…) with a Chinese and English translation beside it. The owner edits and approves, and nothing sends without that click. Replies come back into the same thread, translated, and are sorted: interested / wants a call / question / not interested. |
| **Book** | When a buyer agrees to talk, Txtit finds times that fall in both working days, proposes slots in the buyer's local time ("Tuesday 10:00 Madrid = 17:00 Shenzhen") and sends a calendar invite (.ics). |
| **Call** | The voice agent calls in the buyer's language. **Its first sentence says it is an AI assistant calling on the owner's behalf, and that the call is transcribed.** It is briefed with everything the playbook knows about this person, company and country. It only states facts from the owner's company profile; anything else becomes "Li Wei will confirm by email". It can book a meeting during the call. |
| **Learn** | After every call or reply, Txtit writes **lessons**: rules to fix next time and wins to keep doing. Each lesson is filed under the person, the company, the country or everyone. Similar lessons get stronger, contradicted ones get weaker. The next call is briefed with them, and Txtit checks afterwards whether the agent actually applied them. |

The owner starts each day on **Today**, a briefing in Chinese (and English): what needs them, today's meetings in both time zones, what happened since yesterday, and what Txtit learned. The same briefing can arrive by email every morning.

## 4. The learning loop, with a real example

This is from the demo data, which came from real runs of the product (AI-played buyers in practice calls; nothing is hand-written).

**Taught.** In a practice call with **葛西 真一 of Hokkaido Sasaki Shokai (株式会社北海道佐々木商会)**, the buyer said he only had a moment, could not decide alone, and asked for the catalogue, test reports and **the product's PSE mark status** (Japan's electrical-safety mark) by email so his team could review internally. After the call Txtit wrote a **country lesson for Japan**:

> Offer Japanese lighting buyers the catalogue, test reports, and confirmation of PSE marking status where applicable in one email so they can review the materials internally before discussing next steps.
> 面向日本照明买家，把产品目录、检测报告和适用时的 PSE 标志状态说明放在同一封邮件里，方便对方先内部审核，再谈下一步。

**Applied.** On the next Japanese call, with **中村亮佑 of Nakamura Corporation (株式会社ナカムラ・コーポレーション)**, a different buyer at a different company, the agent closed with:

> 次のステップとして、カタログや仕様書、試験報告書と日本向けのPSEマークの取得状況の確認を、社内でご検討いただけるようメールでお送りします。
> *"As a next step, I'll email you the catalog, specifications, test reports, and information on the status of obtaining the PSE mark for Japan so you can review them internally."*

Txtit's check after the call: *"Txtit offered to email the catalog, test reports, and PSE marking status together for internal review."* The lesson's strength went up, and in the playbook web the lesson now links the two calls (taught → used).

The same story happens across countries. A lesson from an email with **Truelux Electrical Fittings Trading (Dubai)** ("offer two specific time slots in the buyer's local time when they agree to a call but leave the timing open") was applied on the next call: *"would Monday at 13:00 Dubai time work, or Tuesday at 13:00?"*

**Why this matters:** a normal AI caller starts every call from zero. Txtit gets better with every conversation, country by country, and the owner can see exactly what it learned, from whom, and where it was used.

## 5. The 30-second judge path

1. Open **https://txtit.up.railway.app** and press **Try demo**. You get your own private copy of a demo exporter (Shenzhen Brightway Lighting) with buyers in Japan, Spain and the UAE.
2. A **4-step tour** starts by itself:
   1. **Today**, the morning briefing (switch 中文 / EN at the bottom left).
   2. **It learned, then used it**: the Japan lesson above, glowing in the playbook web.
   3. **One thread per buyer**: emails in their language with translations, replies, the meeting and the calls.
   4. **Watch it call**: press **Rehearse with AI buyer** on a contact to watch the agent call an AI-played buyer live, then see the summary and what it learned.
3. Optional: **Talk to it yourself.** Press **Call in browser** on a contact and play the buyer with your microphone.

Demo visitors never reach real people: emails go to a placeholder inbox, phone calls are off, and there are daily limits (below).

## 6. How Txtit uses Zhihu

Zhihu is where Chinese founders write down what actually happened when they sold abroad. Txtit uses it in three places:

- **Country starter notes.** When a new country appears, Txtit asks **Zhida (知乎直答)** what to watch when selling there and searches **Zhihu** for exporters' posts on the same topic. It turns both into 3–5 country lessons, each keeping its Chinese line and links to the Zhihu posts behind it. So the agent knows something useful *before its first call*. When a later call teaches the same thing, the lesson is strengthened ("Zhihu confirmed it").
- **The Chinese founder's lens in Discover.** Next to each search, Txtit shows what Chinese exporters say about selling *this product* in *this country* (Zhihu search, Zhihu web search and Zhida), with the original posts linked.
- **In the playbook web,** Zhihu-sourced lessons are marked with their source and link, so the owner can read the original post.

Zhihu answers are cached (Zhida allows 100 calls a day), so the demo stays fast. Sign in with Zhihu (OAuth) needs approval from the Zhihu Open Platform, so it isn't in this version.

## 7. Architecture

![Architecture](architecture.svg)

- **Hosted on Railway in Singapore**, three services on one private network: the web front (Caddy serving the app; Railway's edge does HTTPS), the FastAPI backend, and PostgreSQL with pgvector on its own volume. The same images also run as one Docker Compose stack on any server.
- **Mainland-China friendly:** the browser only talks to our domain. No Google fonts, no outside CDN, no third-party scripts (checked automatically: `scripts/check_no_external.sh`). First load is about 0.5 MB.
- **Playbook** = a graph in Postgres: nodes (you, countries, companies, contacts, calls, emails, lessons) and typed links (`about`, `taught`, `used_in`…), plus embeddings for "find lessons like this". It exports to Markdown with [[links]] and opens in Obsidian.
- **Calls:** Twilio streams phone audio to our server, which relays it to a realtime voice model. Browser calls use the same agent over a secure WebSocket. Afterwards the transcript is summarised, lessons are written and merged, and applied lessons are checked.
- Frontend: React + Tailwind, fully bilingual (about 640 translated strings, checked by a script).

## 8. Safety and compliance

| Rule | How it's enforced |
|---|---|
| **AI disclosure** | The first sentence of every call says it's an AI assistant calling for the owner, and that the call is transcribed. Checked in tests. |
| **Consent before phoning** | Outside test mode, Txtit only phones a buyer who asked for a call, proposed a time, or has a meeting booked. A cold contact is never phoned. |
| **Working hours only** | Live calls only on the buyer's weekdays, 09:00–18:00 *their* time; otherwise Txtit says the next good time. |
| **Do-not-contact list** | A "no thanks" reply (e.g. *"No gracias, ya trabajamos con un proveedor"*) puts the address on the list, and Txtit never emails or calls it again. |
| **Approval before anything is sent** | Every email and invite waits for the owner's click. A draft that still has a `[confirm …]` placeholder can't be sent. |
| **No invented facts** | The agent only states what's in the owner's company profile; prices, lead times and certificates it doesn't know become follow-ups for the owner. |
| **Test mode** (default on) | Emails go to the owner's own inbox and calls ring the owner's own phone, so we could build the whole product without contacting real companies. |
| **Demo limits** | Each demo visitor gets a private copy that's deleted after 24 hours, up to 3 searches, 5 practice calls and 15 minutes of browser calls a day, no real emails or phone calls, and a shared daily AI budget with a friendly "come back tomorrow". |
| **Data stays with us** | Our own database on a private network; API keys never reach the browser; secure cookies, strict security headers. |

## 9. Cost per buyer (estimate)

Estimated with the same conservative price table Txtit uses to cap demo spending (`backend/guard.py`). These are estimates, not invoices.

| Step | What it uses | Est. cost |
|---|---|---|
| Find | 1 search = 3 web searches + reasoning, returns about 10–12 buyers | ~$0.25 per search, so **~$0.02–0.03 per buyer** |
| Email + translations | One draft in their language + Chinese/English | **~$0.04** |
| Sending + reply sorting | Resend email; a small model sorts the reply | **< $0.01** |
| A 5-minute call | Realtime voice (~$0.30/min) + phone minutes (country dependent) + after-call summary and lessons | **~$1.60–2.50** |
| **One buyer, found → emailed → called** | | **≈ $2–3** |

For comparison, one trade-show booth costs thousands of dollars, and one overseas sales hire costs thousands per month. Measured in our own runs: a typical practice call lasts about 1.5 minutes with 8 lines.

## 10. Business model

- **Free:** Try demo, plus a few searches and practice calls on your own company.
- **Subscription for exporters** (target ¥399–999/month by size): unlimited discovery and email drafting, a monthly pool of call minutes, the daily briefing, and the playbook.
- **Usage beyond the pool:** call minutes passed through at cost plus a margin.
- **Later:** team seats, and playbooks per industry ("Lighting → Japan") built from anonymised lessons, so new users start with what the community already learned (opt-in only).
- **Channels:** export-oriented communities (including Zhihu), industrial-cluster associations (Shenzhen lighting, Foshan furniture, Yiwu goods), and cross-border trade service providers.

## 11. Roadmap

- **WhatsApp and LINE** (how buyers in the Middle East, Latin America, Japan and Thailand actually reply)
- **CRM sync** (HubSpot, Salesforce, Feishu/Lark tables)
- **More languages and markets**: Southeast Asia (Vietnamese, Thai, Bahasa), Latin America (Portuguese), Germany
- **Follow-ups that write themselves:** send the promised catalogue and certificates after a call, with owner approval
- **Sign in with Zhihu** and sharing selected lessons back to the Zhihu community

## 12. Team

Team Abhi Jandyala. Built by **abhijandyala** (product, design and engineering).

## 13. Prior work (disclosure)

This repository starts from **Booked**, our project from **Vibecon SF 2026** (https://github.com/abhijandyala/Vibecon2026-win). Booked was an AI phone receptionist for small US home-service businesses, built on the Emergent platform. Only its sign-up and onboarding flow was finished.

- **Reused:** the general project skeleton (FastAPI backend, React + Tailwind + shadcn/ui frontend), session handling, input-validation helpers and some UI components. On Dec 6 the landing page was redone in the layout of Booked's own site (docs-build.emergent.host), with Txtit's content; its customer quote is labelled as Booked's.
- **Removed:** every Emergent service (login, storage, email, AI key, Stripe proxy), the Jev classifier, Booked's onboarding and payments, MongoDB.
- **New in this hackathon:** everything Txtit is: the learning playbook and its graph, Zhihu country seeding and the founder's lens, buyer discovery, multilingual outreach with approval, reply understanding, time-zone scheduling and invites, the realtime voice agent (phone and browser), practice calls with AI buyers, the daily briefing, the bilingual interface, the instant demo, safety limits and deployment.

The first commit, `Baseline: imported from Vibecon project Booked`, is the untouched copy, so every change after it is visible in the git history. Booked's original product documents are kept in `docs/prior-work/booked/`.

## 14. How we built it

- **AI-assisted development.** We planned the work as 7 phases of small cards, each with a checklist and a "done when" test. An AI coding assistant (Claude Code) implemented each card, ran its check, and wrote one timestamped line in the dev log. We reviewed every card, ran the checks and made the product decisions.
- **Proof of work:** `DEVLOG.md` (a timestamped line per card), the git history (every phase is a commit, starting from the disclosed baseline), and the phase plans in `docs/phase-0.md` … `docs/phase-7.md`.
- **Tested against reality:** every phase ends with a smoke test against the real APIs. For example, Phase 4's test checks that a lesson taught on one Japanese call is applied on the next, judged by a separate AI.
- **Phase 7: test everything.** 1,755 test cases across every feature, both languages, five screen sizes, outages, security and load; 46 bugs found and fixed (all but two cosmetic ones). Full report: `docs/qa/report.md`.
- **Checked on the live site:** a real phone call to the owner's mobile (it opened with the AI disclosure and switched to English when asked) and a real email round trip (the owner's reply was understood and the calendar invite came back). From 15 test points in 11 mainland-China cities on China Telecom, China Mobile and China Unicom, the site loads in about 1 second.
- Built Dec 5–7, 2026, in about 30 hours.

---

## Screenshots

| | |
|---|---|
| ![Today in Chinese](screenshots/today-zh.png) **Today (中文)**: the morning briefing | ![Learning moment](screenshots/learning-moment.png) **It learned, then used it** |
| ![Playbook web](screenshots/playbook.png) **The playbook web**: countries, companies, contacts and lessons | ![Live call](screenshots/live-call.png) **A live call**, transcript as it happens |
| ![Calls](screenshots/calls.png) **Calls**: summary, outcome and what it learned | |
