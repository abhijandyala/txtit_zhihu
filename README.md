# Txtit 出海

**An AI sales agent for Chinese exporters that finds overseas buyers, speaks their language, and learns from every conversation.**

Zhihu Hackathon S3 · 湾区共创季 · Track 3: AI × Going Global

**Live demo: https://txtit.up.railway.app**. Press **Try demo** (立即体验): no sign-up, a private demo account, and a 4-step tour.

🎬 **Demo video** (4 min, includes a real phone call Txtit placed): https://drive.google.com/drive/folders/1l3rgrXJMbpxTYl_VyQnGLCgQW0beCDJv

📄 Product plan: [中文](docs/submission/writeup-v2/产品方案-v2.txt) · [English](docs/submission/writeup-v2/product-plan-v2-English.md) · product document: [中文](docs/submission/Txtit-产品说明.md) · [English](docs/submission/Txtit-product.md) (PDFs in `docs/submission/`)

![Txtit](docs/submission/form/cover.png)

## Status (Dec 7, 2026)

- **Live on Railway** (Singapore region): web (Caddy, serves the React build, proxies `/api`), backend (FastAPI) and Postgres + pgvector, on a private network. Opens in about 1 s from 15 test points in mainland China.
- **Real-world loop verified on production:** Txtit phoned the owner's own mobile (AI disclosure first, switched languages on request, honoured "don't call again" by adding the number to the do-not-contact list), and a real email round trip worked (reply understood, calendar invite delivered).
- **Tested:** 1,755 test cases across every feature, both languages, five screen sizes, outages, security and load; 46 bugs found and fixed.

## What it does

You describe who you want to reach (for example, "LED distributors in Spain for small hotels"). Txtit then:

1. **Finds people you never knew about.** It researches real overseas companies, explains why each one matches, finds the public business contact, and adds the **Chinese founder's lens**: what exporters on Zhihu say about selling this product in this country.
2. **Emails them first, in their language**, with Chinese and English beside it. Nothing sends until you approve it.
3. **Books a call across time zones** once they agree, and sends a calendar invite.
4. **Calls them in their language.** The first sentence of every call says it is an AI assistant, and that the call is transcribed.
5. **Learns from every call.** Afterwards it writes lessons (rules to fix and wins to keep), filed under the person, company, country or everyone. The next call is briefed with them, and Txtit checks whether they were applied. You can explore the playbook as an Obsidian-style web.

Every morning, **Today** gives the owner a briefing in Chinese.

The playbook is the core idea. A typical AI caller starts every call from zero; Txtit gets better with every conversation, country by country. In the demo, a lesson about Japan's PSE mark, taught on one practice call, is applied word for word on the next call with a different Japanese buyer.

## Safety

- AI disclosure at the start of every call; phone calls only after the buyer agreed, and only in their working hours
- Every email and invite waits for the owner's approval; a do-not-contact list
- **Test mode** (default on): emails go to your own inbox and calls ring your own phone
- Demo visitors get a private copy that's deleted after 24 hours, daily limits, no real emails or calls, and a shared daily AI budget

## Run it locally

Needs Docker, Python 3.14 and Node 22.

```bash
docker compose up -d                       # Postgres 16 + pgvector on port 5433
cp backend/.env.example backend/.env       # add your OpenAI, Zhihu, Resend and Twilio keys
cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn server:app --reload --port 8010
```

```bash
cd frontend && cp .env.example .env && npm install && npm start    # http://localhost:3001
```

Open http://localhost:3001 and press **Try demo**.

**Production** runs on Railway as three services: `web` (`frontend/Dockerfile.railway` + `Caddyfile.railway`), `backend` (`backend/Dockerfile`) and `db` (pgvector/pgvector:pg16 with a volume). Deploy with `railway up backend --path-as-root --service backend` and `railway up frontend --path-as-root --service web`; secrets live only in Railway variables. A single-server Docker Compose setup is also kept (`docker-compose.prod.yml`, `deploy.env.example`, `scripts/server_setup.sh`). Everything is served from one domain, with no outside CDNs or fonts, so it loads in mainland China.

**Demo video tooling** lives in `scripts/`: `video_rough_cut.py` (cuts retakes from the narration on word timings), `video_compose.py` + `docs/video/shots.json` (framed app footage, kinetic captions, punch-ins) and `video_intro/` (the coded motion-graphics intro, rendered frame by frame in headless Chromium).

## Stack

FastAPI (Python) · PostgreSQL + pgvector · React + Tailwind + shadcn/ui · OpenAI (reasoning, web search, embeddings, realtime voice, text-to-speech) · Zhihu Open Platform (search + Zhida 知乎直答) · Resend (email in and out) · Twilio (phone).

## Prior work (disclosure)

This repository starts from **Booked**, our project from **Vibecon SF 2026**:

- Repository: https://github.com/abhijandyala/Vibecon2026-win
- What Booked was: an AI phone receptionist and salesperson for small US home-service businesses, built on the Emergent platform. Only its sign-up and onboarding flow was finished.
- What we reuse: the general project skeleton (FastAPI backend, React + Tailwind + shadcn/ui frontend), session handling, input-validation helpers and UI components.
- What we do **not** reuse: every Emergent service (login, storage, email, AI key, Stripe proxy), the Jev classifier, Booked's home-service onboarding and payments, and MongoDB. These were removed in Phase 0.

The first commit (`Baseline: imported from Vibecon project Booked`) is that untouched copy, so every change after it is visible in the git history. All of Txtit's features (the learning playbook and graph, Zhihu country notes and the founder's lens, contact discovery, multilingual outreach, time-zone scheduling, international AI calls, practice calls with AI buyers, the daily briefing, the bilingual interface and the instant demo) were built new during this hackathon. Booked's original product documents are kept in `docs/prior-work/booked/`.

## How it was built

Built Dec 5–7, 2026, in about 30 hours, with AI-assisted development (Claude Code). The work was planned as 6 phases of small cards, each with a checklist and a "done when" test: [docs/phase-0.md](docs/phase-0.md) … [docs/phase-6.md](docs/phase-6.md). Every card has a timestamped line in [DEVLOG.md](DEVLOG.md), and every phase is a commit.
