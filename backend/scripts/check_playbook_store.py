"""Dev check for the playbook store: run from backend/ with `.venv/bin/python -m scripts.check_playbook_store`.

Creates a throwaway owner, builds country -> company -> contact, reads the links back,
checks find-or-create doesn't duplicate, stores and reads an embedding, then deletes everything.
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import init_db, close_db, db  # noqa: E402
from playbook import store  # noqa: E402
from playbook.schema import EMBED_DIM  # noqa: E402

OWNER = "user_storecheck"


async def main() -> None:
    await init_db()
    try:
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await db().execute("INSERT INTO users (user_id, email, name) VALUES ($1, $2, 'Store check')",
                           OWNER, "storecheck@bridge.local")

        made = await store.ensure_people(OWNER, country="Japan", company="Osaka Lighting Co.", contact="Tanaka")
        again = await store.ensure_people(OWNER, country="japan", company="Osaka Lighting Co.", contact="Tanaka")
        assert made["contact"]["id"] == again["contact"]["id"], "find_or_create duplicated the contact"
        assert made["country"]["id"] == again["country"]["id"], "country name match should ignore case"

        contact_links = await store.neighbours(OWNER, made["contact"]["id"])
        print("Tanaka links:", [(n["link_kind"], n["direction"], n["kind"], n["title"]) for n in contact_links])
        assert {(n["link_kind"], n["title"]) for n in contact_links} == {
            ("works_at", "Osaka Lighting Co."), ("in_country", "Japan")}

        japan_links = await store.neighbours(OWNER, made["country"]["id"], link_kind="in_country")
        print("In Japan:", sorted(n["title"] for n in japan_links))
        assert sorted(n["title"] for n in japan_links) == ["Osaka Lighting Co.", "Tanaka"]

        lesson = await store.create_node(
            OWNER, "lesson", "Offer a follow-up with their team instead of pushing for a yes",
            scope="country", lesson_type="rule", mood="hesitant", data={"why": "They decide as a group"},
            embedding=[0.01] * EMBED_DIM)
        await store.add_link(OWNER, lesson["id"], made["country"]["id"], "applies_to")
        await store.add_link(OWNER, lesson["id"], made["country"]["id"], "applies_to")  # no duplicate
        stronger = await store.update_node(OWNER, lesson["id"], strength=lesson["strength"] + 1)
        assert stronger["strength"] == 2 and stronger["data"]["why"] == "They decide as a group"
        vec = await db().fetchval("SELECT embedding FROM nodes WHERE id = $1", lesson["id"])
        assert len(vec.to_list()) == EMBED_DIM

        g = await store.graph(OWNER)
        print(f"Graph: {len(g['nodes'])} nodes, {len(g['links'])} links")
        assert len(g["nodes"]) == 4 and len(g["links"]) == 4

        other = await store.get_node("user_someone_else", lesson["id"])
        assert other is None, "another owner must not see this node"
        print("All store checks passed")
    finally:
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)  # nodes and links cascade
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
