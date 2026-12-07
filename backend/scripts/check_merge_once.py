"""One conversation moves an existing lesson at most once (found on the live site: a call wrote two lessons that both
matched the Japan PSE lesson, so it was strengthened twice and listed twice as "Stronger").
Run from backend/:  .venv/bin/python -m scripts.check_merge_once      (local database, no AI calls)

  1. two "same" lessons from one conversation -> the old lesson goes +1, listed once
  2. a "same" then an "opposite" lesson -> +1 only, and the contradicting lesson is still saved as new
  3. the next conversation can strengthen it again
"""
import asyncio
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import ai  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from playbook import merge, store  # noqa: E402
from playbook.learn import Interaction, Learned, Lesson  # noqa: E402

OWNER = f"user_check_merge_{uuid.uuid4().hex[:6]}"


def lesson(text: str, kind: str = "win") -> Lesson:
    return Lesson(type=kind, scope="country", text=text, why="test", mood="formal")


async def main() -> None:
    await init_db()
    await db().execute("INSERT INTO users (user_id, email, name) VALUES ($1, $2, 'merge check')", OWNER, f"{OWNER}@test.local")
    try:
        people = await store.ensure_people(OWNER, country="Japan")
        old = await store.create_node(OWNER, "lesson", "Send the catalogue, test reports and PSE status in one email.",
                                      scope="country", lesson_type="win", embedding=[0.1] * 1536, data={"evidence": []})
        await store.add_link(OWNER, old["id"], people["country"]["id"], "applies_to")

        async def fake_embed(texts):
            return [[0.1] * 1536 for _ in texts]
        verdicts = []

        async def fake_judge(new, candidates):
            rel = verdicts.pop(0)
            return (candidates[0] if candidates and rel != "different" else None), rel
        ai.embed, merge._judge = fake_embed, fake_judge
        it = Interaction(text="call text", channel="call", country="Japan")

        verdicts[:] = ["same", "same"]
        r = await merge.merge_learned(OWNER, it, Learned(mood="formal", summary="s", lessons=[lesson("A"), lesson("B")]))
        s1 = (await store.get_node(OWNER, old["id"]))["strength"]
        print(f"[1] two matching lessons: strength {old['strength']} -> {s1}, listed {len(r['strengthened'])}x, new {len(r['created'])}")
        assert s1 == old["strength"] + 1 and len(r["strengthened"]) == 1 and not r["created"]

        verdicts[:] = ["same", "opposite"]
        r = await merge.merge_learned(OWNER, it, Learned(mood="formal", summary="s", lessons=[lesson("C"), lesson("D", "rule")]))
        s2 = (await store.get_node(OWNER, old["id"]))["strength"]
        print(f"[2] same + opposite: strength {s1} -> {s2}, weakened {len(r['weakened'])}, new {[n['title'] for n in r['created']]}")
        assert s2 == s1 + 1 and not r["weakened"] and [n["title"] for n in r["created"]] == ["D"]

        verdicts[:] = ["same"]
        await merge.merge_learned(OWNER, it, Learned(mood="formal", summary="s", lessons=[lesson("E")]))
        s3 = (await store.get_node(OWNER, old["id"]))["strength"]
        print(f"[3] next conversation: strength {s2} -> {s3}")
        assert s3 == s2 + 1
        print("\nMERGE-ONCE CHECK PASSED")
    finally:
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
