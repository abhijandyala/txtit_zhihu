"""Dev check for scheduling + invites: run from backend/ with `.venv/bin/python -m scripts.check_schedule`.

Fixed "now" (Sat 5 Dec 2026, 22:00 UTC) so the expected days are known. Uses a fake transport for the invite and
parses the .ics with the icalendar library (installed in the venv for this check only).
"""
import asyncio
import base64
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import icalendar  # noqa: E402

from company_profile import DEMO_PROFILE, save_profile  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from outreach import inbox, schedule, understand  # noqa: E402,F401
from outreach import send as out  # noqa: E402
from playbook import store  # noqa: E402
from playbook.seed import seed_country  # noqa: E402

OWNER = "user_schedcheck"
NOW = datetime(2026, 12, 5, 22, 0, tzinfo=timezone.utc)
MADRID, SHANGHAI, DUBAI = ZoneInfo("Europe/Madrid"), ZoneInfo("Asia/Shanghai"), ZoneInfo("Asia/Dubai")
captured = []


async def fake(payload):
    captured.append(payload)
    return f"fake_{len(captured)}"


async def person(country, name, email):
    p = await store.ensure_people(OWNER, country=country, company=f"{name} Lighting", contact=f"{name} team")
    await store.update_node(OWNER, p["contact"]["id"], data={"email": email, "email_source": f"https://{name}.example/", "is_team": True})
    await store.update_node(OWNER, p["company"]["id"], data={"website": f"https://{name}.example/", "talking_point": "You supply hotels."})
    return p["contact"]["id"]


def check_window(slots, ctz, c_from, c_to):
    for s in slots:
        st = datetime.fromisoformat(s["start_utc"])
        c, o = st.astimezone(ctz), st.astimezone(SHANGHAI)
        assert c.weekday() < 5, f"weekend slot {c}"
        assert c_from <= c.strftime("%H:%M") and (c.hour * 60 + c.minute + 30) <= int(c_to[:2]) * 60 + int(c_to[3:]), c
        assert "09:00" <= o.strftime("%H:%M") <= "20:30", f"outside owner hours {o}"
        assert st > NOW


async def main() -> None:
    saved = {k: os.environ.get(k) for k in ("OUTREACH_TEST_TO", "RESEND_INBOUND_DOMAIN")}
    await init_db()
    try:
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await db().execute("INSERT INTO users (user_id, email) VALUES ($1, 'schedcheck@bridge.local')", OWNER)
        await save_profile(OWNER, DEMO_PROFILE)
        os.environ.update({"OUTREACH_TEST_TO": "owner-inbox@example.com", "RESEND_INBOUND_DOMAIN": "abc123.resend.app"})
        for c in ("Spain", "United Arab Emirates"):
            await seed_country(OWNER, c)

        es = await person("Spain", "Lumina", "ventas@lumina.es")
        p = await schedule.propose_slots(OWNER, es, now=NOW)
        print(f"SPAIN window {p['window_contact']} Madrid (rules {p['rules']}), owner {p['owner_hours']} Shanghai")
        for s in p["slots"]:
            print(f"  {s['contact_local']:38} = {s['owner_local']:32} | {s['owner_local_zh']}")
        assert len(p["slots"]) == 3
        check_window(p["slots"], MADRID, "09:00", "14:00")  # the only overlap with 09:00-21:00 Shanghai
        assert len({s["contact_local"][:10] for s in p["slots"]}) == 3, "one slot per day"

        ae = await person("United Arab Emirates", "Dunes", "info@dunes.ae")
        q = await schedule.propose_slots(OWNER, ae, now=NOW)
        print(f"\nUAE window {q['window_contact']} Dubai (rules {q['rules']})")
        for s in q["slots"]:
            print(f"  {s['contact_local']:38} = {s['owner_local']}")
        check_window(q["slots"], DUBAI, "09:00", "18:00")
        if 4 in q["rules"]["avoid_weekdays"]:
            assert all(datetime.fromisoformat(s["start_utc"]).astimezone(DUBAI).weekday() != 4 for s in q["slots"])
            print("  (a UAE lesson says avoid Fridays: no Friday slots)")

        # a "wants a call" reply: the suggested answer gets real times instead of {SLOTS}
        sent = await out.send(OWNER, (await out.create_draft(OWNER, ae))["id"], fake)
        r = await inbox.simulate_reply(OWNER, sent["id"], "Sounds interesting, happy to have a quick call next week. When suits you?")
        c = dict(await db().fetchrow("SELECT classification FROM messages WHERE id = $1", r["id"]))["classification"]
        draft = await out.get_message(OWNER, c["suggested_reply_id"])
        print(f"\nreply intent {c['intent']} -> suggested reply with times:\n  " + draft["body"].replace("\n", "\n  ")[:500])
        assert "{SLOTS}" not in draft["body"] + draft["body_en"] + draft["body_zh"] and "•" in draft["body"]

        # a reply naming Tuesday 17:00 Madrid -> a pending meeting, flagged outside the owner's hours (00:00 Shanghai)
        sent2 = await out.send(OWNER, (await out.create_draft(OWNER, es))["id"], fake)
        r2 = await inbox.simulate_reply(OWNER, sent2["id"], "Me interesa. ¿Podemos hablar el martes 8 de diciembre a las 17:00?")
        c2 = dict(await db().fetchrow("SELECT classification FROM messages WHERE id = $1", r2["id"]))["classification"]
        m = await schedule.get_meeting(OWNER, c2["meeting_id"])
        print(f"\nreply names a time -> pending meeting {m['contact_local']} = {m['owner_local']}, "
              f"outside your hours: {m['outside_hours']}, status {m['status']}")
        assert m["status"] == "pending" and m["outside_hours"]
        assert m["start_utc"].astimezone(MADRID).strftime("%a %H:%M") == "Tue 17:00"

        # book a slot inside both hours, confirm, and check the invite
        tue10 = datetime(2026, 12, 8, 10, 0, tzinfo=MADRID)
        b = await schedule.book(OWNER, es, tue10)
        assert not b["outside_hours"]
        n_before = len(captured)
        done = await schedule.confirm(OWNER, b["id"], transport=fake)
        payload = captured[n_before]
        att = payload["attachments"][0]
        raw = base64.b64decode(att["content"]).decode()
        cal = icalendar.Calendar.from_ical(raw)
        ev = cal.walk("VEVENT")[0]
        print(f"\ninvite sent to {payload['to']} subject {payload['subject']!r}")
        print(f"  attachment {att['filename']} ({att['content_type']}), METHOD {cal['METHOD']}")
        print(f"  DTSTART {ev['DTSTART'].dt} (UTC) = {ev['DTSTART'].dt.astimezone(MADRID):%a %H:%M} Madrid = "
              f"{ev['DTSTART'].dt.astimezone(SHANGHAI):%a %H:%M} Shanghai; DTEND {ev['DTEND'].dt:%H:%M}")
        print(f"  ATTENDEE {ev['ATTENDEE']}  ORGANIZER {ev['ORGANIZER']}  UID {ev['UID']}")
        assert str(cal["METHOD"]) == "REQUEST" and ev["DTSTART"].dt == tue10.astimezone(timezone.utc)
        assert (ev["DTEND"].dt - ev["DTSTART"].dt).total_seconds() == 1800
        assert str(ev["ATTENDEE"]).lower() == "mailto:owner-inbox@example.com", "test mode: the invite goes to your inbox"
        assert all(len(line.encode()) <= 75 for line in raw.split("\r\n")) and "\r\n" in raw and "\n" not in raw.replace("\r\n", "")
        assert done["status"] == "invited"
        try:
            await schedule.confirm(OWNER, b["id"], transport=fake)
            raise AssertionError("must refuse a second send")
        except out.SendRefused:
            pass
        print("All scheduling + invite checks passed")
    finally:
        for k, v in saved.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        await db().execute("DELETE FROM inbox_seen WHERE resend_id LIKE 'sim_%'")
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
