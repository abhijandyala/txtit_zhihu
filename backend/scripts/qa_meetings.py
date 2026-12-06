"""QA card 7.23: the meetings flow. In-process against bridge_qa (real reply understanding; fake email transport, nothing
delivered).  source scripts/qa_env.sh && cd backend && .venv/bin/python -m scripts.qa_meetings

  1. a reply proposes a time → a pending meeting → the owner confirms → the invite (with the .ics) goes out → the
     meeting shows on the contact, in the Contacts list, on Today (that day) and as call consent
  2. two proposals from one contact: confirming one leaves the other pending and confirmable
  3. a meeting booked during a call (the agent's book_meeting tool), for a Los Angeles buyer: same path, LA time
  4. Today's "meetings" follow the owner's own date at the edges (23:30 and 00:30 Shanghai)
"""
import asyncio
import base64
import os
import uuid
from datetime import datetime, timezone

from scripts.qa_common import add_cost, log_case, new_bug

from calls.brain import run_tool  # noqa: E402
from calls.rules import consent  # noqa: E402
from company_profile import DEMO_PROFILE, save_profile  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from outreach import inbox, schedule, send, understand  # noqa: E402,F401  (understand books proposed times)
from owner import today  # noqa: E402
from playbook import store  # noqa: E402

CARD = "7.23"
U = lambda *a: datetime(*a, tzinfo=timezone.utc)  # noqa: E731
delivered: list[dict] = []


async def recorder(payload: dict) -> str:
    delivered.append(payload)
    return f"fake_{uuid.uuid4().hex[:10]}"


async def contact(o: str, name: str, country: str, email: str, town: str = "") -> str:
    p = await store.ensure_people(o, country=country, company=f"{name} (QA)", contact=f"{name} buyer")
    await store.update_node(o, p["contact"]["id"], data={"email": email, "email_source": "https://x.example/"})
    if town:
        await store.update_node(o, p["company"]["id"], data={"city": town})
    return p["contact"]["id"]


async def first_email(o: str, cid: str, to: str) -> str:
    mid = f"m_{uuid.uuid4().hex[:12]}"
    await db().execute("""INSERT INTO messages (id, owner_id, contact_id, direction, status, kind, language, subject, body,
                                               real_to_email, to_email, reply_token, sent_at)
                          VALUES ($1, $2, $3, 'out', 'sent', 'email', 'Spanish', 'Paneles LED 2700K para hoteles',
                                  'Hola, fabricamos paneles LED…', $4, 'owner-inbox@qa.example', $5, now() - interval '1 day')""",
                       mid, o, cid, to, uuid.uuid4().hex[:16])
    return mid


def ics_of(payload: dict) -> str:
    att = (payload.get("attachments") or [{}])[0]
    return base64.b64decode(att.get("content", "")).decode() if att else ""


async def where_it_shows(o: str, cid: str, mid: str, day_now: datetime) -> dict:
    on_contact = any(m["id"] == mid for m in await schedule.meetings_for(o, cid))
    label = ((await send.summary(o))["contacts"].get(cid) or {}).get("meeting")
    f = await today.facts(o, now=day_now)
    return {"contact": on_contact, "list": label, "today": any(m["id"] == mid for m in f["meetings"]),
            "today_invites": any(m["id"] == mid for m in f["needs_you"]["invites"]), "consent": await consent(o, cid)}


async def main() -> None:
    await init_db()
    o = "user_" + uuid.uuid4().hex[:12]
    await db().execute("INSERT INTO users (user_id, email, name) VALUES ($1, $2, 'QA meetings')", o, f"{o}@qa.example")
    await save_profile(o, DEMO_PROFILE)
    os.environ.update({"OUTREACH_TEST_MODE": "true", "OUTREACH_TEST_TO": "owner-inbox@qa.example",
                       "RESEND_INBOUND_DOMAIN": "reply.qa.example", "OUTREACH_DRY_RUN": "false"})
    failed = []

    def check(label, expected, actual, ok):
        log_case(CARD, label, expected, actual, ok)
        if not ok:
            failed.append(label)

    try:
        print("== 1 reply proposes a time → pending → confirm → invite")
        a = await contact(o, "Iluminación Turia", "Spain", "compras@turia.example")
        first = await first_email(o, a, "compras@turia.example")
        reply = await inbox.simulate_reply(o, first, "Gracias. ¿Podemos hablar por teléfono el martes 15 de diciembre a las 10:00?")
        k = await db().fetchval("SELECT classification FROM messages WHERE id = $1", reply["id"])
        mid = (k or {}).get("meeting_id")
        m = await schedule.get_meeting(o, mid) if mid else None
        check("reply 'martes 15 de diciembre a las 10:00' (Madrid)", "intent proposes_time; a pending meeting Tue 15 Dec 10:00 Madrid = 09:00 UTC",
              f"intent {(k or {}).get('intent')}; meeting {m and m['status']} {m and m['start_utc'].isoformat()} ({m and m['contact_local']} = {m and m['owner_local']}), from the reply {m and m['from_message_id'] == reply['id']}",
              bool(m) and m["status"] == "pending" and m["start_utc"] == U(2026, 12, 15, 9) and m["from_message_id"] == reply["id"])
        before = await where_it_shows(o, a, mid, U(2026, 12, 7, 2)) if m else {}
        check("pending: where it shows", "on the contact, 'agreed' in the list, in Today's invites to approve, counts as call consent",
              before, bool(before) and before["contact"] and before["list"] == "pending" and before["today_invites"]
              and before["consent"] == "a meeting is agreed")
        n0 = len(delivered)
        c = await schedule.confirm(o, mid, transport=recorder)
        pl = delivered[n0] if len(delivered) > n0 else {}
        ics = ics_of(pl)
        check("owner confirms → the invite goes out", "status invited; one email to the test inbox with a .ics at 20261215T090000Z",
              f"status {c['status']}; {len(delivered) - n0} sent to {pl.get('to')}, subject {str(pl.get('subject'))[:60]!r}, "
              f".ics DTSTART {'20261215T090000Z' if 'DTSTART:20261215T090000Z' in ics else 'missing/wrong'}",
              c["status"] == "invited" and len(delivered) == n0 + 1 and "DTSTART:20261215T090000Z" in ics)
        after = await where_it_shows(o, a, mid, U(2026, 12, 15, 0, 30))  # 08:30 Beijing on the day
        day_before = await where_it_shows(o, a, mid, U(2026, 12, 14, 0, 30))
        check("invited: where it shows", "on the contact, 'booked' in the list, on Today that day only, consent 'booked', no longer to approve",
              f"{after}; the day before on Today: {day_before['today']}",
              after["contact"] and after["list"] == "invited" and after["today"] and not after["today_invites"]
              and after["consent"] == "a meeting is booked" and not day_before["today"])
        again = ""
        try:
            await schedule.confirm(o, mid, transport=recorder)
        except send.SendRefused as e:
            again = str(e)
        check("confirm the same meeting twice", "refused, nothing sent twice", again or "sent again", bool(again))

        print("== 2 two proposals for one contact")
        b = await contact(o, "Luz Levante", "Spain", "ventas@levante.example")
        first = await first_email(o, b, "ventas@levante.example")
        r1 = await inbox.simulate_reply(o, first, "Podemos hablar el miércoles 16 de diciembre a las 11:00.")
        r2 = await inbox.simulate_reply(o, first, "Perdón, mejor también os propongo el jueves 17 de diciembre a las 16:00, como prefiráis.")
        ids = [((await db().fetchval("SELECT classification FROM messages WHERE id = $1", r["id"])) or {}).get("meeting_id") for r in (r1, r2)]
        ms = [await schedule.get_meeting(o, x) for x in ids if x]
        check("two replies, two proposed times", "two pending meetings: Wed 16 11:00 and Thu 17 16:00 Madrid",
              [f"{x['status']} {x['contact_local']}" for x in ms],
              len(ms) == 2 and all(x["status"] == "pending" for x in ms)
              and {x["start_utc"] for x in ms} == {U(2026, 12, 16, 10), U(2026, 12, 17, 15)})
        if len(ms) == 2:
            await schedule.confirm(o, ms[0]["id"], transport=recorder)
            m1, m2 = await schedule.get_meeting(o, ms[0]["id"]), await schedule.get_meeting(o, ms[1]["id"])
            f = await today.facts(o, now=U(2026, 12, 7, 2))
            still = [x["id"] for x in f["needs_you"]["invites"] if x["contact"]["id"] == b]
            n0 = len(delivered)
            await schedule.confirm(o, ms[1]["id"], transport=recorder)
            m2b = await schedule.get_meeting(o, ms[1]["id"])
            check("confirm the first, then the second", "first invited; second still pending and on Today; then confirmable, both invited",
                  f"after the first: {m1['status']} / {m2['status']}, Today asks about {len(still)} ({still == [ms[1]['id']]}); "
                  f"after the second: {m2b['status']}, {len(delivered) - n0} invite sent; the first still {(await schedule.get_meeting(o, ms[0]['id']))['status']}",
                  m1["status"] == "invited" and m2["status"] == "pending" and still == [ms[1]["id"]] and m2b["status"] == "invited"
                  and len(delivered) == n0 + 1)

        print("== 3 booked during a call (Los Angeles buyer)")
        la = await contact(o, "Pacific Lighting", "United States", "buy@pacific.example", town="Los Angeles, CA")
        call_id = f"k_{uuid.uuid4().hex[:10]}"
        await db().execute("INSERT INTO calls (id, owner_id, contact_id, channel, status) VALUES ($1, $2, $3, 'phone', 'in_progress')",
                           call_id, o, la)
        res = await run_tool(o, la, call_id, "book_meeting", {"start": "2026-12-16T17:00", "minutes": 30})
        cm = await schedule.get_meeting(o, res.get("meeting_id")) if res.get("ok") else None
        linked = await db().fetchval("SELECT meeting_id FROM calls WHERE id = $1", call_id)
        check("book_meeting during a call: 'Wed 16 Dec 17:00' for a Los Angeles buyer",
              "pending at 17:00 LA = 01:00 UTC Thu, linked to the call, inside our hours (09:00 Beijing)",
              f"{res}; {cm and cm['start_utc'].isoformat()} ({cm and cm['contact_local']} = {cm and cm['owner_local']}), linked {linked == (cm or {}).get('id')}",
              bool(cm) and cm["start_utc"] == U(2026, 12, 17, 1) and cm["contact_tz"] == "America/Los_Angeles"
              and linked == cm["id"] and not cm["outside_hours"])
        if cm:
            s = await where_it_shows(o, la, cm["id"], U(2026, 12, 7, 2))
            n0 = len(delivered)
            await schedule.confirm(o, cm["id"], transport=recorder)
            on_day = await where_it_shows(o, la, cm["id"], U(2026, 12, 17, 0, 30))  # 08:30 Beijing, Thu 17
            check("call-booked meeting: shows and confirms like the others",
                  "contact + Today invites + consent while pending; invite sent; on Today on Thu 17 (Beijing)",
                  f"pending {s}; {len(delivered) - n0} invite; on the day {on_day['today']}",
                  s["contact"] and s["today_invites"] and s["consent"] == "a meeting is agreed" and len(delivered) == n0 + 1 and on_day["today"])
        bad = await run_tool(o, la, call_id, "book_meeting", {"start": "2025-01-01T10:00"})
        check("book_meeting with a past date", "an error the agent hears, nothing booked", bad, "error" in bad)

        print("== 4 Today at the owner's date edges")
        e = await contact(o, "Edge Co", "Spain", "info@edge.example")
        times = {"Tue 15 00:10 Beijing": U(2026, 12, 14, 16, 10), "Tue 15 23:45 Beijing": U(2026, 12, 15, 15, 45),
                 "Wed 16 00:15 Beijing": U(2026, 12, 15, 16, 15)}
        made = {}
        for name, t in times.items():
            mm = await schedule.book(o, e, t)
            await db().execute("UPDATE meetings SET status = 'invited' WHERE id = $1", mm["id"])
            made[mm["id"]] = name
        for now_label, now, want in [("23:30 Tue 15 Beijing", U(2026, 12, 15, 15, 30), {"Tue 15 00:10 Beijing", "Tue 15 23:45 Beijing"}),
                                     ("00:30 Wed 16 Beijing", U(2026, 12, 15, 16, 30), {"Wed 16 00:15 Beijing"})]:
            f = await today.facts(o, now=now)
            got = {made[m["id"]] for m in f["meetings"] if m["id"] in made}
            check(f"Today at {now_label}", sorted(want), f"date {f['date']}; meetings {sorted(got)}", got == want)

        bug = None if not failed else new_bug("P1", "Meetings flow broken", "qa_meetings.py", "every case passes", ", ".join(failed), CARD)
        log_case(CARD, "meetings flow overall", "every case passes", failed or "all passed", not failed, bug)
        add_cost(CARD, 0.10, "3 reply classifications + suggested replies + lessons")
    finally:
        os.environ.update({"OUTREACH_TEST_TO": "", "RESEND_INBOUND_DOMAIN": "", "OUTREACH_DRY_RUN": "true"})
        await db().execute("DELETE FROM users WHERE user_id = $1", o)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
