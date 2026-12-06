"""Discovery jobs: run a search in the background, record progress, keep the result.

A run takes 1-3 minutes the first time (web searches), so POST /api/discover starts it and the page
polls GET /api/discover/{id}. Steps:
  plan -> web searches -> pick companies -> check sites -> read websites + Zhihu lens -> contact details
"""
import asyncio
import logging
import uuid
from typing import Optional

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
    """On startup: runs that were in progress when the server stopped can't finish."""
    await db().execute("UPDATE discoveries SET status = 'failed', error = 'Interrupted by a server restart', "
                       "updated_at = now() WHERE status = 'running'")


async def _progress(job_id: str, text: str) -> None:
    step = next((n for k, n in STEP_OF.items() if text.startswith(k)), None)
    await db().execute(
        """UPDATE discoveries SET progress = progress || $2::jsonb, updated_at = now() WHERE id = $1""",
        job_id, {"text": text, "total": TOTAL_STEPS, **({"step": step} if step else {})})


async def _run(job_id: str, goal: str, profile: Profile) -> None:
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
    except Exception as e:
        logger.exception(f"discovery {job_id} failed")
        msg = str(e) if isinstance(e, (ai.AIError, ValueError)) else "Something went wrong while searching. Try again."
        await db().execute("UPDATE discoveries SET status = 'failed', error = $2, updated_at = now() WHERE id = $1",
                           job_id, msg)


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
    await db().execute("INSERT INTO discoveries (id, owner_id, goal, status, progress) VALUES ($1, $2, $3, 'running', $4)",
                       job_id, owner_id, goal, {"text": "Starting", "step": 0, "total": TOTAL_STEPS})
    task = asyncio.create_task(_run(job_id, goal, profile))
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
    best_email = next((e for e in k.get("emails", []) if e["kind"] in ("role", "personal")), None)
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
