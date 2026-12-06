"""Lessons that are really one-off to-dos.

A lesson filed for a whole country (or everyone) should be advice for ANY buyer there. One that names a specific
company, person or email address ("Send Ishigaki Denzai the catalogue") is a to-do for one buyer, not a lesson.
todo_reason() spots them; suggest_rewrite() asks the AI for a reusable version (English + Chinese); apply_rewrite()
saves the owner's accepted text, keeps the evidence and the old wording, and updates the meaning search.
"""
import re
from typing import Optional

from pydantic import BaseModel

import ai
from core import db
from discover.naming import short_name
from playbook import store

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
GENERIC = {"team", "hotel", "hotels", "group", "lighting", "electric", "electrical", "company", "japan", "spain"}


async def names(owner_id: str) -> list[str]:
    """Company and person names in this playbook (and short company names), longest first."""
    rows = await db().fetch("SELECT kind, title FROM nodes WHERE owner_id = $1 AND kind IN ('company', 'contact')", owner_id)
    out = set()
    for r in rows:
        t = r["title"]
        if r["kind"] == "contact" and t.endswith(" team"):
            t = t[:-5]
        for n in {t, short_name(t)} if r["kind"] == "company" else {t}:
            n = n.strip()
            if len(n) >= 4 and n.lower() not in GENERIC:
                out.add(n)
    return sorted(out, key=len, reverse=True)


def todo_reason(node: dict, known: list[str]) -> Optional[str]:
    if node.get("kind") != "lesson" or node.get("scope") not in ("country", "everyone"):
        return None
    text = node.get("title") or ""
    if EMAIL.search(text):
        return "it names an email address"
    low = text.lower()
    for n in known:
        if re.search(r"(?<![\w])" + re.escape(n.lower()) + r"(?![\w])", low) if n.isascii() else n in text:
            return f"it names {n}"
    return None


class Rewrite(BaseModel):
    text: str
    zh: str
    why: str


SYSTEM = """A sales playbook lesson was written as a one-off to-do for one buyer. Rewrite it as reusable advice for
ANY buyer the lesson is filed under ({scope}). Keep what was learned (the behaviour, the documents, the timing),
drop company names, people's names, email addresses, and dates or deadlines that belong to that one buyer (their
"January review", "the 20th"). One sentence starting with the action ("Offer…", "Send…",
"Ask…", "Avoid…"). Also give zh: the same advice as one short sentence in Simplified Chinese, and why: one short
sentence on what you changed."""


async def suggest_rewrite(owner_id: str, node: dict) -> dict:
    country = None
    if node.get("scope") == "country":
        targets = await store.neighbours(owner_id, node["id"], link_kind="applies_to", node_kind="country")
        country = targets[0]["title"] if targets else None
    scope = f"every buyer in {country}" if country else "every buyer, anywhere"
    r = await ai.ask_json(SYSTEM.format(scope=scope), f"LESSON: {node['title']}\nWHY IT WAS LEARNED: {node.get('body') or ''}",
                          Rewrite)
    return {"text": r.text.strip(), "zh": r.zh.strip(), "why": r.why.strip(), "scope": scope}


async def apply_rewrite(owner_id: str, node: dict, text: str, zh: str) -> dict:
    data = dict(node.get("data") or {})
    data.setdefault("rewritten_from", node["title"])
    data["zh"] = zh.strip() or data.get("zh", "")
    vec = (await ai.embed([text]))[0]
    return await store.update_node(owner_id, node["id"], title=text.strip(), data=data, embedding=vec)
