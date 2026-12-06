"""HTTP routes for the playbook. Every route needs a signed-in owner and only touches their own data."""
from typing import Literal, Optional

from fastapi import APIRouter, Request, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

import ai
import zhihu
from core import get_current_user, logger
from playbook import usage, store
from playbook.brief import briefing, briefing_for
from playbook.export import export_vault
from playbook.learn import Interaction
from playbook.merge import learn_from
from playbook.seed import seed_country

router = APIRouter(prefix="/api/playbook", tags=["playbook"])

GRAPH_BODY_CHARS = 280
HEAVY_DATA = ("zhida_answer",)  # left out of the web view; the node route returns it


def _brief_node(n: dict) -> dict:
    """A node as the web view needs it: short body, no heavy fields."""
    data = {k: v for k, v in (n.get("data") or {}).items() if k not in HEAVY_DATA}
    body = n.get("body") or ""
    return {**n, "data": data, "body": body[:GRAPH_BODY_CHARS] + ("…" if len(body) > GRAPH_BODY_CHARS else "")}


def _lesson_out(n: dict) -> dict:
    return {"id": n["id"], "text": n["title"], "type": n["lesson_type"], "scope": n["scope"],
            "strength": n["strength"], "mood": n["mood"]}


@router.get("/graph", summary="All nodes and links for the web view")
async def get_graph(request: Request, user=Depends(get_current_user)):
    from playbook.hub import ensure_hub
    await ensure_hub(user["user_id"])  # the "Your company" node in the middle of the web
    g = await store.graph(user["user_id"])
    nodes = [_brief_node(n) for n in g["nodes"]]
    from zh import wants_zh, zh_many  # contacts' roles in Chinese (the Contacts list and the web's labels)
    roles = {} if not wants_zh(request) else await zh_many([(n["data"] or {}).get("role", "") or n.get("body", "") for n in nodes if n["kind"] == "contact"])
    for n in nodes:
        r = ((n["data"] or {}).get("role", "") or (n.get("body") or "")) if n["kind"] == "contact" else ""
        if r and r.strip() in roles:
            n["data"]["role_zh"] = roles[r.strip()]
    return {"nodes": nodes, "links": g["links"]}


@router.get("/nodes/{node_id}", summary="One node with its neighbours and links")
async def get_node(node_id: str, request: Request, user=Depends(get_current_user)):
    node = await store.get_node(user["user_id"], node_id)
    if not node:
        raise HTTPException(status_code=404, detail="Not found")
    neighbours = await store.neighbours(user["user_id"], node_id)
    from playbook.todo import names, todo_reason
    from zh import wants_zh, zh_many
    timeline = await usage.timeline(user["user_id"], node) if node["kind"] == "lesson" else []
    d = node.get("data") or {}
    fields = {"why": d.get("why") or (node.get("body") if node["kind"] == "lesson" else ""), "summary": d.get("summary"),
              "outcome": d.get("outcome")}
    want = [v for v in fields.values() if isinstance(v, str)] + [e.get("quote", "") for e in timeline if e["type"] != "used"]
    zh = await zh_many(want) if wants_zh(request) else {}  # AI-written English, in Chinese for 中文 mode (cached)
    node["data"] = {**d, **{f"{k}_zh": zh[v.strip()] for k, v in fields.items() if isinstance(v, str) and v.strip() in zh}}
    if node["kind"] == "country" and d.get("zhida_answer") and not wants_zh(request):  # Zhida's Chinese, in English
        from zh import en_one
        node["data"]["zhida_answer_en"] = await en_one(d["zhida_answer"])
    for e in timeline:
        if e["type"] != "used" and (e.get("quote") or "").strip() in zh:
            e["quote_zh"] = zh[e["quote"].strip()]
    return {"node": node, "neighbours": [_brief_node(n) for n in neighbours],
            "links": await store.links_of(user["user_id"], node_id),
            "todo": todo_reason(node, await names(user["user_id"])), "timeline": timeline}


@router.get("/moments", summary="Learning moments: lessons taught in one conversation and applied in a later one")
async def get_moments(limit: int = 3, user=Depends(get_current_user)):
    return {"moments": await usage.moments(user["user_id"], max(1, min(10, limit)))}


class RewriteIn(BaseModel):
    text: str = Field(min_length=10, max_length=400)
    zh: str = Field("", max_length=200)


@router.post("/nodes/{node_id}/rewrite", summary="Suggest a reusable version of a to-do style lesson (nothing changes yet)")
async def suggest_rewrite(node_id: str, user=Depends(get_current_user)):
    from playbook.todo import suggest_rewrite as suggest
    import guard
    await guard.take(user["user_id"], "ai_draft")
    node = await store.get_node(user["user_id"], node_id)
    if not node or node["kind"] != "lesson":
        raise HTTPException(status_code=404, detail="Lesson not found")
    return await suggest(user["user_id"], node)


@router.post("/nodes/{node_id}/rewrite/accept", summary="Save the rewritten lesson (keeps its evidence and the old wording)")
async def accept_rewrite(node_id: str, body: RewriteIn, user=Depends(get_current_user)):
    from playbook.todo import apply_rewrite
    node = await store.get_node(user["user_id"], node_id)
    if not node or node["kind"] != "lesson":
        raise HTTPException(status_code=404, detail="Lesson not found")
    return await apply_rewrite(user["user_id"], node, body.text, body.zh)


class InteractionIn(BaseModel):
    text: str = Field(min_length=20, max_length=60_000)
    channel: Literal["call", "email"] = "call"
    contact: Optional[str] = Field(None, max_length=120)
    company: Optional[str] = Field(None, max_length=160)
    country: Optional[str] = Field(None, max_length=80)
    outcome: Optional[str] = Field(None, max_length=1_000)


@router.post("/interactions", summary="Add a conversation: write lessons and merge them into the playbook")
async def add_interaction(body: InteractionIn, user=Depends(get_current_user)):
    import guard
    await guard.take(user["user_id"], "ai_draft")
    clean = lambda v: (v or "").strip() or None  # noqa: E731
    it = Interaction(text=body.text, channel=body.channel, contact=clean(body.contact),
                     company=clean(body.company), country=clean(body.country), outcome=clean(body.outcome))
    try:
        r = await learn_from(user["user_id"], it)
    except ai.AIError as e:
        raise HTTPException(status_code=502, detail=f"The AI couldn't read this conversation: {e}")
    return {
        "interaction_id": r["interaction"]["id"],
        "mood": r["mood"],
        "summary": r["summary"],
        "created": [_lesson_out(n) for n in r["created"]],
        "strengthened": [_lesson_out(n) for n in r["strengthened"]],
        "weakened": [_lesson_out(n) for n in r["weakened"]],
    }


@router.get("/briefing", summary="What the playbook knows before contacting someone")
async def get_briefing(
    contact_id: Optional[str] = None,
    contact: Optional[str] = Query(None, max_length=120, description="Name, for someone not in the playbook yet"),
    company: Optional[str] = Query(None, max_length=160),
    country: Optional[str] = Query(None, max_length=80),
    goal: str = Query("", max_length=500),
    user=Depends(get_current_user),
):
    try:
        if contact_id:
            return await briefing(user["user_id"], contact_id, goal)
        if contact:
            return await briefing_for(user["user_id"], contact=contact, company=company, country=country, goal=goal)
    except LookupError:
        raise HTTPException(status_code=404, detail="Contact not found")
    raise HTTPException(status_code=422, detail="Give contact_id, or a contact name (plus company and country)")


class SeedIn(BaseModel):
    countries: list[str] = Field(min_length=1, max_length=8)
    force: bool = False


@router.post("/seed-countries", summary="Starter lessons for countries from Chinese exporters on Zhihu")
async def seed_countries(body: SeedIn, user=Depends(get_current_user)):
    import guard
    await guard.take(user["user_id"], "ai_draft", len([c for c in body.countries if c.strip()]))
    out = []
    for name in body.countries:  # one at a time: Zhihu rate-limits bursts
        name = name.strip()
        if not name:
            continue
        try:
            r = await seed_country(user["user_id"], name, force=body.force)
            out.append({"country": r["country"], "skipped": r["skipped"],
                        "created": [_lesson_out(n) for n in r["created"]],
                        "strengthened": [_lesson_out(n) for n in r["strengthened"]]})
        except (zhihu.ZhihuError, ai.AIError) as e:
            logger.warning(f"seed {name} failed: {e}")
            out.append({"country": name, "error": str(e)})
    return {"results": out}


@router.get("/export", summary="Download the playbook as an Obsidian vault (.zip of markdown notes)")
async def export(user=Depends(get_current_user)):
    data, filename = await export_vault(user["user_id"], user.get("name") or "")
    return Response(content=data, media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})
