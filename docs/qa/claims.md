# Card 7.5: product document claims vs the app

Every factual claim in `docs/submission/Bridge-product.md` and `Bridge-产品说明.md` (the two say the same things),
checked against the running app (QA backend, fresh Try-demo visitors) and the code.

✅ = the app shows it · ⚠️ = true once something outside the app is done · ❌ = was wrong → fixed (how)

| # | Claim (section) | Evidence | |
|---|---|---|---|
| 1 | Try demo needs no sign-up; core story in about 30 seconds (header, §5) | `qa_judge_path.py`: landing → Try demo → learning moment on screen in **1.1 s** (zh 1.11 s, en 1.09 s) of machine time; no form | ✅ |
| 2 | Each visitor gets a private copy: Shenzhen Brightway Lighting with buyers in Japan, Spain and the UAE (§5) | Separate `user_guest_*` per visit (7.3); graph has Japan, Spain, UAE + the company hub | ✅ |
| 3 | A 4-step tour starts by itself: Today, It learned then used it, One thread per buyer, Watch it call (§5) | Judge-path screenshots `docs/qa/out/judge-path/{zh,en}/02–05`: titles match in both languages; each step on the right page | ✅ |
| 4 | 中文 / EN switch at the bottom left (§5) | Screenshots: sidebar bottom-left switch | ✅ |
| 5 | Buttons "Rehearse with AI buyer" / 「与 AI 买家演练」 and "Call in browser" / 「在浏览器中通话」 (§5) | `contacts.rehearse`, `contacts.callBrowser` labels; buttons in the contact panel | ✅ |
| 6 | Demo visitors: emails to a placeholder inbox, phone off, daily limits (§5, §8) | `guard.py` LIMITS (3 searches, 5 rehearsals, 15 browser minutes, 30 drafts), dry run to `demo-inbox@example.com`, phone 429; tested in 7.3 | ✅ |
| 7 | Demo copy deleted after 24 hours (§8) | `demo.sweep_guests` (hourly loop); tested in 7.3 | ✅ |
| 8 | Find: real companies, why each matches, public contact, Chinese founder's lens (§3) | Discover screenshot: reasons with source links, phone/contact page, 「知乎上的中国出海经验」 panel with Zhihu links | ✅ |
| 9 | Email drafted in the buyer's language with Chinese and English beside it; nothing sends without the owner's click (§3) | Contact panel: Japanese draft + 中文 tab; send is a separate approve step; `[confirm …]` blocks sending | ✅ |
| 10 | Replies come back translated and sorted: interested / wants a call / question / not interested (§3) | `outreach/understand.py` intents; demo threads show classified replies (deeper test: 7.19) | ✅ |
| 11 | Booking proposes slots in the buyer's local time and sends a .ics invite (§3) | `schedule.propose_slots` / `ics()`; Saltoki meeting shows both zones (deeper test: 7.22) | ✅ |
| 12 | The call's first sentence says it's an AI assistant and that it's transcribed (§3, §8) | Every rehearsal transcript (e.g. 「AIアシスタントのBridgeと申します。この通話は文字起こしされます」); `check_bridge` asserts it | ✅ |
| 13 | The agent only states profile facts; anything else becomes "Li Wei will confirm by email" (§3, §8) | Brain prompt rule; rehearsal transcripts; scored per call in 7.6 | ✅ (7.6 scores it) |
| 14 | It can book a meeting during the call (§3) | `book_meeting` tool in `calls/brain.py` | ✅ |
| 15 | Lessons: rules and wins, filed under person / company / country / everyone; similar ones strengthen, contradicted ones weaken; applied lessons are checked after the call (§3) | `LESSON_SCOPES`, `merge.py`, `usage.judge_call`; Calls page "使用 / 学到的经验" column | ✅ |
| 16 | Today briefing in Chinese (and English), optionally emailed every morning (§3) | Today screenshot (zh/en); `owner/digest.py` + Settings card | ✅ |
| 17 | The Japan example: taught on the 葛西 真一 practice call, applied on the 中村亮佑 call, with these quotes (§4) | Learning moment on Today and the lesson timeline (screenshot zh/03): quotes identical to the app | ❌ → fixed: the English document paraphrased the applied quote; now word for word ("…information on the status of obtaining the PSE mark…") |
| 18 | Bridge's after-call check text and "the lesson's strength went up", linked taught → used (§4) | Lesson panel shows 强度 2 and the taught → 已应用 timeline | ✅ |
| 19 | The Dubai example: "would Monday at 13:00 Dubai time work, or Tuesday at 13:00?" (§4) | Second learning moment, identical quote | ✅ |
| 20 | Zhihu: Zhida + Zhihu search seed 3–5 country lessons with Chinese lines and links; Zhida 100/day, cached; founder's lens in Discover; Zhihu lessons marked with source and link (§6) | `playbook/seed.py`, `zhihu.py` (cache, quota), Discover lens screenshot, lesson panel 「经验来源」 | ✅ |
| 21 | Sign in with Zhihu isn't in this version (§6) | No OAuth code; `ZHIHU_OAUTH_*` empty | ✅ |
| 22 | One server in Singapore, Docker Compose, Caddy HTTPS (§7) | `docker-compose.prod.yml`, `Caddyfile`; ran locally in 6.1 | ⚠️ true once Cards 6.2–6.4 deploy it |
| 23 | No Google fonts, outside CDN or third-party scripts; first load about 0.5 MB (§7) | `check_no_external.sh` OK; `page_weight.sh` 0.49 MB (7.2) | ✅ |
| 24 | Playbook graph: node kinds and typed links `about`, `taught`, `used_in`; exports to Obsidian (§7) | `playbook/schema.py` LINK_KINDS; `playbook/export.py` | ✅ |
| 25 | Fully bilingual, "about 560 translated strings" (§7) | `check-i18n.js`: 643 keys per language | ❌ → fixed: "about 640" in both documents |
| 26 | Consent before phoning: "asked for a call, accepted a meeting or replied positively" (§8) | `calls/rules.py` consent: wants_call, proposes_time, or a pending/invited meeting; a merely positive reply is NOT consent | ❌ → fixed: "asked for a call, proposed a time, or has a meeting booked; a cold contact is never phoned" (the app is stricter than the document said) |
| 27 | Working hours only: their weekdays 09:00–18:00 (§8) | `calls/rules.py` `_their_hours`; `check_safety` [5] (matrix in 7.8) | ✅ |
| 28 | Do-not-contact list after a "no thanks" (example "No gracias, ya trabajamos con un proveedor") (§8) | Demo data has exactly this reply and the Ekamm contact marked 要求停止联系 | ✅ |
| 29 | Test mode on by default: emails to your own inbox, calls to your own phone (§8) | `settings.outreach_test_mode` defaults true | ✅ |
| 30 | Data stays on our server; keys never reach the browser; secure cookies, strict headers (§8) | `scan_keys.py` clean; `check_prod_local` headers + Secure cookie (6.1); 7.33 re-checks | ✅ |
| 31 | Cost per buyer: a search returns "about 6–10 buyers" (§9) | Every demo search returned 12 matches | ❌ → fixed: "about 10–12 buyers, ~$0.02–0.03 per buyer" |
| 32 | A typical practice call is about 1.5 minutes with 8 lines (§9) | Measured average over the dev database's rehearsals: 96 s, 8 lines | ✅ |
| 33 | Prior work: starts from Booked; the first commit is the untouched copy; Booked docs kept (§13) | `git log --reverse` first commit "Baseline: imported from Vibecon project Booked"; `docs/prior-work/booked/` | ✅ |
| 34 | Built with Claude Code, card by card, DEVLOG + phase plans as proof (§14) | `DEVLOG.md`, `docs/phase-0.md` … `phase-7.md` | ✅ |
| 35 | Live demo at https://[DOMAIN]; team name (header, §12) | Placeholders | ⚠️ filled by `scripts/freeze.sh` at submission |

**Result:** 30 ✅, 4 ❌ fixed in the documents (the app was right in each case), 2 ⚠️ that become true when the site is
deployed and frozen. The PDFs were rebuilt after the fixes.

**Seen on the way (for card 7.30, i18n):** in 中文, a lesson panel's 原因 (reason) and its timeline notes are English
text from the AI; Discover's three example chips are English; past-search titles show the English goal the owner typed.
