"""Dev check for Card 5.9. Run from backend/: .venv/bin/python -m scripts.check_polish   (one ~2 minute rehearsal)

  1. a Japan rehearsal: no agent line is a filler that announces an action ("let me organise this…"), the agent never
     remarks on the day/hour, the call closes itself after the agent's goodbye, and the buyer's facts become notes
  2. a browser call that never connects is marked failed after 2 minutes
  3. a draft with a [confirm …] placeholder can't be sent until it's filled in
A throwaway user, removed at the end.
"""
import asyncio
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import ai  # noqa: E402
from calls import rehearsal  # noqa: E402
from calls.browser import fail_stuck  # noqa: E402
from company_profile import DEMO_PROFILE, save_profile  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from outreach import send as out  # noqa: E402
from playbook import store  # noqa: E402
from playbook.seed import seed_country  # noqa: E402

OWNER = "user_polishcheck"


async def main() -> None:
    await init_db()
    try:
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await db().execute("INSERT INTO users (user_id, email) VALUES ($1, 'polish@bridge.local')", OWNER)
        await save_profile(OWNER, DEMO_PROFILE.model_copy(update={"daily_briefing": False}))
        await seed_country(OWNER, "Japan")
        p = await store.ensure_people(OWNER, country="Japan", company="Polish Shoji", contact="Polish Shoji team")
        contact = p["contact"]["id"]
        await store.update_node(OWNER, contact, data={"is_team": True, "email": "info@polish.example"})

        print("[1] a Japan rehearsal")
        started = await rehearsal.start_rehearsal(OWNER, contact, max_turns=5)
        while True:
            c = dict(await db().fetchrow("SELECT * FROM calls WHERE id = $1", started["id"]))
            if c["processed_at"] or c["status"] == "failed":
                break
            await asyncio.sleep(4)
        agent = [l for l in c["transcript"] if l["who"] == "agent"]
        fillers, remarks = [], []
        for l in agent:
            text = l.get("en") or l["text"]
            if await ai.quick_yes_no("Is this line ONLY a filler that announces what the speaker is about to do (e.g. "
                                     "'let me check', 'let me organise this', 'one moment, I'll note that') without "
                                     "saying anything to the listener?", text):
                fillers.append(text)
            if await ai.quick_yes_no("Does the speaker remark on or apologise for the day or time of the call "
                                     "(weekend, early morning, late)?", text):
                remarks.append(text)
        for l in c["transcript"]:
            print(f"    {l['t']:5.1f}s {'Bridge' if l['who'] == 'agent' else 'Buyer '}: {(l.get('en') or l['text'])[:120]}")
        print(f"    {c['duration_s']}s, outcome {c['outcome']}; filler lines: {fillers or 'none'}; remarks on the day: {remarks or 'none'}")
        print(f"    notes from the transcript: {[n['fact'] for n in c['notes']][:4]}")
        last = agent[-1].get("en") or agent[-1]["text"]
        said_bye = await ai.quick_yes_no("Does this line end the phone call with a goodbye or farewell?", last)
        print(f"    the agent's last line says goodbye: {said_bye}")
        assert c["status"] == "completed" and not fillers and not remarks and said_bye and c["notes"]

        print("\n[2] a browser call that never connects")
        stuck = f"call_{uuid.uuid4().hex[:10]}"
        await db().execute("""INSERT INTO calls (id, owner_id, contact_id, channel, status, created_at)
                              VALUES ($1, $2, $3, 'browser', 'queued', now() - interval '3 minutes')""", stuck, OWNER, contact)
        fresh = f"call_{uuid.uuid4().hex[:10]}"
        await db().execute("INSERT INTO calls (id, owner_id, contact_id, channel, status) VALUES ($1, $2, $3, 'browser', 'queued')",
                           fresh, OWNER, contact)
        n = await fail_stuck()
        rows = {r["id"]: r for r in await db().fetch("SELECT id, status, error FROM calls WHERE id = ANY($1::text[])", [stuck, fresh])}
        print(f"    swept {n}: 3-minute-old -> {rows[stuck]['status']} ({rows[stuck]['error']}); 10-second-old -> {rows[fresh]['status']}")
        assert rows[stuck]["status"] == "failed" and rows[fresh]["status"] == "queued"

        print("\n[3] a draft with a placeholder")
        fu = c.get("follow_up_id")
        mid = fu or f"m_{uuid.uuid4().hex[:10]}"
        if not fu:
            await db().execute("""INSERT INTO messages (id, owner_id, contact_id, direction, status, subject, body, real_to_email)
                                  VALUES ($1, $2, $3, 'out', 'draft', 'Materials', 'PSE status: [confirm PSE status for Japan]', 'info@polish.example')""",
                               mid, OWNER, contact)
        body = (await out.get_message(OWNER, mid))["body"]
        print(f"    draft contains: {[x for x in out.PLACEHOLDER.findall(body)]}")
        try:
            await out.send(OWNER, mid, transport=out.dry_run_transport)
            raise AssertionError("sent with a placeholder")
        except out.SendRefused as e:
            print(f"    send -> refused: {e}")
        await out.edit_draft(OWNER, mid, body=out.PLACEHOLDER.sub("PSE marking is confirmed for these models", body))
        import os
        os.environ.update({"OUTREACH_TEST_TO": "test-inbox@example.com", "OUTREACH_DRY_RUN": "true"})
        sent = await out.send(OWNER, mid, transport=out.dry_run_transport)
        print(f"    filled in -> {sent['status']} (dry run)")
        assert sent["status"] == "sent"
        print("\nCARD 5.9 CHECK PASSED")
    finally:
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
