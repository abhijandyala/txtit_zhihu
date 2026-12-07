# (English copy of 产品方案.md, for reading only. Paste the Chinese one into the form.)

# Txtit 出海: the AI export salesperson that gets better with every call

**In one line:** an AI salesperson for Chinese SMEs with no overseas sales team. It finds overseas buyers, writes to them in their language, books times across time zones, calls them, and learns from every conversation so the next one goes better. Real experience from Chinese founders going global on Zhihu is its first lesson.

**Try it:** https://txtit.up.railway.app (press "Try demo": no sign-up, the full loop in 30 seconds)

## 1. The problem
Many Chinese small manufacturers have good products but no overseas sales team. They hit four walls: they can't find buyers (trade shows are expensive, directories are out of date); language ends the conversation; time zones make booking a call take days; and experience isn't kept: lessons like "Japanese buyers want the PSE certification" live in one person's head and leave with them.

## 2. The solution: Find → Email → Book → Call → Learn
- **Find:** describe the buyer in one sentence; Txtit researches real companies, explains why each matches, finds public business contacts.
- **Email:** drafted in the buyer's language with a Chinese translation beside it; **sent only after the owner approves**. Replies are translated and sorted.
- **Book:** finds a time inside both working days ("Madrid Tue 10:00 = Shenzhen 17:00") and sends a calendar invite.
- **Call:** a real-time voice agent speaks the buyer's language; **its first sentence says it's an AI assistant and that the call is transcribed**; it only states facts in the owner's profile, anything else becomes "the owner will confirm by email".
- **Practise:** before an important call, rehearse the whole call with an AI buyer from that country; lessons are recorded too.
- **Learn:** after every conversation it writes lessons, filed under this person / company / country / everyone; repeated lessons get stronger, contradicted ones weaker; the next call carries them, and afterwards it checks whether they were really used.
The owner starts each day with a Chinese "Today" briefing.

## 3. What's new: a playbook that learns and shows its sources
Ordinary AI callers start from zero every time. Txtit's core is a **playbook web** where countries, companies, contacts, calls, emails and lessons are linked "taught → used". Real example from the demo data: in a practice call, a buyer at a Hokkaido lighting company asked for the catalogue, test reports and **PSE status** in one email for internal review → Txtit wrote a **Japan country lesson** → on the next call, to **a different buyer at a different Japanese company**, the agent offered exactly that; the post-call check quoted the words and the lesson got stronger.

## 4. How it fits the Zhihu community (the key part)
Zhihu is where Chinese founders write down their real going-global experience, but it's scattered across Q&As and hard to use at the moment of a call. Txtit turns it into **actionable, sourced, verified** sales lessons:
1. **Country starter lessons (built):** for each new country, Txtit asks **Zhida** "what to watch out for selling here" and **searches Zhihu** for exporters' posts, and turns them into 3–5 country lessons, each keeping the Chinese original and the Zhihu link. So the agent knows what matters **before the first call**.
2. **"Chinese founder's lens" (built):** next to every buyer search, what exporters on Zhihu say about selling this product in this country, with links.
3. **Community lessons verified by real conversations (built):** when a later conversation teaches the same thing, the Zhihu lesson is marked "confirmed by Zhihu" and strengthened. Community knowledge gets real-world proof for the first time.
4. **Giving back (roadmap):** with the user's consent, share lessons verified across many conversations back to Zhihu anonymously (e.g. "Lighting → Japan: the 3 things buyers care about"), closing the loop community → field-tested → community; plus "Sign in with Zhihu" (needs Open Platform approval; not in this version).

## 5. Technical design
Language models for reasoning and writing; a real-time voice model for calls (phone via Twilio, browser over an encrypted WebSocket), interruptions supported, the AI disclosure always plays in full. Playbook = a graph in PostgreSQL + pgvector; new lessons are judged same/opposite/different against old ones and merged; exports to Obsidian. Zhihu search, global search and Zhida, cached (Zhida 100/day). Hosted on Railway Singapore (three services, private network); the browser only talks to our own domain, nothing from foreign CDNs, so it works in mainland China. React + Tailwind, fully bilingual.

## 6. Safety
AI disclosure first; calls only in the buyer's working hours; only buyers who asked for a call or booked a time are phoned; "not interested" puts them on a do-not-contact list forever; every email and invite needs the owner's approval; no invented prices, lead times or certificates; demo visitors never reach a real person, with daily limits and a budget cap.

## 7. Proven
1,755 test cases (all features, both languages, five screen sizes, outages, security, load), 46 bugs found and fixed. Live: a real call to a real phone (AI disclosure first, switched to English on request) and a real email round trip (reply understood, invite delivered). From 15 test points in 11 mainland-China cities on Telecom/Mobile/Unicom it opens in about 1 second; on a simulated slow line Try demo opens in about 3 s.

## 8. Business model
Free demo → exporter subscription (target ¥399–999/month: search, email, call-minute bundle, daily briefing, playbook) → extra call minutes pay-as-you-go. Channels: trade communities like Zhihu, industrial-cluster associations (Shenzhen lighting, Foshan furniture, Yiwu small goods), cross-border trade service providers.

## 9. Prior work disclosure
Starts from our Vibecon SF 2026 project Booked (an AI phone receptionist where only sign-up was finished); only the general project skeleton, some UI components and the landing-page layout were reused (the customer quote on the page is labelled as Booked's). All of Txtit's core was built new in this hackathon; the dev log and git history show the whole process.
