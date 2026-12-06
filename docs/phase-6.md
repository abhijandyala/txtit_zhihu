# Phase 6: Deploy + submit (cards)

**Goal:** Bridge runs on a public HTTPS address that judges in mainland China can open, and the submission is in
**before Mon Dec 7, 10:00 Beijing = Sun Dec 6, 9:00 pm Eastern** (6:00 pm Pacific).
What the organizers asked for: a **runnable deployed demo** + a **product description / plan document**
(+ optional extras: we add a short demo video, the repo and the dev log).

**Where we stand (Sat 8 pm Eastern):** Phases 0–5 are done and pushed. The app runs on localhost with Postgres in
Docker. Everything AI runs on the server, the page loads nothing from outside our own address, and demo visitors
are safe (dry-run email, no phone, daily limits, a $20/day AI budget).

**Time budget:** about 9 hours of work, spread over Saturday night and Sunday, with Sunday 6–9 pm Eastern kept as buffer.

**Server choice:** Singapore. OpenAI does not serve mainland China or Hong Kong, so the AI must run outside them, and
Singapore is close to China for judges (fast, and no ICP filing is needed because the server is outside mainland
China). First choice: **Tencent Cloud Lighthouse, Singapore**. If that account isn't ready (its ID check can be slow),
any Singapore VPS works the same way (Alibaba Cloud International, AWS Lightsail ap-southeast-1, Vultr or
DigitalOcean Singapore): Ubuntu 24.04, 2 vCPU, 4 GB RAM, about $10–20/month.

**Rules we keep:** test mode stays on for the public demo (no real buyer is ever emailed or called); keys only in the
server's `.env` (never in git, never pasted in chat); nothing is posted or submitted without your OK.

---

## You need to do (in this order; the cards wait for these)
| # | What | Why | Time |
|---|---|---|---|
| 1 | **Get a Singapore server** (Tencent Cloud Lighthouse, or one of the alternatives above). Choose Ubuntu 24.04, 2 vCPU / 4 GB. Add the SSH public key that card 6.2 prints, or tell me the root password once so I can install the key. | Somewhere to run Bridge | 15–30 min (+ ID check) |
| 2 | **Buy a domain** (Porkbun, Namecheap or Cloudflare; not `.cn`), e.g. `bridge-chuhai.com`. | HTTPS + email sending need a real domain | 10 min |
| 3 | **Add DNS records** when card 6.3 / 6.5 tell you (copy-paste values). | Point the domain at the server; let Resend send from it | 10 min |
| 4 | **Your email and mobile number** for `OUTREACH_TEST_TO` and `CALL_TEST_TO` (only test messages and test calls go there). | The real email + phone tests | 2 min |
| 5 | **Passport check → create the team** on the hackathon site (solo teams still need a team). | Submission needs a team | when approved |
| 6 | **Record the demo video** with the script from card 6.8 (about 3 minutes of screen recording). | Judges watch it first | 30 min |
| 7 | **Press Submit** on the hackathon site with the pack from card 6.9. | Only you can submit | 10 min |

---

## Card 6.1: Production build + config (60 min)
- [ ] `docker-compose.prod.yml` with three services:
  - **db:** `pgvector/pgvector:pg16`, its data in a named volume, not exposed outside the server
  - **backend:** a `backend/Dockerfile` (python 3.14-slim, requirements, `uvicorn server:app --host 0.0.0.0 --port 8010
    --workers 1 --proxy-headers`). **One worker on purpose:** live call feeds, rehearsals and background loops live in
    memory.
  - **caddy:** `caddy:2` serving the built frontend (`frontend/build`) and proxying `/api/*` (WebSockets included) to the
    backend, with automatic HTTPS for `$DOMAIN`
- [ ] `Caddyfile`:
  - SPA fallback to `index.html`
  - long cache for `/static/*`
  - gzip/zstd
  - security headers: HSTS, nosniff, frame-ancestors none, a CSP that allows only `'self'` + `wss://$DOMAIN`
- [ ] Production settings in `backend/.env.prod.example` (no secrets in it):

  | Setting | Value |
  |---|---|
  | `COOKIE_SECURE` | `true` |
  | `CORS_ORIGINS` | `https://$DOMAIN` |
  | `PUBLIC_BASE_URL` | `https://$DOMAIN` |
  | `ALLOW_SHARED_DEMO` | `false` |
  | `OUTREACH_TEST_MODE` | `true` |
  | `DEMO_DAILY_USD` | `20` |
  | `EMAIL_FROM` | `bridge@$DOMAIN` |

  The frontend is built with `REACT_APP_BACKEND_URL` empty, so it uses the same domain.
- [ ] A check that the built frontend loads **nothing from other domains**: `scripts/check_no_external.sh` greps
  `frontend/build` for `http(s)://` URLs that aren't our own, and fails if it finds any (fonts are already self-hosted)
- [ ] `scripts/backup.sh`: a nightly `pg_dump` into `/srv/bridge/backups`, keeping 7 days
- [ ] Run the whole production stack **locally** with a test domain (`bridge.localhost`)
- **Done when:** locally, Try demo works through Caddy with secure cookies and WebSockets (a browser call + a
  rehearsal), and the external-URL check passes

## Card 6.2: The server (45 min, after you have it)
- [ ] `scripts/server_setup.sh` (run once over SSH):
  - Ubuntu updates, a `bridge` user with sudo, SSH keys only (no password login), firewall 22/80/443
  - Docker + compose plugin, swap 2 GB, timezone UTC, unattended security upgrades
  - `/srv/bridge` for code, `.env`, backups
- [ ] Print the SSH public key of this Mac for you to add (or install it with the password you give once, then turn
  password login off)
- [ ] Check: `docker run hello-world`, free disk/RAM, outbound HTTPS to `api.openai.com` and `api.twilio.com` from
  Singapore
- **Done when:** `ssh bridge@<server-ip>` works with the key, Docker runs, and OpenAI is reachable from the server

## Card 6.3: Domain + HTTPS (30 min, after you buy the domain)
- [ ] The DNS records for you to add:
  - `A @ → <server ip>`
  - `A www → <server ip>`
  - optionally `AAAA` for IPv6
- [ ] Wait for DNS: check with `dig` from here and from a public resolver
- [ ] Caddy gets the certificate (Let's Encrypt) on first start; `www` redirects to the bare domain
- [ ] Check: `curl -I https://$DOMAIN` gives 200 and HSTS, and the certificate is valid
- **Done when:** `https://$DOMAIN/api/health` answers `{"ok": true}` with a valid certificate

## Card 6.4: Deploy + demo data (60 min)
- [ ] Code to the server:
  - `git clone` of the public repo into `/srv/bridge/app` (or `rsync` if you'd rather keep it private)
  - `frontend/build` built on the server, or built here and copied
- [ ] Secrets:
  - copy `backend/.env` from this Mac over SSH (`scp`, never through chat or git)
  - switch it to the production values from 6.1, file mode `600`
- [ ] `docker compose -f docker-compose.prod.yml up -d`; the tables are created on start; `backend/demo/snapshot.json`
  is in the image
- [ ] `scripts/deploy.sh`: pull, build, restart with zero manual steps; `scripts/logs.sh` for the last 200 lines
- [ ] Twilio: nothing to change in the console (our call request sends the callback URLs); `PUBLIC_BASE_URL` is the domain
- [ ] Remote checks from here against `https://$DOMAIN`: `check_demo.py`, `check_safety.py` and the Try demo parts of
  `smoke_phase5.py`, pointed at the domain with a `BASE` setting
- **Done when:** on the public domain, Try demo opens Today in under 3 s, a rehearsal runs end to end, a browser call
  works over `wss://`, and the demo limits hold

## Card 6.5: Real email + the real phone test (45 min)
- [ ] **Resend domain:**
  - add `$DOMAIN` in Resend and give you its DNS records (SPF, DKIM, the MX for replies on a `reply.` subdomain)
  - wait for **Verified**
  - set `EMAIL_FROM=bridge@$DOMAIN` and `RESEND_INBOUND_DOMAIN=reply.$DOMAIN`
- [ ] Set `OUTREACH_TEST_TO` (your email) and `CALL_TEST_TO` (your mobile) on the **server** only
- [ ] **Real email loop** (your own account, test mode):
  - a first email to a test contact arrives in your inbox
  - you reply "Tuesday 10am works"
  - the reply comes back, is classified, and the invite (.ics) arrives
- [ ] **Real phone test** (the Phase 4 step still open):
  - Bridge calls **your** phone from the server
  - it opens with the AI disclosure, you talk for a minute, then hang up
  - the transcript, summary and lessons appear in Calls
- **Done when:** both loops work on the production server, and nothing ever went to a real buyer

## Card 6.6: Works from mainland China + Zhihu login (45 min)
- [ ] **China access check:**
  - run public "website speed from China" tests (several cities, e.g. 17ce / boce / ping.chinaz) on `https://$DOMAIN`
  - record load time and any blocked step
  - fix whatever fails (most likely: nothing loads from blocked domains already; check WebSocket upgrade and
    certificate chain)
- [ ] **Page weight:** first load under 1.5 MB (gzip) and no request to Google/Cloudflare/CDNs (re-run the external-URL
  check on the live page)
- [ ] **Zhihu login (optional, only if Zhihu approved the OAuth application):**
  - "Sign in with Zhihu" on the landing page (OAuth code flow, server side), creating or linking an account
  - if not approved by Sunday noon Eastern, leave it out and say so in the document
- [ ] Draft the email to openplatform@zhihu.com for OAuth access; **you** send it (or tell me to)
- **Done when:** at least two mainland-China test points load the landing page and Try demo works; Zhihu login works
  or is cleanly absent

## Card 6.7: Product description document, Chinese + English (90 min)
- [ ] `docs/submission/Bridge-产品说明.md` (Chinese, the main one) and `docs/submission/Bridge-product.md` (English),
  then PDFs of both
- [ ] Contents:
  - **one-line pitch** and the problem (Chinese SMEs going global: finding buyers, language, time zones, no sales team)
  - **who it's for**
  - **what Bridge does** (find → email → book → call → learn)
  - **the learning loop** with a real example from the demo (the Japan lesson taught on one call, applied on the next, with quotes)
  - **a 30-second judge path** (Try demo → the tour)
  - **how it uses Zhihu:** Zhihu search + Zhida exporter knowledge seeds every country; the Chinese lens in Discover
  - **architecture** (one diagram)
  - **safety and compliance:**
    - AI disclosure at the start of every call
    - consent before phoning
    - working hours only
    - do-not-contact list
    - approval before anything is sent
    - test mode and demo limits
    - data stays on our server
  - **costs per buyer** (the earlier simulation: email, call minutes, AI)
  - **business model**
  - **roadmap** (WhatsApp/LINE, CRM sync, more languages and markets)
  - **team**
  - **prior work disclosure** (Booked, Vibecon SF 2026, what was reused and what is new)
  - **how we built it:** AI-assisted development, the timestamped DEVLOG and the repo as proof of work
- [ ] Screenshots from production: Today (中文), the learning moment, the Playbook web, a live call screen, the Calls page
- [ ] Optional: the same document as a shareable online page (only after you OK it)
- **Done when:** both documents read well on their own, every claim matches what the live demo shows, and the PDFs are
  under 10 MB

## Card 6.8: Demo video kit (60 min of prep; recording is yours)
- [ ] A 2½–3 minute **shot list** in Chinese with English subtitles:
  1. the problem (10 s)
  2. Try demo + Today briefing in 中文 (25 s)
  3. Discover with the Zhihu lens (25 s)
  4. a contact's thread: email in Spanish/Japanese with the Chinese translation, the reply, the meeting across time zones (30 s)
  5. a rehearsal call live with the transcript (35 s)
  6. after the call: summary, lessons, the learning moment glowing in the Playbook (30 s)
  7. safety promises + close (15 s)
- [ ] **Narration:** a Chinese voice-over per scene made with OpenAI text-to-speech (and an English one), plus `.srt`
  subtitle files in both languages
- [ ] **Recording guide:** QuickTime screen recording at 1440×900, the browser at 100% zoom, the demo reset first
  (Settings → Reset demo), the tour skipped, the cursor slow
- [ ] `scripts/make_video.sh`: puts your recording, the narration and the subtitles together with `ffmpeg`, giving MP4,
  1080p, under 100 MB
- **Done when:** the kit is ready, and after your recording the script produces the final MP4 in one command

## Card 6.9: Submission pack + freeze + submit (45 min, Sunday by 6 pm Eastern)
- [ ] `docs/submission/提交信息.md`, every field ready to paste in Chinese and English:
  - project name **Bridge 出海**, the track (赛道三), a one-line and a 200-character description
  - the live URL, the repo URL, the video, the document
  - the prior-work disclosure and the AI tools used
- [ ] Final README: what it is, the live link, how to run it, the disclosure (remove "under construction")
- [ ] Final checks on production:
  - Try demo from a fresh browser in both languages
  - the external-URL check
  - the China speed test once more
  - the demo budget reset for Monday's judging
- [ ] Freeze: tag `v1.0-submission`, final DEVLOG line, push
- [ ] **You submit** on the hackathon site (team created), well before **Sun 9:00 pm Eastern**; I stay on standby to
  fix anything the form needs
- [ ] After submitting: keep the server running through judging (Dec 7–11) and the finals (Dec 19); a daily check that
  it's up
- **Done when:** the submission is confirmed on the hackathon site, and the live demo, the document, the video and the
  repo all match
