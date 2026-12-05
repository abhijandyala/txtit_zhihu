"""HTTP routes for the playbook. Every route needs a signed-in owner and only touches their own data."""
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

import ai
import zhihu
from core import get_current_user, logger
from playbook import store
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
async def get_graph(user=Depends(get_current_user)):
    g = await store.graph(user["user_id"])
    return {"nodes": [_brief_node(n) for n in g["nodes"]], "links": g["links"]}


@router.get("/nodes/{node_id}", summary="One node with its neighbours and links")
async def get_node(node_id: str, user=Depends(get_current_user)):
    node = await store.get_node(user["user_id"], node_id)
    if not node:
        raise HTTPException(status_code=404, detail="Not found")
    neighbours = await store.neighbours(user["user_id"], node_id)
    return {"node": node, "neighbours": [_brief_node(n) for n in neighbours],
            "links": await store.links_of(user["user_id"], node_id)}


class InteractionIn(BaseModel):
    text: str = Field(min_length=20, max_length=60_000)
    channel: Literal["call", "email"] = "call"
    contact: Optional[str] = Field(None, max_length=120)
    company: Optional[str] = Field(None, max_length=160)
    country: Optional[str] = Field(None, max_length=80)
    outcome: Optional[str] = Field(None, max_length=1_000)


@router.post("/interactions", summary="Add a conversation: write lessons and merge them into the playbook")
async def add_interaction(body: InteractionIn, user=Depends(get_current_user)):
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
