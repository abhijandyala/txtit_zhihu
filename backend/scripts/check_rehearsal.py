"""Dev check for Card 4.6: a Japan rehearsal, start to finish. Run from backend/ with
`.venv/bin/python -m scripts.check_rehearsal`. Takes 1-3 minutes (two live voice sessions) and a few cents.

Through the real routes (in-process, as the demo user):
  POST /api/calls/rehearse for a Japanese contact -> runs on its own -> GET /api/calls/{id} until it ends.
Checks: 1-3 minutes, both sides in Japanese, every line has English (and Chinese), the agent opened with the
disclosure, the persona is the cautious Japanese buyer.
Then the transcript is learned from as practice: new lessons are marked source "practice" and no real (Zhihu or
conversation) lesson changes strength. The test contact, its company and anything learned are removed afterwards.
"""
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx  # noqa: E402

from core import close_db, db, init_db  # noqa: E402
from playbook import store  # noqa: E402
from playbook.learn import Interaction  # noqa: E402
from playbook.merge import learn_from  # noqa: E402
from playbook.seed import seed_country  # noqa: E402
from scripts.check_bridge import JA  # noqa: E402
from server import app  # noqa: E402

OWNER = "user_demo"


async def main() -> None:
    await init_db()
    made: list[str] = []
    try:
        await seed_country(OWNER, "Japan")
        people = await store.ensure_people(OWNER, country="Japan", company="Rehearsal Shoji", contact="Rehearsal team")
        contact, company = people["contact"]["id"], people["company"]["id"]
        made += [contact, company]
        await store.update_node(OWNER, contact, data={"is_team": True})
        await store.update_node(OWNER, company, data={"summary": "Lighting wholesaler for business hotels in Tokyo.",
                                                      "talking_point": "You supply lighting for business hotels in Tokyo."})
        real_before = {r["id"]: r["strength"] for r in await db().fetch(
            "SELECT id, strength FROM nodes WHERE owner_id = $1 AND kind = 'lesson' AND coalesce(data->>'source', '') <> 'practice'",
            OWNER)}

        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test/api", timeout=60) as c:
            assert (await c.post("/auth/demo", params={"shared": 1})).status_code == 200
            print("personas:", (await c.get("/calls/personas")).json()["personas"])
            started = (await c.post("/calls/rehearse", json={"contact_id": contact})).json()
            print(f"rehearsal {started['id']} started")
            t0 = time.monotonic()
            while True:
                call = (await c.get(f"/calls/{started['id']}")).json()
                if call["status"] in ("completed", "failed") and call["transcript"] and "en" in call["transcript"][0]:
                    break
                if call["status"] == "failed" or time.monotonic() - t0 > 300:
                    break
                await asyncio.sleep(2)

        print(f"\nstatus={call['status']} duration={call['duration_s']}s outcome={call['outcome'] or '-'} "
              f"persona={call['persona']} error={call['error']}")
        for l in call["transcript"]:
            who = "Bridge" if l["who"] == "agent" else "Buyer "
            print(f"  {l['t']:5.1f}s {who}: {l['text']}\n                 EN: {l.get('en', '')}")
        lines = call["transcript"]
        agent = [l for l in lines if l["who"] == "agent"]
        buyer = [l for l in lines if l["who"] == "them"]
        assert call["status"] == "completed" and not call["error"], call["error"]
        assert 45 <= call["duration_s"] <= 200, f"1-2 minutes (with slack): {call['duration_s']}s"
        assert len(agent) >= 3 and len(buyer) >= 2, "a real back-and-forth"
        assert "AI" in agent[0]["text"] and "文字起こし" in agent[0]["text"], "opens with the disclosure"
        long = [l for l in lines if len(l["text"]) > 6]
        assert all(JA.search(l["text"]) for l in long), "both sides speak Japanese"
        assert all(l.get("en") and l.get("zh") for l in lines), "every line has English and Chinese"
        assert "Sato" in call["persona"] and "Japan" in call["persona"]

        print("\nlearning from it as practice…")
        text = "\n".join(f"{'Caller (us)' if l['who'] == 'agent' else 'Buyer'}: {l['text']}" for l in lines)
        learned = await learn_from(OWNER, Interaction(text=text, channel="call", source="practice", contact="Rehearsal team",
                                                       company="Rehearsal Shoji", country="Japan", outcome=call["outcome"]))
        made.append(learned["interaction"]["id"])
        made += [n["id"] for n in learned["created"]]
        print(f"  created {len(learned['created'])}: " + "; ".join(n["title"] for n in learned["created"]))
        print(f"  strengthened {len(learned['strengthened'])}, weakened {len(learned['weakened'])}")
        assert learned["created"] or learned["strengthened"] or learned["weakened"] is not None
        assert all((n["data"] or {}).get("source") == "practice" for n in learned["created"]), "marked from practice"
        assert all((n["data"] or {}).get("source") == "practice" for n in learned["strengthened"]), "only practice lessons grow"
        real_after = {r["id"]: r["strength"] for r in await db().fetch(
            "SELECT id, strength FROM nodes WHERE owner_id = $1 AND id = ANY($2::text[])", OWNER, list(real_before))}
        assert real_after == real_before, "practice never changes a real lesson's strength"
        print("  real lessons unchanged; new ones marked 'practice'")
        print("\nCARD 4.6 CHECK PASSED")
    finally:
        if made:
            await db().execute("DELETE FROM nodes WHERE owner_id = $1 AND id = ANY($2::text[])", OWNER, made)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
