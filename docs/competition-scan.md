# Zhihu Hackathon S3 — competition scan (for Txtit)

Snapshot taken from the showcase at https://www.zhihu.com/hackathon?activity_code=zhihu_hackathon_2026_p3 (read via the page's own JSON endpoints, read-only; nothing liked, commented or submitted). The browser was already signed in to Zhihu as the Txtit team account, so no login was needed. All Chinese is translated. Numbers move hourly; treat them as a snapshot.

Columns used below: **Heat** (热度, "Popularity" on the card) / **Users** (用户数) / **Likes** / **Comments**.

---

## 1. How the metrics work, and what counts

**Judging timeline** (guide page, https://hackathon-s3.event.zhihu.com/):
- Submission: 12.05 10:00 – 12.07 10:00 (Beijing time).
- Review: 12.07 – 12.11, "rolling preliminary scoring; the top 15 go to the Shenzhen final roadshow".
- Final: 12.19, live roadshow and judges' Q&A in Shenzhen.
- The only judging criteria visible on the guide page are in the FAQ: entries should show "AI scenario value, innovation and completeness" (AI 场景价值、创新性和完成度). The detailed rubric (评审标准) is said to be in the participant manual, which sits behind the "Read guide" buttons / Feishu docs; it was not reachable as page text within the timebox.

**Prizes** (same page): Grand prizes 1st ¥30,000 ×1, 2nd ¥10,000 ×2, 3rd ¥5,000 ×3, Honourable mention ¥1,000 ×9 (= 15 winners = the 15 finalists). Theme awards ¥2,000 each: Best Knowledge Insight, Best Interactive Companion, **Best Cross-domain Innovation** (the closest fit to Track 3), and **Best Community Popularity ×2**.

**The popularity rule — the only place likes/users/comments count.** Quoted and translated:
> "*Best Community Popularity Award rules: Hackathon activity plaza, 12.05–12.19, work & idea likes + usage volume + comments."
> (原文：最佳社区人气奖评选规则：黑客松活动广场 12.05-12.19 作品 & 想法点赞量 + 使用量 + 评论量产出)

The FAQ repeats it word for word. So likes, comments and "usage" (使用量) feed only the 2 × ¥2,000 popularity award, and the window runs until **12.19**, well after submissions close. Nothing on the page says they feed the main judges' score.

**What "Users" (用户数) is: Zhihu OAuth sign-ins.** Not stated in words on the page, but the data makes it clear:
- The showcase list API gives each project a `user_count`.
- For your own project, the detail API returns an `oauth_info` block: a Zhihu OAuth `app_id`, a `callback_url` and a `user_count`. For Txtit, the `callback_url` is `https://txtit.up.railway.app` and `user_count` is **0**.
- The FAQ adds that OAuth login "can be added later, it is an independent module. Get the App ID and OAuth App Key in your hackathon project, configure the callback URL…" and that users need a real-name, phone-verified Zhihu account to pass OAuth.
- Only 139 of 872 entries have Users > 0. The many "no login needed" demos all show 0.

Conclusion: **Users = Zhihu accounts that authorised "Sign in with Zhihu" on the product through the OAuth app tied to the project.** Txtit already has an OAuth app assigned (the App ID and Key are in the project's settings; the key is not reproduced here), so this is not blocked on approval. That contradicts the line in Txtit's write-up saying Zhihu login "needs Open Platform approval, not in this version".

**What "Heat" (热度) is.** Not documented. It does not equal likes + comments + users: dozens of entries with 0 likes, 0 comments and 0 users have Heat around 190–196, and they were all published on 12.05. Entries published later have less heat (12.06 afternoon ≈ 37–59, 12.07 ≈ 0–1). Heat looks like exposure that builds up over time (views or time on the board), with engagement as a smaller bonus. Txtit was published 12.07 09:42 Beijing time, so its heat is 0 for now. Heat is not named in any rule.

## 2. Track breakdown

Showcase total: **872 entries** (it was 866 when the scan began).

| Track | Entries |
|---|---|
| AI × Knowledge & Exploration (知识与探索) | 448 |
| AI × Companionship & Interaction (陪伴与交互) | 273 |
| **AI × Going Global (出海) — Txtit's track** | **151** |

Track 3 is the smallest track. Only 21 of its 151 entries have any Users.

Track 3's official brief names these directions: foreign-trade inquiry parsing, **buyer–seller communication assistance (客商沟通辅助)**, trade-risk detection, document assistance, market intelligence, content localisation, cross-cultural adaptation, cross-border content, Greater Bay Area dual-city life, and multilingual content creation. Txtit fits "supply–demand matching and buyer–seller matchmaking (外贸供需匹配、客商对接)" squarely.

### Top Track-3 entries by heat

| Heat | Users | Likes | Comm. | Title (translated) | What it is |
|---|---|---|---|---|---|
| 260 | 39 | 23 | 1 | Kanshan Home: AI 3D whole-home design + direct sourcing from Foshan | Real Zhihu OAuth login and live Zhihu APIs; most users in the track |
| 205 | 2 | 20 | 9 | LifeLens: cross-border rental AI decision helper | Singapore student housing |
| 192 | 0 | 7 | 1 | Volae: make AI recommend you | Brand visibility in Chinese AI answers via Zhihu |
| 190 | 0 | 0 | 0 | GlobalEcho: cross-border delivery order-review desk | Checks buyer emails against deliveries and payments |
| 190 | 0 | 0 | 0 | "One question short" (询盘差一问) | Clarifies sheet-metal RFQs in English before quoting |
| 187 | 0 | 0 | 0 | CultureGap | Previews cultural gaps when Zhihu posts are shared overseas |
| 187 | 3 | 4 | 1 | Qimai: Eastern exercise + on-device vision health coach for overseas users | |
| 186 | 0 | 0 | 0 | Zhihang: going-global pilot workflow | |
| 184 | 0 | 0 | 0 | LaunchAudit: going-global reconciliation desk | |
| 184 | 0 | 0 | 0 | AI Foreign-trade Inquiry Butler | |
| 183 | 0 | 2 | 1 | INQUIRA inquiry radar | |
| 183 | 0 | 3 | 1 | GoScout market scout | Picks the first overseas market |

## 3. Direct competitors (overlap with Txtit)

**Key finding:** about 40 Track-3 entries are foreign-trade tools. Almost all of them are **inquiry triage / risk scoring / quoting / document checking**, which is the *inbound* side. **No other Track-3 entry has a real-time voice agent that phones buyers.** The only voice "call" products are in other tracks (a Zhida video-call iOS app and companion apps). Very few do *outbound* buyer discovery and outreach, and none combine discovery, outreach, scheduling, calling and a learning playbook.

### Closest overlaps (outbound / AI salesperson)

| Title (translated) · team | What it does | H/U/L/C | Compared with Txtit |
|---|---|---|---|
| **AI Going-Global Workbench** (AI 出海工作台) · roy 出海 | 5-step pipeline: find customers → outreach → parse inquiry → draft quote → follow up. Two-stage buyer funnel that only uses contacts published on official websites and gives a "why they'd buy" reason for each. Guardrails stop invented prices or certs, with a live "inject a violating sentence" test. Uses Zhihu search + web search. | 56/0/0/0 | **Closest match.** Same find-and-reach idea and similar guardrails. It is stronger on quoting and has a visible guardrail demo. Txtit is stronger on voice calls, time-zone booking, rehearsal, the learning playbook, and Zhida country lessons. |
| **Recon AI: cross-border trade & customer-development workbench** · bQb航b🐉队 | Market research with citations, HS tariff codes, multilingual search, prospect discovery, company background checks, cold-email strategy; every value traced to a source. | 49/2/2/3 | Strong on discovery and research depth. Has no calling, scheduling or learning. Txtit is more end-to-end. |
| **TradeRadar AI** (智贸雷达: foreign-trade AI customer-acquisition workbench) · 万法新界 | Proactive lead finding + lightweight CRM SaaS; claims production deploy on Alibaba Cloud and a working paid-licence flow. | 29/0/0/0 | Stronger "business-ready" story (billing). Weaker on AI depth; no voice, no learning loop. |
| **ExportWise** (智造外贸通) · ExportWise | "Company Agent" for building-materials factories: understand overseas markets, find the right buyers, push deals through to signing. Backed by interviews with 20+ factories. | 56/0/0/0 | Stronger customer research and vertical focus. Mostly a plan; less shipped automation. |
| **HiFirst** (首客) · HiFirst | "Overseas office" of 7 AI agents that helps Chinese indie developers find their first overseas customers (research, positioning, English landing page, channels). ¥99 per project. | 9/0/0/0 | Different customer (indie software, not SME factories); marketing, not sales calls. |
| **TradePilot AI** (那一头) · 斗地组 | Decides *when* to contact overseas customers (local time, holidays), plus customer management, memory/history, deal experience, inquiry and quoting, knowledge base; links to Zhihu experience. | 51/0/6/0 | **Overlaps on time zones and "memory / learned experience".** No outreach or calling; decision support only. Txtit's playbook graph is deeper. |
| **Keen smart inquiry assistant** · 晓刚炮 | "AI salesperson" on WhatsApp: auto-answers inquiries, auto-quotes standard products from tiered prices, hands custom items to a human. | 49/0/0/0 | Inbound chat only. Similar "AI never commits on price" rule. |
| **Yipact** (译拍即合) · 平译近人 | Bilingual business-meeting workbench: context-aware translation, risk flags, meeting minutes. | 79/0/2/3 | Live-conversation help for a *human* seller. Txtit's agent speaks for the owner. |

### Inbound inquiry triage cluster (same customer, different job)
These all target SME exporters but handle incoming inquiries, not finding and contacting buyers. Txtit beats them on scope; they beat Txtit on heat because they were published on 12.05.

- "One question short" (询盘差一问), 190/0/0/0 — RFQ clarification for sheet-metal parts.
- AI Foreign-trade Inquiry Butler (AI 外贸询盘管家), 184/0/0/0 — language detection, field extraction, RAG product match, reply drafts.
- INQUIRA, 183/0/2/1 — inquiry risk score + follow-up strategy + Chinese/English reply draft.
- Inquiry Copilot (询盘副驾), 166/0/0/0 — parses inquiries in any language with cultural notes backed by Zhihu evidence.
- Box-check (盒对单), 163/0/0/0 — color-box print proof checks against buyer emails.
- ZHSS-Trade "zero-hallucination trade sentinel", 157/0/2/0 — rule engine that flags toxic contract terms.
- Clear-Accounts (算得清), 141/0/0/0 — verifies the buyer first, then does landed-cost and profit maths.
- Yuni inquiry check (羽倪验盘), 91/0/0/0; Inquiry Radar (询盘雷达), 45/0/0/1; TradePulse (贸脉), 54/1/0/1; CALDER inquiry filter, 33/0/0/0; Xun'an (询岸), 35/2/0/0; Sea Lens (海镜), 34/0/0/0.
- Other export tools: Dukou (渡口, one-person cross-border workbench, 153/**11**/19/6), Kuazhitong (跨制通, ex-works price to FOB quote), XunBridge (询桥, inquiry decision pipeline), Zhiqiu (知球, deal digital twin through delivery), Sea Chart (海图, trade-risk map with Zhihu evidence), GoGlobal Radar (smart-hardware first-order risk control).

## 4. Top 15 overall by heat

| # | Heat | Users | Likes | Comm. | Track | Title (translated) | Why it stands out |
|---|---|---|---|---|---|---|---|
| 1 | 307 | 16 | 34 | 63 | Companion | **Dilemma Roundtable** (纠结圆桌): people on Zhihu who took different paths sit down with you to think a decision through | By far the most comments (63); "90-second judge tour, no login" |
| 2 | 260 | 39 | 23 | 1 | **Going Global** | **Kanshan Home** (看山家装): AI 3D home design + Foshan direct sourcing | Most users; real Zhihu OAuth one-click login + live Zhihu APIs; mobile-ready |
| 3 | 213 | 24 | 10 | 2 | Knowledge | **PathLab** (路径实验室): AI exploration workbench built on real Zhihu experiences | Zhihu OAuth login |
| 4 | 208 | 0 | 13 | 0 | Companion | **Sisi Cat Guide** (司司猫向导): travel-decision cat that gives options, not verdicts | Character / IP-style cover |
| 5 | 207 | 1 | 40 | 3 | Knowledge | **Guanlan** (观澜): citizen earthquake-data labelling platform | 40 likes; public-good angle |
| 6 | 207 | 0 | 7 | 8 | Companion | **Sea of Fox**: browser RTS naval game, PC and mobile on the same server | Game; casual Zhihu-post write-up |
| 7 | 205 | 2 | 20 | 9 | **Going Global** | **LifeLens**: cross-border rental decision assistant | |
| 8 | 203 | 1 | 13 | 0 | Knowledge | **Zhishu tech tree** (知树识途): learning-dependency tree for new tech | |
| 9 | 202 | 3 | 3 | 4 | Knowledge | **Check This Line** (查这句): traces where a statistic comes from | |
| 10 | 201 | 0 | 10 | 6 | Knowledge | **Ask Kanshan** (问看山): finds experiences whose conditions match yours | |
| 11 | 201 | 1 | 1 | 2 | Companion | **Kanshan with You** (陪你看山) | Live Zhihu Q&A / hot list + optional OAuth |
| 12 | 200 | 6 | 3 | 5 | Knowledge | **Zhihu Information Toolbox** (知乎信息工具箱) | |
| 13 | 198 | 0 | 1 | 1 | Knowledge | **Zhihu Case Tracer** (知乎案例溯源): traces tech reviews back to original benchmarks | |
| 14 | 197 | 0 | 0 | 0 | Companion | **Miaola** (喵啦): AI voice-companion cat game | |
| 15 | 197 | 0 | 1 | 2 | Knowledge | **Panyu, start of the Silk Road** (广州番禺，丝绸之路起点) | |

What separates the leaders:
1. **Early publishing.** The top ~200 were nearly all published on 12.05, and heat keeps growing with time.
2. **Real Zhihu OAuth login.** It drives Users (#2, #3, #11).
3. **A "judges: 90-second tour, no login" opener** at the top of the write-up.
4. **Comment-driving, community-flavoured ideas.** "Dilemma Roundtable" invites people to post their own dilemmas; it gets 63 comments.
5. **Kanshan (刘看山) IP and warm, character-led cover art.**

Most-liked overall: Dialect translator "Hometown speech" (家乡话—方言翻译器) 41, Knowable Starfield (可知星域) 41, Guanlan 40, Dilemma Roundtable 34.

## 5. Assessment for Txtit

**Where Txtit is clearly differentiated**
- **The only real-time voice sales agent in Track 3.** No competitor phones buyers in their language. This is the strongest "wow" for judges, so make the call recording the centrepiece of the video.
- **End-to-end outbound loop** (find, email, book across time zones, call, learn). Competitors each cover 1–2 steps, mostly the inbound inquiry steps.
- **A learning playbook with provenance**, plus Zhihu experience "verified by a real call". Only TradePilot AI (那一头) touches memory, and only shallowly.
- **Deep Zhihu integration** (Zhida country lessons + Zhihu search, with source links), and a write-up that matches the track brief (buyer–seller matchmaking).

**Where Txtit is at risk**
- **Users = 0, structurally.** Users come from Zhihu OAuth, and Txtit has no "Sign in with Zhihu". The demo is login-free by design, so every judge or visitor who tries it adds nothing to "usage". This matters for the popularity award, and possibly for how judges read traction.
- **Heat = 0, and late.** Txtit was published ~18 minutes before the deadline, while rivals have 1.5 days of accumulated heat. On a heat-sorted board, Txtit sits around #820 of 872, so judges or visitors browsing by heat may not see it.
- **0 likes / 0 comments** so far.
- **Crowded inbound cluster.** Judges may skim "yet another export tool". The voice and learning angle has to show in the first line and the cover.
- **The write-up says Zhihu login needs Open Platform approval**, but the project already has an OAuth App ID and callback configured. A judge may notice the mismatch.
- **Prior-work disclosure (Booked)** is handled honestly in the write-up; keep it consistent with the git history.

**Concrete things to do (all legitimate, no fake engagement)**
1. **Add "Sign in with Zhihu" as an optional button.** Keep the no-login demo as the default; OAuth only adds to Users. The FAQ calls OAuth "an independent module", and the App ID / Key / callback (`https://txtit.up.railway.app`) are already set up. The redirect_uri must match exactly. A good hook is saving a playbook, or asking Zhida for your own country lesson, after login. This is likely only a few hours' work and turns real visitors into counted usage until 12.19. Edits after publishing are allowed, per the FAQ.
2. **Update the write-up.** Remove "Zhihu login not available pending approval" once login ships. Add a top line: "Judges: 90-second tour → click 立即体验 → watch the live call". Put "the only real-time voice sales agent in Track 3" in the first sentence.
3. **Earn comments with a community ask.** Pin a comment on your own project post inviting exporters to reply with "one thing you wish you'd known selling to country X". Then actually feed those into the playbook and credit the commenters. This is the same mechanism that got "Dilemma Roundtable" 63 comments, and it is on-theme.
4. **Post a short Zhihu article or idea (想法) with the call clip** (AI greets the buyer in Japanese/Spanish, discloses it is an AI, learns a lesson). Ideas count too ("作品 & 想法"). Share it in the official hackathon circle (去圈子讨论) and the WeChat group, and with real exporter contacts who would genuinely try it. Ask them to like or comment only if they find it useful.
5. **Refresh the cover:** show the live-call UI or the playbook graph with a bold "AI 外贸业务员 · 会打电话" ("AI export salesperson · makes phone calls"), so it stands out from the text-heavy inquiry-tool covers.

Do not buy, swap or script likes, comments or sign-ins. Popularity is measured over 12.05–12.19, and inflated numbers are an easy disqualification risk.
