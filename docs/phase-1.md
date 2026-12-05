# Phase 1: Playbook memory + graph (cards)

**Goal:** the moat. After every call or email, the agent writes **lessons** into a playbook:
- **Rules:** things to fix next time.
- **Wins:** things to keep doing.

Each lesson is tagged with the **mood** of the conversation and filed under one scope:
**this person**, **this company**, **this country** or **everyone**. Before the next contact,
the matching lessons go into the briefing. You can see everything as an Obsidian-style web.

**Time budget:** about 5.5 hours (Sat ~3:30–9:00 pm Eastern).

**Models (tested working with our key):**
| Model | Used for |
|---|---|
| `gpt-6.2-sol` | Writing lessons, judging conflicts, briefings |
| `gpt-6-luna` | Cheap, fast yes/no checks |
| `text-embedding-3-small` (1,536 dimensions) | "Meaning search" over lessons |

**Built on:** Postgres + pgvector (Phase 0), with everything stored per owner (`owner_id`).

---

## Card 1.1: Playbook tables (25 min)
- [ ] `backend/playbook/schema.py`: tables created on startup, alongside users and sessions.
  - `nodes`: `id`, `owner_id`, `kind` (`country | company | contact | interaction | lesson`),
    `title`, `body`, `data` (JSON), `mood`, `strength` (int, default 1), `scope`
    (lessons only: `person | company | country | everyone`), `lesson_type` (`rule | win`),
    `embedding vector(1536)`, `created_at`, `updated_at`
  - `links`: `id`, `owner_id`, `src`, `dst`, `kind` (`works_at`, `in_country`, `about`,
    `taught`, `confirms`, `contradicts`, `applies_to`), `created_at`, unique on (`src`, `dst`, `kind`)
  - Indexes: (`owner_id`, `kind`); an HNSW index on `embedding` (cosine)
- [ ] `backend/playbook/store.py`: small async helpers to create/get/list nodes, add a link,
  get a node's neighbours, find a country/company/contact node by name (create it if missing)
- **Done when:** the server starts, both tables exist, and a quick script creates country → company → contact and reads the links back

## Card 1.2: AI helper (25 min)
- [ ] `backend/ai.py`: one place for OpenAI calls
  - `ask_json(system, user, schema, model="gpt-6.2-sol")`: structured JSON output, validated
  - `embed(texts)`: batched embeddings
  - `quick_yes_no(question)`: uses `gpt-6-luna`
  - Retries on rate limits, a 60-second timeout, and every call logged with its token count
- **Done when:** one real call of each kind works with our key (a tiny test script prints the results)

## Card 1.3: Lesson writer (45 min)
- [ ] `backend/playbook/learn.py`, `write_lessons(interaction)`:
  - Input: transcript or email text, plus who it was with (contact, company, country) and the outcome
  - Output: the call's overall **mood** (warm, rushed, hesitant, skeptical, excited, formal…),
    a one-line summary, and 1–3 lessons
  - Each lesson has: `type` (rule or win), `scope`, `text` (one sentence, action-first),
    `why` (a short quote or reason from the call), `mood`
- [ ] Prompt rules:
  - Lessons must be specific and reusable: "Japanese buyers decide as a team: offer a follow-up with their team", not "be polite"
  - Only use `country` scope when the cause is cultural, not personal
  - Write lessons in English, and keep any Chinese terms the owner used
- **Done when:** 3 sample transcripts (Japan hesitant, Spain warm, UAE formal) each produce sensible lessons with the right scopes

## Card 1.4: Merge, strengthen, contradict (45 min)
- [ ] `backend/playbook/merge.py`: for each new lesson, embed it, then search existing lessons
  with the **same scope and target** (same person, company, country, or everyone):
  - Take the closest matches with similarity ≥ 0.45 as **candidates**. (Measured in Card 1.2: with `text-embedding-3-small`, two clear paraphrases score only about 0.59 and unrelated lessons about 0.30, so a 0.85 cut-off would never match.)
  - For the best candidate, ask the AI judge: is it the same lesson? If yes, **strengthen** (`strength + 1`) and link the interaction to it with `confirms`
  - If it is about the same thing but says the opposite (judge again): **weaken** (`strength - 1`, minimum 0), and link it with `contradicts`
  - Otherwise: create a new lesson node, linked `interaction --taught--> lesson --applies_to--> target`
- [ ] Save the interaction as a node too: kind `interaction`, with mood and summary, linked `about` the contact
- **Done when:** running the same Japan lesson twice gives 1 lesson with strength 2, not 2 copies, and a contradicting call lowers it

## Card 1.5: Briefing (retrieval) (30 min)
- [ ] `backend/playbook/brief.py`, `briefing(contact_id, goal)`:
  - Collect lessons by following links: this person, then their company, then their country, then everyone
  - Add the top meaning-search matches against the goal and the contact's notes
  - Rank by `strength × similarity`, with closer scopes first; keep the top 8
  - Return a short briefing (bullets) plus the IDs of the lessons used, so the graph can light them up
- **Done when:** a briefing for a *new* Japanese contact includes the lesson learned from the earlier Japanese call

## Card 1.6: Country starter notes from Zhihu (45 min)
- [ ] `backend/zhihu.py`: client for developer.zhihu.com, with these headers:
  - `Authorization: Bearer <Access Secret>`
  - `X-Request-Timestamp: <unix seconds>`
- [ ] Use `GET /api/v1/content/zhihu_search` and the Zhida chat endpoint
  (`POST /v1/chat/completions`, model `zhida-fast-1p5`) to ask Chinese exporters' experience,
  for example: 向日本客户做外贸 沟通 注意事项 (exporting to Japan: what to watch out for in communication)
- [ ] `seed_country(country)`: turns that into 3–5 `country`-scope lessons with `data.source = "zhihu"` and the original Zhihu links kept
- [ ] Cache the results in the database (Zhida allows only 100 calls a day)
- **Done when:** Japan, Spain, UAE and Brazil each have Zhihu-sourced starter lessons with working links

## Card 1.7: Playbook API (30 min)
All routes need sign-in and only return the owner's own data:
- [ ] `GET /api/playbook/graph`: nodes and links, without embeddings, ready for the web view
- [ ] `GET /api/playbook/nodes/{id}`: one node, its neighbours and its links
- [ ] `POST /api/playbook/interactions`: paste a transcript plus contact, company and country, which runs write → merge, and returns the new or strengthened lessons
- [ ] `GET /api/playbook/briefing?contact_id=&goal=`
- [ ] `POST /api/playbook/seed-countries`: runs Card 1.6 for a list of countries
- **Done when:** each route works with curl using the demo cookie

## Card 1.8: The web (graph page) (90 min)
- [ ] `react-force-graph-2d`, installed through npm and bundled with the app (no CDN, so it loads in China)
- [ ] Colors by kind:

  | Kind | Color |
  |---|---|
  | Country | Purple |
  | Company | Gray |
  | Contact | Teal |
  | Rule | Coral |
  | Win | Green |
  | Interaction | Small, light dot |

- [ ] Dot size = strength, a ring color = mood, and labels on countries and contacts
- [ ] Click a dot to open a side panel with the note:
  - title, type, mood, strength
  - "learned from", with links to the interactions
  - the Zhihu source links
- [ ] Filters: kind, country, mood, and "rules only" / "wins only"
- [ ] **"Add a conversation"** dialog: paste a transcript, pick or type the contact, company and country, then submit. New dots appear in the web, and strengthened lessons pulse.
- [ ] **"Brief me"** for a contact: shows the briefing and highlights the lessons it used
- **Done when:** in the browser, adding a Japan transcript visibly grows the web, and "Brief me" for a second Japanese contact lights up that lesson

## Card 1.9: Obsidian export (20 min)
- [ ] `GET /api/playbook/export` downloads a .zip vault: one markdown file per node,
  with YAML frontmatter (kind, mood, strength, scope) and `[[wikilinks]]` for every link
- [ ] An "Export to Obsidian" button on the Playbook page
- **Done when:** the unzipped folder opens in Obsidian and its graph view shows the same web

## Card 1.10: Phase 1 smoke test + commit (20 min)
Using a clean demo user:
- [ ] Seed the 4 countries
- [ ] Add a Japan call where the buyer was hesitant
- [ ] Brief a second Japanese contact: it includes that lesson
- [ ] Add a similar call: the lesson strengthens instead of being duplicated
- [ ] Export the vault
- [ ] Check that all requests still go only to localhost
- [ ] Commit "Phase 1: playbook memory + graph"
- **Done when:** every step passes
