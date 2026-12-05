"""Dev check for merging lessons: run from backend/ with `.venv/bin/python -m scripts.check_merge`.

Uses fixed lessons (so the test is about merging, not writing) with real embeddings and the real AI judge,
then one full conversation end to end. A throwaway owner is created and deleted.
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import init_db, close_db, db  # noqa: E402
from playbook import store  # noqa: E402
from playbook.learn import Interaction, Learned, Lesson  # noqa: E402
from playbook.merge import learn_from, merge_learned  # noqa: E402
from playbook.samples import JAPAN_HESITANT  # noqa: E402

OWNER = "user_mergecheck"


def call(contact, company, country):
    return Interaction(text="(sample)", contact=contact, company=company, country=country)


def learned(*lessons):
    return Learned(mood="hesitant", summary="(sample)", lessons=[
        Lesson(type=t, scope=s, text=x, why="(sample)", mood="hesitant") for t, s, x in lessons])


async def country_lessons(country):
    node = await store.find_by_title(OWNER, "country", country)
    return [n for n in await store.neighbours(OWNER, node["id"], link_kind="applies_to") if n["kind"] == "lesson"]


async def main() -> None:
    await init_db()
    try:
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await db().execute("INSERT INTO users (user_id, email) VALUES ($1, 'mergecheck@bridge.local')", OWNER)

        # 1. First Japanese call teaches a country rule.
        r1 = await merge_learned(OWNER, call("Kenji Tanaka", "Osaka Lumina Trading", "Japan"), learned(
            ("rule", "country", "Allow time for internal consensus and offer a follow-up with the buying team "
                                "instead of pressing for a commitment on the first call.")))
        print("call 1:", len(r1["created"]), "created")
        assert len(r1["created"]) == 1

        # 2. A different Japanese contact teaches the same thing in other words, plus something personal.
        r2 = await merge_learned(OWNER, call("Hiroshi Sato", "Kyoto Light Works", "Japan"), learned(
            ("rule", "country", "In Japan, give the buying group time to agree and suggest a second meeting "
                                "with the whole team rather than pushing for an order right away."),
            ("win", "person", "Quote prices to Sato in yen; he compared offers faster that way.")))
        japan = await country_lessons("Japan")
        print("call 2:", len(r2["strengthened"]), "strengthened,", len(r2["created"]), "created;",
              "Japan lessons:", [(n["title"][:40], n["strength"]) for n in japan])
        assert len(r2["strengthened"]) == 1 and len(r2["created"]) == 1
        assert len(japan) == 1 and japan[0]["strength"] == 2, "same lesson must strengthen, not duplicate"

        # 3. A third call contradicts it.
        r3 = await merge_learned(OWNER, call("Aiko Yamada", "Nagoya Electric Supply", "Japan"), learned(
            ("rule", "country", "Push Japanese buyers for an order on the first call; urgency closes deals faster.")))
        japan = {n["id"]: n for n in await country_lessons("Japan")}
        old = japan[r1["created"][0]["id"]]
        print("call 3:", len(r3["weakened"]), "weakened,", len(r3["created"]), "created; old strength", old["strength"])
        assert len(r3["weakened"]) == 1 and old["strength"] == 1, "a contradiction must weaken the old lesson"
        assert len(r3["created"]) == 1, "the contradicting lesson is kept as newer evidence"

        # 4. The same advice for another country is NOT merged with Japan's.
        r4 = await merge_learned(OWNER, call("María López", "Lumen Ibérica", "Spain"), learned(
            ("rule", "country", "Allow time for internal consensus and offer a follow-up with the buying team "
                                "instead of pressing for a commitment on the first call.")))
        assert len(r4["created"]) == 1 and not r4["strengthened"], "lessons only merge within the same target"
        print("call 4: Spain lesson kept separate from Japan's")

        # 5. Links: each interaction is about its contact; evidence is recorded on the lesson.
        tanaka = await store.find_by_title(OWNER, "contact", "Kenji Tanaka")
        about = await store.neighbours(OWNER, tanaka["id"], link_kind="about")
        assert [n["kind"] for n in about] == ["interaction"]
        evidence = (await store.get_node(OWNER, old["id"]))["data"]["evidence"]
        assert [e["effect"] for e in evidence] == ["taught", "confirms", "contradicts"]
        print("links and evidence trail OK:", [e["effect"] for e in evidence])

        # 6. One real conversation, end to end (writer + merge).
        r6 = await learn_from(OWNER, Interaction(**JAPAN_HESITANT))
        print(f"end to end: mood={r6['mood']}; created={len(r6['created'])}, "
              f"strengthened={len(r6['strengthened'])}, weakened={len(r6['weakened'])}")
        for n in r6["created"] + r6["strengthened"]:
            print(f"   [{n['lesson_type']} | {n['scope']} | strength {n['strength']}] {n['title']}")
        g = await store.graph(OWNER)
        print(f"graph: {len(g['nodes'])} nodes, {len(g['links'])} links")
        print("All merge checks passed")
    finally:
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
