"""Small async helpers over the nodes and links tables. Every call is scoped to one owner."""
import uuid
from typing import Any, Optional, Sequence

from core import db
from playbook.schema import LINK_KINDS, NODE_KINDS

# Columns returned to callers (the embedding is left out: it is large and only used in SQL).
NODE_COLS = ("id, owner_id, kind, title, body, data, mood, strength, scope, lesson_type, "
             "created_at, updated_at")
_UPDATABLE = {"title", "body", "data", "mood", "strength", "scope", "lesson_type", "embedding"}


def _new_id() -> str:
    return f"n_{uuid.uuid4().hex[:16]}"


def _row(r) -> Optional[dict]:
    return dict(r) if r else None


async def create_node(owner_id: str, kind: str, title: str, *, body: str = "", data: Optional[dict] = None,
                      mood: Optional[str] = None, strength: int = 1, scope: Optional[str] = None,
                      lesson_type: Optional[str] = None, embedding: Optional[Sequence[float]] = None) -> dict:
    if kind not in NODE_KINDS:
        raise ValueError(f"Unknown node kind: {kind}")
    r = await db().fetchrow(
        f"""INSERT INTO nodes (id, owner_id, kind, title, body, data, mood, strength, scope, lesson_type, embedding)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11) RETURNING {NODE_COLS}""",
        _new_id(), owner_id, kind, title.strip(), body, data or {}, mood, strength, scope, lesson_type,
        list(embedding) if embedding is not None else None,
    )
    return dict(r)


async def get_node(owner_id: str, node_id: str) -> Optional[dict]:
    return _row(await db().fetchrow(f"SELECT {NODE_COLS} FROM nodes WHERE owner_id = $1 AND id = $2",
                                    owner_id, node_id))


async def list_nodes(owner_id: str, kind: Optional[str] = None) -> list[dict]:
    if kind:
        rows = await db().fetch(f"SELECT {NODE_COLS} FROM nodes WHERE owner_id = $1 AND kind = $2 ORDER BY created_at",
                                owner_id, kind)
    else:
        rows = await db().fetch(f"SELECT {NODE_COLS} FROM nodes WHERE owner_id = $1 ORDER BY created_at", owner_id)
    return [dict(r) for r in rows]


async def update_node(owner_id: str, node_id: str, **fields: Any) -> Optional[dict]:
    bad = set(fields) - _UPDATABLE
    if bad:
        raise ValueError(f"Can't update: {', '.join(sorted(bad))}")
    if not fields:
        return await get_node(owner_id, node_id)
    names = list(fields)
    sets = ", ".join(f"{n} = ${i + 3}" for i, n in enumerate(names))
    values = [list(v) if n == "embedding" and v is not None else v for n, v in fields.items()]
    r = await db().fetchrow(
        f"UPDATE nodes SET {sets}, updated_at = now() WHERE owner_id = $1 AND id = $2 RETURNING {NODE_COLS}",
        owner_id, node_id, *values,
    )
    return _row(r)


async def add_link(owner_id: str, src: str, dst: str, kind: str) -> None:
    """Link two nodes. Adding the same link twice does nothing."""
    if kind not in LINK_KINDS:
        raise ValueError(f"Unknown link kind: {kind}")
    await db().execute(
        """INSERT INTO links (owner_id, src, dst, kind)
           SELECT $1, $2, $3, $4
           WHERE EXISTS (SELECT 1 FROM nodes WHERE id = $2 AND owner_id = $1)
             AND EXISTS (SELECT 1 FROM nodes WHERE id = $3 AND owner_id = $1)
           ON CONFLICT (src, dst, kind) DO NOTHING""",
        owner_id, src, dst, kind,
    )


async def links_of(owner_id: str, node_id: str) -> list[dict]:
    rows = await db().fetch(
        "SELECT src, dst, kind FROM links WHERE owner_id = $1 AND (src = $2 OR dst = $2) ORDER BY id",
        owner_id, node_id,
    )
    return [dict(r) for r in rows]


async def neighbours(owner_id: str, node_id: str, link_kind: Optional[str] = None,
                     node_kind: Optional[str] = None) -> list[dict]:
    """Nodes linked to this one in either direction, each with the link's kind and direction."""
    rows = await db().fetch(
        f"""SELECT {", ".join("n." + c.strip() for c in NODE_COLS.split(","))}, l.kind AS link_kind,
                   CASE WHEN l.src = $2 THEN 'out' ELSE 'in' END AS direction
            FROM links l JOIN nodes n ON n.id = CASE WHEN l.src = $2 THEN l.dst ELSE l.src END
            WHERE l.owner_id = $1 AND (l.src = $2 OR l.dst = $2)
              AND ($3::text IS NULL OR l.kind = $3) AND ($4::text IS NULL OR n.kind = $4)
            ORDER BY l.id""",
        owner_id, node_id, link_kind, node_kind,
    )
    return [dict(r) for r in rows]


async def find_by_title(owner_id: str, kind: str, title: str) -> Optional[dict]:
    return _row(await db().fetchrow(
        f"""SELECT {NODE_COLS} FROM nodes WHERE owner_id = $1 AND kind = $2 AND lower(title) = lower($3)
            ORDER BY created_at LIMIT 1""",
        owner_id, kind, title.strip(),
    ))


async def find_or_create(owner_id: str, kind: str, title: str, **fields: Any) -> dict:
    """Get the country / company / contact with this name, or create it."""
    found = await find_by_title(owner_id, kind, title)
    return found or await create_node(owner_id, kind, title, **fields)


async def ensure_people(owner_id: str, *, country: Optional[str] = None, company: Optional[str] = None,
                        contact: Optional[str] = None) -> dict[str, Optional[dict]]:
    """Find or create the country, company and contact named, and link them:
    contact --works_at--> company --in_country--> country, and contact --in_country--> country."""
    c_country = await find_or_create(owner_id, "country", country) if country else None
    c_company = await find_or_create(owner_id, "company", company) if company else None
    c_contact = await find_or_create(owner_id, "contact", contact) if contact else None
    if c_contact and c_company:
        await add_link(owner_id, c_contact["id"], c_company["id"], "works_at")
    if c_company and c_country:
        await add_link(owner_id, c_company["id"], c_country["id"], "in_country")
    if c_contact and c_country:
        await add_link(owner_id, c_contact["id"], c_country["id"], "in_country")
    return {"country": c_country, "company": c_company, "contact": c_contact}


async def graph(owner_id: str) -> dict[str, list[dict]]:
    """Every node and link of one owner, for the web view."""
    nodes = await list_nodes(owner_id)
    links = await db().fetch("SELECT src, dst, kind FROM links WHERE owner_id = $1 ORDER BY id", owner_id)
    return {"nodes": nodes, "links": [dict(r) for r in links]}
