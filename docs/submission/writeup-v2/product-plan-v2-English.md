(English translation of 产品方案-v2.txt, for reading only. Paste the Chinese file into the form.)

Txtit Goes Global: the AI export salesperson that gets better with every call

[Insert image 1: 01-首页.png — the landing page in Chinese]

In one line: Txtit is an AI export salesperson for Chinese SMEs with no overseas sales team. It finds overseas buyers, emails them in their language, books times across time zones, calls them, and learns from every conversation so the next one goes better. Real experience shared by Chinese exporters on Zhihu is its first lesson.

From our review of the 151 entries in this year's Going Global track (as of Dec 7): Txtit is the only one with a real-time voice sales agent that actually phones overseas buyers, and the only one that closes the full loop "find → email → book → call → learn".

Try it: https://txtit.up.railway.app (no sign-up)

A 90-second tour for judges
1. Open the link and press "Try it now" (立即体验). You land in a demo account on the Chinese "Today" briefing.
2. Click "Playbook" (经验库) on the left. Every node is a country, company, contact, call or lesson; open any lesson to see where it was learned and where it was used.
3. Click "Discover" (发现) and open the saved search "LED lighting wholesalers in Japan…": at the top, what Chinese exporters say on Zhihu; below, real companies with reasons they fit and public contacts.
4. Click "Contacts" → "葛西 真一" → "Rehearse with an AI buyer" (与 AI 买家演练): a live call with a Japanese AI buyer, with a Chinese translation of every line and the lessons the call carries.

1. The problem
Many Chinese small manufacturers have good products but no overseas sales team. They hit four walls:
• Can't find buyers: trade shows are expensive, directories are out of date, and the best distributor in Osaka or Madrid is invisible from Shenzhen.
• Language: writing to a Japanese buyer in English, or calling a Spanish client in Chinese, usually ends the conversation.
• Time zones: booking one call takes days of back and forth.
• Experience isn't kept: lessons like "Japanese buyers want the PSE certificate" or "don't push for a decision on the first call" live in one person's head and leave with them.

2. The solution: one complete loop

[Insert image 2: 02-完整闭环.png — the loop diagram]

• Find: describe the buyer in one sentence (e.g. "LED wholesalers in Japan that supply business hotels"); Txtit researches real companies, explains why each fits, and finds public business contacts.

[Insert image 3: 06-找客户.png — buyer matches]

• Email: drafted in the buyer's language (Japanese, Spanish, Arabic…) with a Chinese version beside it, sent only after the owner approves. Replies are translated and sorted (wants a call, has a question, not interested).

[Insert image 4: 08-多语言邮件.png — the Spanish draft with Chinese]

• Book: finds a time inside both working days ("Madrid Tue 10:00 = Shenzhen 17:00") and sends a calendar invite.
• Call: a real-time voice agent speaks the buyer's language (17 languages); its first sentence says it's an AI assistant and the call is transcribed. It only states facts in the owner's profile; anything else becomes "the owner will confirm by email". The buyer can interrupt, and the owner reads every line with a Chinese translation.
• Practise: before an important call, rehearse the whole call with an AI buyer from that country; lessons from practice are recorded too.

[Insert image 5: 09-实时通话.png — live practice call with translations]
[Insert GIF: 动图2-实时通话逐句翻译.gif — lines appearing with translations]

• After the call: a summary, a "you need to confirm" list, a follow-up email draft, and a check of which lessons were actually used.

[Insert image 6: 10-通话之后.png — call summary, to-confirm, lessons used]

• Today briefing: the owner starts each day with the Chinese "Today" page — who's waiting, today's meetings, what to do first, what it learned — also available by daily email.

[Insert image 7: 07-今日简报.png — Today in Chinese]

3. What's new: a playbook that gets better with every call
Ordinary AI callers start from zero every time. Txtit's core is a playbook web: countries, companies, contacts, calls, emails and lessons are nodes, linked "learned → used". After each conversation the AI writes lessons and judges each against existing ones as "same, opposite or different": same ones get stronger, contradicted ones weaker, new ones are filed under this person / company / country / everyone. The next call carries them, and afterwards it checks whether they were really used.

A real example (demo data, produced by the product actually running):
• Learned: in a practice call, a buyer at a Hokkaido lighting company said his team reviews internally first and asked for the catalogue, test reports and PSE status in one email. Txtit wrote a Japan lesson.
• Used: on the next call, to a different buyer at a different Japanese company (Ishigaki Denzai), the agent offered all three up front; the post-call check quoted the words and the lesson's strength went from 2 to 3.

[Insert image 8: 03-经验已用上.png — "lesson applied", strength 2→3]
[Insert GIF: 动图1-经验带进下一通电话.gif — the lesson travelling into the next call]

The owner sees what it learned, from whom, and where it was used. The whole playbook exports to Obsidian in one click.

4. How it fits the Zhihu community (the key part)
Zhihu is where Chinese exporters write down their real experience going global, but it's scattered across Q&As and hard to use at the moment of a call. Txtit turns it into sales lessons that are actionable, sourced and verified:

1. Country starter lessons (built): for each new country, Txtit asks Zhida "what to watch out for when selling here" and uses Zhihu search to find exporters' posts, then turns them into 3–5 country lessons, each keeping the original Chinese and the Zhihu link. So the agent knows what matters before the very first call.

[Insert image 9: 05-经验来自知乎.png — a lesson with its Zhihu sources and history]

2. "The Chinese exporter's view" (built): next to every search in Discover, what exporters on Zhihu say about selling this product in this country, with links.

[Insert image 10: 04-知乎经验.png — the Zhihu panel]
[Insert GIF: 动图3-知乎经验.gif — scrolling the Zhihu panel]

3. Community lessons verified by real conversations (built): when a later conversation teaches the same thing, the Zhihu lesson is marked "confirmed" and strengthened. Community knowledge gets real-world proof for the first time.
4. Giving back (next step): with the user's consent, share lessons proven across many conversations back to Zhihu anonymously (e.g. "Lighting → Japan: the 3 things buyers care about"), closing the loop community → field-tested → community.
5. Sign in with Zhihu (next step): Txtit is registered as an app on the Zhihu open platform (App ID 1776); next we add "Sign in with Zhihu" so exporters can start with their Zhihu account.

5. A real phone call, not just a demo
We used the live service to call our own phone: Txtit's first sentence said it was an AI and the call was transcribed; when told "please don't call this number again", it apologised and ended the call at once, and the contact went onto the do-not-contact list. The transcript, summary and lessons were all saved.

[Insert image 11: 11-真实电话.png — still from the real call]

6. Technical design

[Insert image 12: 12-技术架构.png — architecture diagram]

• AI and voice: language models for reasoning, writing and translation; a real-time voice model for calls; phone via Twilio, browser calls over an encrypted WebSocket; interruptions supported, and the opening AI disclosure always plays in full.
• Playbook: a graph in PostgreSQL + pgvector (nodes, typed links, vector search); new lessons are judged same / opposite / different against old ones and merged; exports to Obsidian.
• Zhihu: Zhihu search, web search and Zhida, cached (Zhida 100/day).
• Email: Resend for sending and receiving; replies understood and sorted automatically.
• Hosting: Railway, Singapore region (front end, back end, database on a private network). The browser only talks to our own domain — no overseas CDNs, fonts or scripts — so it works in mainland China.
• Front end: React + Tailwind, fully bilingual.

7. Safety
• Every call starts by saying it's an AI.
• Calls only in the buyer's working hours, and only to buyers who asked for a call or booked a time.
• "Not interested" puts them on a do-not-contact list forever.
• Every email and invite needs the owner's approval.
• Never invents prices, lead times or certificates.
• Demo visitors never reach a real person, with daily limits and a budget cap.

8. Proven
• Testing: 1,755 test cases (every feature, both languages, five screen sizes, outages, security, load); 46 bugs found and fixed.
• Live tests: real calls to a real phone (AI disclosure first, switched to English on request, "don't call again" honoured immediately); a real email round trip (reply understood, invite delivered).
• Works in mainland China: from 15 test points in 11 cities on Telecom, Mobile and Unicom it opens in about 1 second; on a simulated slow network, "Try it now" opens in about 3 seconds.

9. Business model
Free demo → exporter subscription (target ¥399–999/month: search, email, call-minute bundle, daily briefing, playbook) → extra call minutes pay-as-you-go. Channels: trade communities like Zhihu, industrial-cluster associations (Shenzhen lighting, Foshan furniture, Yiwu small goods), and cross-border trade service providers.

10. Disclosure of earlier work
This project started from Booked, our Vibecon SF 2026 project (an AI phone receptionist that only got as far as its sign-up flow). We reused only the general project skeleton, some UI components and the landing-page layout (the testimonial on the page is clearly labelled as Booked's). All of Txtit's core features — playbook, Zhihu integration, buyer discovery, multilingual outreach, scheduling, voice agent, practice calls, briefing, bilingual interface, hosting — were built new during this hackathon; the full process is in the dev log and git history.
