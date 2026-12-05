"""Dev check for receiving replies: run from backend/ with `.venv/bin/python -m scripts.check_inbox`.

Fake Resend listings exercise matching, quote stripping and de-duplication; then one REAL call to Resend's
received-email list proves the API works with our key (it only reads).
"""
import asyncio
import os
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from company_profile import DEMO_PROFILE, save_profile  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from outreach import inbox  # noqa: E402
from outreach import send as out  # noqa: E402
from playbook import store  # noqa: E402

OWNER = "user_inboxcheck"


async def main() -> None:
    # quote stripping
    assert inbox.new_text("Sí, me interesa.\n\nEl lun, 7 dic 2026 a las 10:00, Li Wei <x@y.com> escribió:\n> Estimado equipo") == "Sí, me interesa."
    assert inbox.new_text("Not now, maybe Q2.\nOn Mon, Dec 7, 2026 at 10:00 AM Li Wei wrote:\n> hi") == "Not now, maybe Q2."
    assert inbox.new_text("> old\nNew line\nSent from my iPhone") == "New line"
    assert inbox.new_text(inbox.html_to_text("<p>Yes, Tuesday works.</p><blockquote>old stuff</blockquote>")) == "Yes, Tuesday works."
    print("quote stripping OK (Spanish, English, '>' lines, Sent from…, HTML blockquote)")

    saved = {k: os.environ.get(k) for k in ("OUTREACH_TEST_TO", "RESEND_INBOUND_DOMAIN")}
    await init_db()
    try:
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await db().execute("INSERT INTO users (user_id, email) VALUES ($1, 'inboxcheck@bridge.local')", OWNER)
        await save_profile(OWNER, DEMO_PROFILE)
        os.environ.update({"OUTREACH_TEST_TO": "owner-inbox@example.com", "RESEND_INBOUND_DOMAIN": "abc123.resend.app"})

        async def sent_to(name, email):
            p = await store.ensure_people(OWNER, country="Spain", company=f"{name} SL", contact=f"{name} team")
            await store.update_node(OWNER, p["contact"]["id"], data={"email": email, "email_source": f"https://{name}.es/", "is_team": True})
            await store.update_node(OWNER, p["company"]["id"], data={"website": f"https://{name}.es/", "talking_point": "You sell LED panels."})
            d = await out.create_draft(OWNER, p["contact"]["id"])
            pid = str(uuid.uuid4())

            async def t(payload):
                return pid
            return await out.send(OWNER, d["id"], t), p["contact"]["id"]

        a, a_contact = await sent_to("lumina", "ventas@lumina.es")
        b, _ = await sent_to("brillo", "info@brillo.es")
        c, _ = await sent_to("claro", "hola@claro.es")
        token = a["reply_to"].split("+")[1].split("@")[0]

        fake = {
            "e1": {"id": "e1", "from": "Owner <owner-inbox@example.com>", "to": [f"reply+{token}@abc123.resend.app"],
                   "subject": f"Re: {a['subject']}", "created_at": "2026-12-05T21:00:00Z",
                   "text": "Me interesa. ¿Podemos hablar el martes a las 17:00?\n\nEl sáb, 5 dic 2026, Li Wei escribió:\n> Estimado equipo…"},
            "e2": {"id": "e2", "from": "news@spam.example", "to": ["hello@abc123.resend.app"], "subject": "Newsletter",
                   "created_at": "2026-12-05T21:01:00Z", "text": "Big sale"},
            "e3": {"id": "e3", "from": "x@y.com", "to": ["other@abc123.resend.app"], "subject": "Re: something",
                   "created_at": "2026-12-05T21:02:00Z", "html": "<p>Not now, maybe in Q2.</p><blockquote>old</blockquote>",
                   "headers": {"in-reply-to": f"<{b['provider_id']}@resend.dev>"}},
            "e4": {"id": "e4", "from": "y@z.com", "to": ["misc@abc123.resend.app"], "created_at": "2026-12-05T21:03:00Z",
                   "subject": f"RE: {c['subject']}", "text": "No gracias."},
        }
        handled = []

        async def handler(owner, msg):
            handled.append(msg["id"])
        inbox.REPLY_HANDLERS.append(handler)

        async def list_fn():
            return {"data": [{k: v for k, v in e.items() if k in ("id", "from", "to", "subject", "created_at")} for e in fake.values()]}

        async def get_fn(rid):
            return fake[rid]

        new = await inbox.check_inbox(list_fn, get_fn)
        by_reply = {m["in_reply_to"]: m for m in new}
        print(f"\nfirst check: {len(new)} replies stored (of 4 received; 1 newsletter unmatched)")
        for label, orig in (("token address", a), ("In-Reply-To header", b), ("subject 'RE:'", c)):
            m = by_reply[orig["id"]]
            print(f"  matched by {label:18} -> {m['body']!r}")
        assert len(new) == 3 and set(by_reply) == {a["id"], b["id"], c["id"]}
        assert by_reply[a["id"]]["body"] == "Me interesa. ¿Podemos hablar el martes a las 17:00?"
        assert by_reply[b["id"]]["body"] == "Not now, maybe in Q2."
        assert by_reply[a["id"]]["contact_id"] == a_contact and by_reply[a["id"]]["sent_at"] is not None
        assert len(handled) == 3, "reply handlers run once per stored reply"

        again = await inbox.check_inbox(list_fn, get_fn)
        assert again == [] and len(handled) == 3, "each Resend email is processed once"
        print("second check: nothing new (each email processed once, newsletter not retried)")

        sim = await inbox.simulate_reply(OWNER, c["id"], "Sí, el jueves me va bien.")
        assert sim["in_reply_to"] == c["id"] and sim["direction"] == "in"
        thread = await out.thread(OWNER, a_contact)
        print(f"simulated reply stored on its thread; Lumina thread: {[(m['direction'], m['status']) for m in thread]}")

        os.environ.update({k: v for k, v in saved.items() if v is not None})
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
        real = await inbox.check_inbox()
        print(f"\nREAL Resend received-email list: OK, {len(real)} new replies matched (read-only)")
        print("All inbox checks passed")
    finally:
        inbox.REPLY_HANDLERS.clear()
        await db().execute("DELETE FROM inbox_seen WHERE resend_id IN ('e1','e2','e3','e4') OR resend_id LIKE 'sim_%'")
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
