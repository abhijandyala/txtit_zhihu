"""The briefing: before contacting someone, pull what the playbook already knows.

Lessons are gathered by following links, closest first:
  this person -> their company -> their country -> everyone
then ranked by how close the scope is, how strong the lesson is (how many calls confirmed it),
and how well its meaning matches the goal of this contact. Lessons weakened to 0 are left out.
The top MAX_LESSONS go into a short briefing, with their ids so the web view can light them up.
"""
from typing import Optional

import ai
from core import db
from playbook import store

MAX_LESSONS = 8
SCOPE_ORDER = ("person", "company", "country", "everyone")
SCOPE_WEIGHT = {"person": 1.3, "company": 1.2, "country": 1.1, "everyone": 1.0}
LESSON_COLS = "n.id, n.title, n.body, n.mood, n.strength, n.scope, n.lesson_type, n.data"


async def _context(owner_id: str, contact_id: str) -> dict:
    contact = await store.get_node(owner_id, contact_id)
    if not contact or contact["kind"] != "contact":
        raise LookupError("Contact not found")
    companies = await store.neighbours(owner_id, contact_id, link_kind="works_at", node_kind="company")
    company = companies[0] if companies else None
    countries = await store.neighbours(owner_id, contact_id, link_kind="in_country", node_kind="country")
    if not countries and company:
        countries = await store.neighbours(owner_id, company["id"], link_kind="in_country", node_kind="country")
    return {"contact": contact, "company": company, "country": countries[0] if countries else None}


async def _lessons(owner_id: str, ctx: dict, vec: list[float]) -> list[dict]:
    """Lessons filed under this person, company or country, plus every 'everyone' lesson,
    each with its meaning similarity to the goal."""
    targets = [n["id"] for n in (ctx["contact"], ctx["company"], ctx["country"]) if n]
    rows = await db().fetch(
        f"""SELECT DISTINCT ON (n.id) {LESSON_COLS}, 1 - (n.embedding <=> $2) AS similarity
            FROM nodes n LEFT JOIN links l ON l.src = n.id AND l.kind = 'applies_to'
            WHERE n.owner_id = $1 AND n.kind = 'lesson' AND n.strength > 0 AND n.embedding IS NOT NULL
              AND ((n.scope IN ('person', 'company', 'country') AND l.dst = ANY($3::text[]))
                   OR n.scope = 'everyone')""",
        owner_id, vec, targets,
    )
    return [dict(r) for r in rows]


def _score(lesson: dict) -> float:
    strength_boost = 1 + 0.25 * (lesson["strength"] - 1)
    return SCOPE_WEIGHT[lesson["scope"]] * strength_boost * (0.6 + float(lesson["similarity"]))


def _text(ctx: dict, picked: list[dict]) -> str:
    heading = {
        "person": f"About {ctx['contact']['title']}",
        "company": f"About {ctx['company']['title']}" if ctx["company"] else "About their company",
        "country": f"Doing business in {ctx['country']['title']}" if ctx["country"] else "Their country",
        "everyone": "What works with everyone",
    }
    if not picked:
        return f"No lessons yet for {ctx['contact']['title']}. This conversation will teach the first ones."
    out = []
    for scope in SCOPE_ORDER:
        group = [l for l in picked if l["scope"] == scope]
        if not group:
            continue
        out.append(heading[scope])
        for l in group:
            tag = "Do" if l["lesson_type"] == "win" else "Avoid / fix"
            seen = f", confirmed by {l['strength']} sources" if l["strength"] > 1 else ""
            out.append(f"- [{tag}{seen}] {l['title']}")
        out.append("")
    return "\n".join(out).strip()


async def briefing(owner_id: str, contact_id: str, goal: str = "") -> dict:
    ctx = await _context(owner_id, contact_id)
    where = ", ".join(n["title"] for n in (ctx["company"], ctx["country"]) if n)
    query = goal.strip() or f"First sales conversation with {ctx['contact']['title']}" + (f" ({where})" if where else "")
    if ctx["contact"]["body"]:
        query += f"\nNotes: {ctx['contact']['body']}"
    vec = (await ai.embed([query]))[0]

    ranked = sorted(await _lessons(owner_id, ctx, vec), key=_score, reverse=True)[:MAX_LESSONS]
    # Present closest scopes first, strongest within each scope.
    ranked.sort(key=lambda l: (SCOPE_ORDER.index(l["scope"]), -_score(l)))
    lessons = [{
        "id": l["id"], "text": l["title"], "why": l["body"], "type": l["lesson_type"], "scope": l["scope"],
        "strength": l["strength"], "mood": l["mood"], "similarity": round(float(l["similarity"]), 3),
        "score": round(_score(l), 3), "source": (l["data"] or {}).get("source", "conversation"),
        "zh": (l["data"] or {}).get("zh"),
    } for l in ranked]
    return {
        "contact": {"id": ctx["contact"]["id"], "name": ctx["contact"]["title"]},
        "company": ctx["company"]["title"] if ctx["company"] else None,
        "country": ctx["country"]["title"] if ctx["country"] else None,
        "goal": goal,
        "lessons": lessons,
        "lesson_ids": [l["id"] for l in lessons],
        "text": _text(ctx, ranked),
    }


async def briefing_for(owner_id: str, *, contact: str, company: Optional[str] = None,
                       country: Optional[str] = None, goal: str = "") -> dict:
    """Briefing for someone who may not be in the playbook yet (they are added)."""
    people = await store.ensure_people(owner_id, country=country, company=company, contact=contact)
    return await briefing(owner_id, people["contact"]["id"], goal)
