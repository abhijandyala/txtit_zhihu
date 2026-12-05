"""Dev check for approve-and-send rules: run from backend/ with `.venv/bin/python -m scripts.check_send [--real]`.

Uses a FAKE transport (nothing leaves the machine) to check test-mode rerouting, the reply-to token and every
refusal rule. With --real and OUTREACH_TEST_TO + RESEND_INBOUND_DOMAIN set in backend/.env, it also sends ONE real
test email through Resend to OUTREACH_TEST_TO (your own inbox).
"""
import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from company_profile import DEMO_PROFILE, save_profile  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from outreach import send as out  # noqa: E402
from playbook import store  # noqa: E402
from settings import settings  # noqa: E402

OWNER = "user_sendcheck"
REAL = "--real" in sys.argv
sent: list[dict] = []


async def fake_transport(payload: dict) -> str:
    sent.append(payload)
    return f"fake_{len(sent)}"


async def failing_transport(payload: dict) -> str:
    raise RuntimeError("network down")


async def contact(name: str, email: str) -> str:
    p = await store.ensure_people(OWNER, country="Spain", company=f"{name} SL", contact=f"{name} team")
    await store.update_node(OWNER, p["company"]["id"], data={"website": f"https://{name.lower()}.es/",
                                                             "summary": "Lighting distributor in Spain.",
                                                             "talking_point": "You sell LED panels to hotels."})
    await store.update_node(OWNER, p["contact"]["id"], data={"email": email, "email_source": f"https://{name.lower()}.es/contacto",
                                                             "is_team": True})
    return p["contact"]["id"]


async def refused(coro, words: str) -> str:
    try:
        await coro
    except out.SendRefused as e:
        assert words.lower() in str(e).lower(), f"expected '{words}' in: {e}"
        return str(e)
    raise AssertionError(f"should have been refused ({words})")


async def main() -> None:
    saved_env = {k: os.environ.get(k) for k in ("OUTREACH_TEST_MODE", "OUTREACH_TEST_TO", "RESEND_INBOUND_DOMAIN", "OUTREACH_DAILY_LIMIT")}
    real_test_to, real_inbound = settings.outreach_test_to, settings.resend_inbound_domain
    await init_db()
    try:
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await db().execute("INSERT INTO users (user_id, email) VALUES ($1, 'sendcheck@bridge.local')", OWNER)
        await save_profile(OWNER, DEMO_PROFILE)
        os.environ.update({"OUTREACH_TEST_MODE": "true", "OUTREACH_TEST_TO": "", "RESEND_INBOUND_DOMAIN": "abc123.resend.app",
                           "OUTREACH_DAILY_LIMIT": "20"})

        a = await contact("Lumina", "ventas@lumina.es")
        draft = await out.create_draft(OWNER, a)
        again = await out.create_draft(OWNER, a)
        assert again["id"] == draft["id"], "asking again returns the same draft"
        print("1. draft made:", draft["language"], "|", draft["subject"])

        print("2.", await refused(out.send(OWNER, draft["id"], fake_transport), "OUTREACH_TEST_TO"))
        assert not sent

        edited = await out.edit_draft(OWNER, draft["id"], subject="Paneles LED para sus proyectos hoteleros")
        assert edited["subject"] == "Paneles LED para sus proyectos hoteleros"

        os.environ["OUTREACH_TEST_TO"] = "owner-inbox@example.com"
        r = await out.send(OWNER, draft["id"], fake_transport)
        p = sent[-1]
        print(f"3. sent in test mode -> to {p['to']}, subject {p['subject']!r}, reply_to {p['reply_to']}, from {p['from']!r}")
        assert p["to"] == ["owner-inbox@example.com"] and p["subject"].startswith("[TEST → ventas@lumina.es] ")
        assert p["reply_to"].startswith("reply+") and p["reply_to"].endswith("@abc123.resend.app")
        assert p["from"].startswith("Li Wei, Shenzhen Brightway Lighting <")
        assert r["status"] == "sent" and r["provider_id"] == "fake_1" and r["real_to_email"] == "ventas@lumina.es"

        print("4.", await refused(out.send(OWNER, draft["id"], fake_transport), "already sent"))
        print("5.", await refused(out.create_draft(OWNER, a), "already emailed"))
        print("6.", await refused(out.edit_draft(OWNER, draft["id"], body="x"), "unsent drafts"))

        b = await contact("Brillo", "info@brillo.es")
        db_draft = await out.create_draft(OWNER, b)
        await out.block(OWNER, "INFO@brillo.es", "said stop")
        print("7.", await refused(out.send(OWNER, db_draft["id"], fake_transport), "asked not to be contacted"))
        print("8.", await refused(out.create_draft(OWNER, b, regenerate=True), "asked not to be contacted"))

        c = await contact("Sinmail", "")
        nm = await out.create_draft(OWNER, c)
        print("9.", await refused(out.send(OWNER, nm["id"], fake_transport), "no email address"))
        await refused(out.edit_draft(OWNER, nm["id"], to_email="not-an-email"), "doesn't look right")

        d = await contact("Fallo", "hola@fallo.es")
        fd = await out.create_draft(OWNER, d)
        await refused(out.send(OWNER, fd["id"], failing_transport), "Sending failed")
        assert (await out.get_message(OWNER, fd["id"]))["status"] == "failed"
        os.environ["OUTREACH_DAILY_LIMIT"] = "1"
        print("10.", await refused(out.send(OWNER, fd["id"], fake_transport), "Daily limit"))
        os.environ["OUTREACH_DAILY_LIMIT"] = "20"
        retry = await out.send(OWNER, fd["id"], fake_transport)
        assert retry["status"] == "sent"
        print("11. a failed send can be retried -> sent")

        e = await contact("Real", "compras@real.es")
        ed = await out.create_draft(OWNER, e)
        os.environ["OUTREACH_TEST_MODE"] = "false"
        await out.send(OWNER, ed["id"], fake_transport)
        assert sent[-1]["to"] == ["compras@real.es"] and not sent[-1]["subject"].startswith("[TEST")
        print("12. with test mode off (fake transport only) it would go to the real address, no [TEST] prefix")
        print(f"\nthread for Lumina: {[(m['direction'], m['status']) for m in await out.thread(OWNER, a)]}")
        print("All send-rule checks passed (nothing left this machine)")

        if REAL:
            if not (real_test_to and real_inbound):
                print("\n--real skipped: set OUTREACH_TEST_TO and RESEND_INBOUND_DOMAIN in backend/.env first")
            else:
                os.environ.update({"OUTREACH_TEST_MODE": "true", "OUTREACH_TEST_TO": real_test_to, "RESEND_INBOUND_DOMAIN": real_inbound})
                f = await contact("Gascon", "ventas@gascon.es")
                fdraft = await out.create_draft(OWNER, f)
                res = await out.send(OWNER, fdraft["id"])  # real Resend, test mode: goes to your own inbox
                print(f"\nREAL test email sent to your test inbox: Resend id {res['provider_id']}, reply-to {res['reply_to']}")
    finally:
        for k, v in saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
