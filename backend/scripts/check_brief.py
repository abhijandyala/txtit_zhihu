"""Dev check for briefings: run from backend/ with `.venv/bin/python -m scripts.check_brief`.

Builds a small playbook (fixed lessons + one real conversation), then briefs a NEW Japanese contact.
A throwaway owner is created and deleted.
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import init_db, close_db, db  # noqa: E402
from playbook import store  # noqa: E402
from playbook.brief import briefing, briefing_for  # noqa: E402
from playbook.learn import Interaction, Learned, Lesson  # noqa: E402
from playbook.merge import learn_from, merge_learned  # noqa: E402
from playbook.samples import JAPAN_HESITANT  # noqa: E402

OWNER = "user_briefcheck"


async def add(contact, company, country, *lessons):
    await merge_learned(OWNER, Interaction(text="(sample)", contact=contact, company=company, country=country),
                        Learned(mood="neutral", summary="(sample)", lessons=[
                            Lesson(type=t, scope=s, text=x, why="(sample)", mood="neutral") for t, s, x in lessons]))


async def main() -> None:
    await init_db()
    try:
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await db().execute("INSERT INTO users (user_id, email) VALUES ($1, 'briefcheck@bridge.local')", OWNER)

        # The playbook so far: a real Japan call, plus a few fixed lessons elsewhere.
        real = await learn_from(OWNER, Interaction(**JAPAN_HESITANT))
        japan_lessons = [n for n in real["created"] if n["scope"] == "country"]
        assert japan_lessons, "the Tanaka call should teach a Japan country lesson"
        await add("María López", "Lumen Ibérica", "Spain",
                  ("rule", "country", "Offer late-afternoon call times when scheduling with contacts in Spain."))
        await add("Khalid Al Mansoori", "Al Noor Building Supplies", "United Arab Emirates",
                  ("win", "everyone", "Offer a short video demo followed by free samples when a buyer cares about design."))
        await add("Kenji Tanaka", "Osaka Lumina Trading", "Japan",
                  ("rule", "person", "Call Kenji only after 3pm Osaka time; mornings are his team meetings."))

        # A NEW Japanese contact at a NEW company.
        b = await briefing_for(OWNER, contact="Yuki Mori", company="Sapporo Light Co.", country="Japan",
                               goal="First call to introduce our LED panels and get a sample request")
        print(b["text"], "\n")
        for l in b["lessons"]:
            print(f"   {l['scope']:8} strength={l['strength']} sim={l['similarity']} score={l['score']}  {l['text'][:70]}")

        texts = [l["text"] for l in b["lessons"]]
        assert any(l["id"] in b["lesson_ids"] for l in japan_lessons), "must include the lesson from the Tanaka call"
        assert not any("Spain" in t for t in texts), "Spain's lessons must not leak into a Japan briefing"
        assert not any("Kenji" in t for t in texts), "Tanaka's personal lessons must not reach another person"
        assert any(l["scope"] == "everyone" for l in b["lessons"]), "everyone-lessons are included"
        assert len(b["lessons"]) <= 8 and b["lesson_ids"] == [l["id"] for l in b["lessons"]]
        print("\nNew Japanese contact gets the Tanaka lesson, nothing from Spain or Kenji's personal notes")

        # Tanaka himself gets his personal lesson first.
        tanaka = await store.find_by_title(OWNER, "contact", "Kenji Tanaka")
        bt = await briefing(OWNER, tanaka["id"], goal="Follow-up call with his team")
        assert bt["lessons"][0]["scope"] == "person" and "Kenji" in bt["lessons"][0]["text"]
        print("Tanaka's own briefing leads with his personal lesson:", bt["lessons"][0]["text"][:60])

        # A lesson weakened to 0 is left out.
        await store.update_node(OWNER, japan_lessons[0]["id"], strength=0)
        b0 = await briefing_for(OWNER, contact="Yuki Mori", company="Sapporo Light Co.", country="Japan")
        assert japan_lessons[0]["id"] not in b0["lesson_ids"]
        print("A lesson contradicted down to 0 drops out of briefings")
        print("All briefing checks passed")
    finally:
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
