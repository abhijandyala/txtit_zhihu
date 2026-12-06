"""The "Your company" hub: one node for the owner's own company, linked to every country it sells to,
so the playbook web is one connected picture around you instead of separate country clusters.

ensure_hub(owner) creates or refreshes it from the company profile and adds any missing sells_to links.
It runs whenever the graph is read and when the profile is saved, so it is always current.
"""
from typing import Optional

from company_profile import get_profile
from core import db
from playbook import store


async def ensure_hub(owner_id: str) -> Optional[dict]:
    profile = await get_profile(owner_id)
    title = (profile.company_name if profile and profile.company_name else "Your company")
    data = {"is_you": True, "company_name_zh": profile.company_name_zh if profile else "",
            "products": profile.products if profile else [], "city": profile.city if profile else ""}
    hub = await db().fetchrow("SELECT id, title, data FROM nodes WHERE owner_id = $1 AND kind = 'you' LIMIT 1", owner_id)
    if hub is None:
        node = await store.create_node(owner_id, "you", title, body="; ".join(data["products"]), data=data)
        hub_id = node["id"]
    else:
        hub_id = hub["id"]
        if hub["title"] != title or (hub["data"] or {}) != data:
            await store.update_node(owner_id, hub_id, title=title, body="; ".join(data["products"]), data=data)
    await db().execute(
        """INSERT INTO links (owner_id, src, dst, kind)
           SELECT $1, $2, c.id, 'sells_to' FROM nodes c
           WHERE c.owner_id = $1 AND c.kind = 'country'
           ON CONFLICT (src, dst, kind) DO NOTHING""", owner_id, hub_id)
    return {"id": hub_id, "title": title}
