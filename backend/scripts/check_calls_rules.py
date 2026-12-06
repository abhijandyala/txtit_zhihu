"""Dev check for Card 4.1: the calls table and may_call. Run from backend/ with
`.venv/bin/python -m scripts.check_calls_rules`. No AI, no calls placed; uses its own throwaway user.

Contacts: booked (a meeting), asked (replied "call me"), cold (only emailed), blocked (said stop), no phone.
Checks live mode, test mode with and without CALL_TEST_TO, and browser/rehearsal.
"""
import asyncio
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from calls.rules import may_call, phone_key  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from outreach.send import block  # noqa: E402
from playbook import store  # noqa: E402

OWNER = "user_callrules"
MINE = "+14155550123"  # a fake number; nothing is dialled here
WORK = datetime(2026, 12, 8, 10, 0, tzinfo=timezone.utc)  # Tue 11:00 in Madrid: inside their hours


async def person(name, phone, email):
    p = await store.ensure_people(OWNER, country="Spain", company=f"{name} SL", contact=f"{name} team")
    await store.update_node(OWNER, p["contact"]["id"], data={"email": email, "phone": phone})
    return p["contact"]["id"]


async def message(contact, direction, intent=None, frm=""):
    await db().execute(
        """INSERT INTO messages (id, owner_id, contact_id, direction, status, from_email, classification)
           VALUES ($1, $2, $3, $4, $5, $6, $7)""",
        f"msg_{uuid.uuid4().hex[:10]}", OWNER, contact, direction, "received" if direction == "in" else "sent", frm,
        {"intent": intent} if intent else {})


def expect(d, allowed, to=None, contains=""):
    ok = d.allowed == allowed and (to is None or d.to_number == to) and contains.lower() in d.reason.lower()
    print(f"  {'ok ' if ok else 'BAD'} {d.channel:9} allowed={d.allowed!s:5} to={d.to_number or '-':14} "
          f"consent={d.consent or '-':22} | {d.reason}")
    assert ok, d


async def main() -> None:
    await init_db()
    try:
        cols = {r["column_name"] for r in await db().fetch(
            "SELECT column_name FROM information_schema.columns WHERE table_name = 'calls'")}
        need = {"id", "owner_id", "contact_id", "channel", "status", "language", "voice", "model", "twilio_sid",
                "started_at", "ended_at", "duration_s", "transcript", "summary", "summary_zh", "outcome",
                "briefing_lesson_ids", "learned", "meeting_id", "error"}
        assert need <= cols, f"calls table is missing {need - cols}"
        print(f"calls table: {len(cols)} columns, all card fields present")

        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await db().execute("INSERT INTO users (user_id, email) VALUES ($1, 'callrules@bridge.local')", OWNER)
        booked = await person("Booked", "+34911000001", "hola@booked.example")
        asked = await person("Asked", "+34911000002", "info@asked.example")
        cold = await person("Cold", "+34911000003", "info@cold.example")
        stop = await person("Stopped", "+34911000004", "ventas@stopped.example")
        nophone = await person("Nophone", "", "info@nophone.example")
        await db().execute(
            """INSERT INTO meetings (id, owner_id, contact_id, start_utc, end_utc, status, title, contact_tz, owner_tz, ics_uid)
               VALUES ('mtg_rules', $1, $2, now() + interval '2 days', now() + interval '2 days 30 minutes',
                       'pending', 'Intro call', 'Europe/Madrid', 'Asia/Shanghai', 'uid-rules')""", OWNER, booked)
        await message(asked, "out")
        await message(asked, "in", "wants_call", "info@asked.example")
        await message(cold, "out")
        await message(stop, "out")
        await message(stop, "in", "stop", "ventas@stopped.example")
        await block(OWNER, "ventas@stopped.example", "said stop")
        await message(nophone, "in", "proposes_time", "info@nophone.example")

        # a row in the new table, with its JSON defaults
        await db().execute("INSERT INTO calls (id, owner_id, contact_id, channel) VALUES ('call_rules', $1, $2, 'phone')",
                           OWNER, booked)
        row = await db().fetchrow("SELECT status, test_mode, transcript, learned FROM calls WHERE id = 'call_rules'")
        assert row["status"] == "queued" and row["transcript"] == [] and row["learned"] == {}, dict(row)

        print("\nlive mode (OUTREACH_TEST_MODE=false):")
        os.environ["OUTREACH_TEST_MODE"] = "false"
        expect(await may_call(OWNER, booked, now=WORK), True, "+34911000001", "meeting")
        expect(await may_call(OWNER, asked, now=WORK), True, "+34911000002", "asked for a call")
        expect(await may_call(OWNER, cold, now=WORK), False, "", "haven't agreed")
        expect(await may_call(OWNER, stop, now=WORK), False, "", "do-not-contact")
        expect(await may_call(OWNER, nophone, now=WORK), False, "", "no usable phone")
        await block(OWNER, phone_key("+34 911 000 001"), "owner blocked the number")
        expect(await may_call(OWNER, booked, now=WORK), False, "", "do-not-contact")
        await db().execute("DELETE FROM do_not_contact WHERE owner_id = $1 AND email LIKE 'tel:%'", OWNER)

        print("\ntest mode, CALL_TEST_TO set:")
        os.environ["OUTREACH_TEST_MODE"] = "true"
        os.environ["CALL_TEST_TO"] = MINE
        expect(await may_call(OWNER, booked), True, MINE, "rings your phone")
        expect(await may_call(OWNER, cold), True, MINE, "rings your phone")
        expect(await may_call(OWNER, stop), False, "", "do-not-contact")

        print("\ntest mode, CALL_TEST_TO empty:")
        os.environ["CALL_TEST_TO"] = ""
        expect(await may_call(OWNER, booked), False, "", "CALL_TEST_TO")

        print("\nbrowser and rehearsal (any mode, any contact):")
        os.environ["OUTREACH_TEST_MODE"] = "false"
        expect(await may_call(OWNER, stop, "browser"), True, "", "always")
        expect(await may_call(OWNER, cold, "rehearsal"), True, "", "always")
        expect(await may_call(OWNER, "node_nope", "phone"), False, "", "no such contact")
        print("\nCARD 4.1 CHECK PASSED")
    finally:
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
