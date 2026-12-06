"""Discovery jobs: run a search in the background, record progress, keep the result.

A run takes 1-3 minutes the first time (web searches), so POST /api/discover starts it and the page
polls GET /api/discover/{id}. Steps:
  plan -> web searches -> pick companies -> check sites -> read websites + Zhihu lens -> contact details
"""
import asyncio
import logging
import uuid
from typing import Optional

import asyncpg

import ai
from company_profile import Profile, get_profile
from core import db
from discover.contacts import add_contacts
from discover.find import find_candidates
from discover.fit import score_all
from discover.lens import market_lens
from playbook import store

logger = logging.getLogger("bridge.discover")

TOTAL_STEPS = 6
STEP_OF = {"Planning searches": 1, "Searching the web": 2, "Picking out companies": 3, "Checking": 4,
           "Reading websites": 5, "Finding contact details": 6}
# The same steps in Chinese for 中文 pages (the numbers in brackets carry over).
STEP_ZH = [(r"^Waiting for another search", "排队中：前面还有搜索在进行，马上开始"), (r"^Starting", "正在开始"),
           (r"^Planning searches", "正在规划搜索"), (r"^Searching the web \((\d+) searches\)", r"正在搜索网络（\1 次搜索）"),
           (r"^Picking out companies", "正在挑选公司"), (r"^Checking (\d+) websites", r"正在检查 \1 个网站"),
           (r"^Reading websites \((\d+)/(\d+)\) and asking Zhihu", r"正在阅读网站（\1/\2）并查询知乎"),
           (r"^Reading websites \((\d+)/(\d+)\)", r"正在阅读网站（\1/\2）"), (r"^Finding contact details", "正在查找联系方式"),
           (r"^Done", "完成")]
RUN_AT_ONCE = 2  # searches running at the same time (web searches and page reads are heavy); the rest wait in line
_run_slots = asyncio.Semaphore(RUN_AT_ONCE)


def _zh(text: str) -> str:
    import re
    for pat, zh in STEP_ZH:
        m = re.match(pat, text)
        if m:
            return m.expand(zh)
    return ""

SCHEMA = """
CREATE TABLE IF NOT EXISTS discoveries (
    id         TEXT PRIMARY KEY,
    owner_id   TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    goal       TEXT NOT NULL,
    status     TEXT NOT NULL CHECK (status IN ('running', 'done', 'failed')),
    progress   JSONB NOT NULL DEFAULT '{}'::jsonb,
    result     JSONB,
    error      TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS discoveries_owner_idx ON discoveries(owner_id, created_at DESC);
"""

_tasks: set[asyncio.Task] = set()  # keep running tasks referenced so they aren't garbage-collected


class DiscoveryError(RuntimeError):
    pass


async def mark_interrupted() -> None:
    """On startup: runs that were in progress when the server stopped can't finish. Then one running search per
    owner is enforced by the database (parallel starts can't slip through)."""
    await db().execute("UPDATE discoveries SET status = 'failed', error = 'Interrupted by a server restart', "
                       "updated_at = now() WHERE status = 'running'")
    await db().execute("CREATE UNIQUE INDEX IF NOT EXISTS discoveries_one_running ON discoveries (owner_id) "
                       "WHERE status = 'running'")


async def _progress(job_id: str, text: str) -> None:
    step = next((n for k, n in STEP_OF.items() if text.startswith(k)), None)
    await db().execute(
        """UPDATE discoveries SET progress = progress || $2::jsonb, updated_at = now() WHERE id = $1""",
        job_id, {"text": text, "text_zh": _zh(text), "total": TOTAL_STEPS, **({"step": step} if step else {})})


async def _give_back(owner_id: str) -> None:
    """A search that failed or found nothing doesn't count against a demo visitor's daily searches."""
    import guard
    try:
        await guard.give_back(owner_id, "discovery")
    except Exception:
        logger.exception("could not give back a demo search")


async def _run(job_id: str, goal: str, profile: Profile, owner_id: str = "") -> None:
    if _run_slots.locked():
        await _progress(job_id, "Waiting for another search to finish")
    async with _run_slots:
        await _run_now(job_id, goal, profile, owner_id)


async def _run_now(job_id: str, goal: str, profile: Profile, owner_id: str = "") -> None:
    try:
        async def p(text):
            await _progress(job_id, text)

        found = await find_candidates(goal, profile, p)
        country = found["plan"]["country"]
        product = profile.products[0] if profile.products else "products"
        await p(f"Reading websites (0/{len(found['candidates'])}) and asking Zhihu")
        lens_task = asyncio.create_task(market_lens(country, product))
        ranked = await score_all(found["candidates"], profile, p)
        await p("Finding contact details")
        ranked = await add_contacts(ranked)
        try:
            lens = await lens_task
        except Exception as e:  # Zhihu down: discovery still works without the lens
            logger.warning(f"lens failed for {country}: {e}")
            lens = None
        result = {"plan": found["plan"], "country": country, "lens": lens, "candidates": ranked,
                  "searches": found["searches"]}
        await db().execute(
            """UPDATE discoveries SET status = 'done', result = $2, updated_at = now(),
                 progress = progress || '{"text": "Done", "step": 6}'::jsonb WHERE id = $1""",
            job_id, result)
        logger.info(f"discovery {job_id} done: {len(ranked)} candidates")
        if not ranked:
            await _give_back(owner_id)
    except Exception as e:
        from discover.find import GoalProblem
        if isinstance(e, GoalProblem):
            logger.info(f"discovery {job_id}: goal not searchable: {e}")
        else:
            logger.exception(f"discovery {job_id} failed")
        msg = str(e) if isinstance(e, (ai.AIError, ValueError)) else "Something went wrong while searching. Try again."
        zh = getattr(e, "message_zh", "") or ("AI 服务繁忙或无法连接，请稍后再试。" if isinstance(e, ai.AIUnavailable)
                                              else "搜索出错了，请重试。" if not isinstance(e, (ai.AIError, ValueError)) else "")
        await db().execute("""UPDATE discoveries SET status = 'failed', error = $2, updated_at = now(),
                                     progress = progress || $3::jsonb WHERE id = $1""", job_id, msg, {"error_zh": zh})
        await _give_back(owner_id)


async def start(owner_id: str, goal: str) -> str:
    goal = " ".join(goal.split())
    if len(goal) < 6:
        raise DiscoveryError("Describe who you want to reach, e.g. 'LED distributors in Spain for small hotels'")
    profile = await get_profile(owner_id)
    if profile is None or not profile.company_name or not profile.products:
        raise DiscoveryError("Fill in your company profile in Settings first (name and what you sell)")
    running = await db().fetchval("SELECT id FROM discoveries WHERE owner_id = $1 AND status = 'running'", owner_id)
    if running:
        raise DiscoveryError("A search is already running. Wait for it to finish.")
    job_id = f"d_{uuid.uuid4().hex[:12]}"
    try:
        await db().execute("INSERT INTO discoveries (id, owner_id, goal, status, progress) VALUES ($1, $2, $3, 'running', $4)",
                           job_id, owner_id, goal, {"text": "Starting", "step": 0, "total": TOTAL_STEPS})
    except asyncpg.UniqueViolationError:  # another start won the race (one running search per owner)
        raise DiscoveryError("A search is already running. Wait for it to finish.")
    task = asyncio.create_task(_run(job_id, goal, profile, owner_id))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)
    return job_id


async def get(owner_id: str, job_id: str) -> Optional[dict]:
    row = await db().fetchrow("SELECT * FROM discoveries WHERE owner_id = $1 AND id = $2", owner_id, job_id)
    return dict(row) if row else None


async def list_for(owner_id: str, limit: int = 20) -> list[dict]:
    rows = await db().fetch(
        """SELECT id, goal, status, created_at,
                  COALESCE(jsonb_array_length(result->'candidates'), 0) AS matches,
                  result->>'country' AS country
           FROM discoveries WHERE owner_id = $1 ORDER BY created_at DESC LIMIT $2""", owner_id, limit)
    return [dict(r) for r in rows]


async def save_candidate(owner_id: str, job_id: str, index: int, contact_name: Optional[str] = None,
                         contact_role: Optional[str] = None) -> dict:
    """Put one match into the playbook: company (+ contact) linked to its country, with everything we found."""
    job = await get(owner_id, job_id)
    if not job or job["status"] != "done":
        raise LookupError("Discovery not found or not finished")
    cands = job["result"]["candidates"]
    if not 0 <= index < len(cands):
        raise LookupError("No such match")
    c = cands[index]
    k = c.get("contacts") or {}
    person = None
    if contact_name:
        person = {"name": contact_name.strip(), "role": (contact_role or "").strip()}
    elif k.get("people"):
        person = k["people"][0]
    if person:
        name = person["name"]
    else:
        from discover.naming import team_contact_name
        name = await team_contact_name(owner_id, c["name"])

    people = await store.ensure_people(owner_id, country=c.get("country") or job["result"]["country"],
                                       company=c["name"], contact=name)
    company, contact = people["company"], people["contact"]
    found = {
        "website": c["website"], "city": c.get("city", ""), "kind": c.get("kind"), "fit_score": c.get("fit_score"),
        "summary": c.get("summary", ""), "reasons": c.get("reasons", []), "concerns": c.get("concerns", []),
        "talking_point": c.get("talking_point", ""), "contacts": k, "evidence_urls": c.get("evidence_urls", []),
        "discovery_id": job_id, "goal": job["goal"],
    }
    await store.update_node(owner_id, company["id"], data={**(company["data"] or {}), **found},
                            body=c.get("summary") or c.get("note", ""))
    role = (person or {}).get("role") or ("Buying / sales team" if not person else "")
    best_email = next((e for e in k.get("emails", []) if e["kind"] == "role"), None)  # business inboxes only
    await store.update_node(owner_id, contact["id"], body=role, data={
        **(contact["data"] or {}), "role": role, "company": c["name"],
        "email": (person or {}).get("email") or (best_email or {}).get("value", ""),
        "email_source": (best_email or {}).get("source", ""),
        "phone": (k.get("phones") or [{}])[0].get("value", ""), "is_team": not person,
        "talking_point": c.get("talking_point", ""),
    })
    # remember it on the discovery, so the page can show "Saved"
    await db().execute(
        "UPDATE discoveries SET result = jsonb_set(result, $3::text[], $4::jsonb), updated_at = now() "
        "WHERE id = $1 AND owner_id = $2",
        job_id, owner_id, ["candidates", str(index), "saved"], {"company_id": company["id"], "contact_id": contact["id"]})
    return {"company_id": company["id"], "contact_id": contact["id"], "contact_name": name}
