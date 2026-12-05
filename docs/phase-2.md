# Phase 2: Discovery, "people you never knew" (cards)

**Goal:** the owner types who they want to reach in plain words, for example
**"LED distributors in Spain for small hotels"**. Bridge then returns a ranked list of real overseas
companies, each with:
- **why it fits** this owner's business, with links to the evidence
- **public contact details** taken from the company's own website
- **what Chinese exporters on Zhihu say** about that market

One click saves a match into the playbook as a company and contact, ready for "Brief me" and,
in Phase 3, the first email.

**Time budget:** about 5.5 hours (Sat ~4:15–10:00 pm Eastern; we're ahead of plan).

**Tested with our keys (Dec 5):**
| Service | Call | Result |
|---|---|---|
| OpenAI web search | `responses.create(model="gpt-6.2-sol", tools=[{"type": "web_search"}])` | Found 5 real Spanish LED distributors with websites and cited URLs, in about **26 seconds**, so discovery runs as a background job with progress |
| Zhihu web search | `GET /api/v1/content/global_search` (same headers as Zhihu search) | Returns market context, e.g. a Chinese market report on Spain's LED market, plus trade directories (5,000 a day) |

**Rules we keep:**
- Only **business** contact details that the company publishes itself (contact page, legal notice / Impressum, about page). Prefer role addresses (sales@, info@). No scraping of LinkedIn or personal profiles.
- Every claim in "why it fits" links to its source.
- Nothing is emailed in this phase. Outreach, with the owner's approval, is Phase 3.

---

## Card 2.1: Your company profile (30 min)
Matching needs to know what the owner sells.
- [ ] Table `profiles` (one per owner): `company_name`, `company_name_zh`, `city`, `products` (list),
  `strengths` (list: certifications, warranty, MOQ, lead time), `ideal_buyers` (text),
  `target_countries` (list), `languages` (list)
- [ ] `GET /api/profile` and `PUT /api/profile` (owner-only)
- [ ] The demo user gets a ready profile: **Shenzhen Brightway Lighting (深圳明途照明)**, commercial LED
  panels / downlights / high-bays, 5-year warranty, CE / RoHS, MOQ 500, 30-day lead time
- [ ] Settings page: a simple form to edit the profile (replaces the placeholder)
- **Done when:** the demo profile loads, and editing it in Settings saves

## Card 2.2: Web research helper (30 min)
- [ ] `backend/research.py`
  - `web_search(question) -> {answer, sources: [{title, url}]}` using OpenAI web search (Responses API), cached 3 days in Postgres
  - `zhihu.global_search(query)` added to `backend/zhihu.py` (same client: serialized, retries, cached)
  - `fetch_page(url) -> {title, text, links}`: httpx with a normal browser user agent, a 15-second timeout, max 2 MB, HTML → readable text (strip scripts, nav and footer); cached
- [ ] Strip `utm_*` tracking parameters from URLs we show and store
- **Done when:** one real call of each works, and a second identical call comes from the cache

## Card 2.3: Candidate finder (45 min)
- [ ] `backend/discover/find.py`, `find_candidates(goal, profile) -> list[Candidate]`
  - The AI turns the goal + profile into 2–3 search questions (country, buyer type, product words in English and the local language)
  - Runs them through `web_search` **in parallel**, then has the AI extract companies:
    `name`, `website`, `country`, `city`, `kind` (distributor / wholesaler / importer / retailer / installer / other), `evidence_urls`
  - Removes duplicates by website domain, drops marketplaces and directories (e.g. tradekey, alibaba, europages) as candidates, and keeps 8–12
- **Done when:** "LED distributors in Spain for small hotels" returns 8+ real Spanish companies with working websites

## Card 2.4: Why they match (45 min)
- [ ] `backend/discover/fit.py`: for each candidate (5 at a time), `fetch_page` its homepage plus 1–2 product or about pages, then the AI returns:
  - `fit_score` (0–100)
  - `reasons` (2–3 short points, each tied to a quote or URL: "sells commercial LED panels", "works with hotels")
  - `concerns` (e.g. "mostly makes its own products", "residential only")
  - `talking_point`: one sentence to open with
- [ ] Ranked by fit score; failures (site down, blocked) keep the candidate with "couldn't read their website"
- **Done when:** the Spain search ranks real LED distributors above unrelated sites, and every reason has a source link

## Card 2.5: Public contact details (40 min)
- [ ] `backend/discover/contacts.py`: from the homepage, follow links that look like contact / about / legal notice / impressum / aviso legal (max 3 pages), and extract:
  - emails, phone numbers (normalized with the country code), and a contact form URL
  - named people with their roles, only when listed on the company's own site (e.g. "Ana García, Purchasing")
- [ ] Prefer role addresses (sales@, info@, comercial@); mark personal addresses as such
- [ ] Store the **source URL for every detail** (needed for GDPR transparency in Phase 3)
- **Done when:** at least half of the Spain matches get a public email or phone, each with its source page

## Card 2.6: The Chinese founder's lens (25 min)
- [ ] `backend/discover/lens.py`, `market_lens(country, product)`, cached per country + product:
  - Zhihu search + Zhihu web search: Chinese exporters' posts and market reports, for example 西班牙 LED 照明 市场 / 出口 西班牙 照明 经销商 (Spain LED lighting market / exporting lighting to Spanish distributors)
  - Zhida: a 3–5 point brief on selling this product in this country
  - The AI writes it as English bullets, each with its Chinese line, plus up to 5 Zhihu / source links
- **Done when:** the Spain + LED lens shows 3–5 points with working Zhihu links

## Card 2.7: Discovery jobs + saving to the playbook (40 min)
- [ ] Table `discoveries`: `id`, `owner_id`, `goal`, `status` (`running | done | failed`), `progress` (steps done / total + current step text), `result` (JSON: lens + ranked candidates), `created_at`
- [ ] `POST /api/discover {goal}` starts a background task and returns `{id}`; `GET /api/discover/{id}` gives status, progress and result; `GET /api/discover` lists past searches
- [ ] `POST /api/discover/{id}/save {candidate_index, contact_name?}`:
  - creates the company (and contact) nodes in the playbook, linked to their country
  - stores website, fit, reasons, contact details and sources in the node's `data`
  - returns the contact id, ready for `/playbook/briefing`
- [ ] Owner-only; one running discovery per owner at a time
- **Done when:** a full run finishes through the API, and saving a match makes it appear in `/playbook/graph`

## Card 2.8: Discover page (75 min)
- [ ] A goal box with 3 example chips:
  - "LED distributors in Spain for small hotels"
  - "Lighting importers in the UAE for hotel projects"
  - "Electrical wholesalers in Brazil"
- [ ] Live progress while it runs ("Searching the web…", "Reading 10 websites…", "Asking Zhihu…"), polled every 2 seconds
- [ ] **Zhihu lens** panel at the top: English bullets with their Chinese lines and links
- [ ] Ranked match cards:
  - name, city, kind, fit score bar, 2–3 reasons with source links, concerns
  - opening talking point, public contact details with source links
  - **Save to playbook** and **Brief me** buttons (Brief me saves first, then shows the briefing)
- [ ] Past searches listed on the left; click one to reopen it
- [ ] Contacts page: list the saved companies and contacts with their country, fit, contact details and a "Brief me" button (replaces the placeholder)
- **Done when:** in the browser, a Spain search shows ranked real companies with reasons and contacts; saving one adds it to the Playbook web and the Contacts page

## Card 2.9: Phase 2 smoke test + commit (20 min)
- [ ] Clean demo user: run "LED distributors in Spain for small hotels", check 8+ ranked matches with sourced reasons, the lens, and contact details on at least half
- [ ] Save the top match, then brief it: it gets Spain's Zhihu country lessons
- [ ] Rerun the same search: the cache makes it much faster
- [ ] All browser requests go only to localhost
- [ ] Commit "Phase 2: discovery"
- **Done when:** every step passes
