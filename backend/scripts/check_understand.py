"""Dev check for reply understanding + learning: run from backend/ with `.venv/bin/python -m scripts.check_understand`.

Three contacts get a (fake-transport) first email, then simulated replies go through the real path:
Spanish interested + a time, English "not now", and "no gracias".
"""
import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from company_profile import DEMO_PROFILE, save_profile  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from outreach import inbox, understand  # noqa: E402,F401
from outreach import send as out  # noqa: E402
from playbook import store  # noqa: E402

OWNER = "user_understandcheck"
REPLIES = [
    ("Spain", "lumina", "ventas@lumina.es", "Me interesa bastante, sobre todo los paneles de 2700 K para hoteles. "
     "¿Podemos hablar el martes por la tarde, sobre las 17:00? ¿Cuál es el pedido mínimo?", ("proposes_time",)),
    ("United Arab Emirates", "dunes", "info@dunes.ae", "Thanks for reaching out. Not now, we just signed with a supplier "
     "for this year. Maybe get back to us in Q2.", ("not_now",)),
    ("Spain", "claro", "hola@claro.es", "No gracias.", ("stop",)),
]


async def main() -> None:
    saved = {k: os.environ.get(k) for k in ("OUTREACH_TEST_TO", "RESEND_INBOUND_DOMAIN")}
    await init_db()
    try:
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await db().execute("INSERT INTO users (user_id, email) VALUES ($1, 'understandcheck@bridge.local')", OWNER)
        await save_profile(OWNER, DEMO_PROFILE)
        os.environ.update({"OUTREACH_TEST_TO": "owner-inbox@example.com", "RESEND_INBOUND_DOMAIN": "abc123.resend.app"})

        async def fake(payload):
            return "fake_" + payload["reply_to"].split("+")[1][:8] if payload.get("reply_to") else "fake"

        lessons_before = len(await store.list_nodes(OWNER, "lesson"))
        for country, name, email, text, ok_intents in REPLIES:
            p = await store.ensure_people(OWNER, country=country, company=f"{name.title()} Lighting", contact=f"{name.title()} team")
            await store.update_node(OWNER, p["contact"]["id"], data={"email": email, "email_source": f"https://{name}.example/", "is_team": True})
            await store.update_node(OWNER, p["company"]["id"], data={"website": f"https://{name}.example/", "talking_point": "You supply hotel projects."})
            sent = await out.send(OWNER, (await out.create_draft(OWNER, p["contact"]["id"]))["id"], fake)
            reply = await inbox.simulate_reply(OWNER, sent["id"], text)
            c = dict(await db().fetchrow("SELECT classification FROM messages WHERE id = $1", reply["id"]))["classification"]
            print(f"\n== {name} ({country}): {text[:70]!r}")
            print(f"   intent={c['intent']} language={c['language']} mood={c['mood']} blocked={c['blocked']}")
            print(f"   summary: {c['summary']}\n   中文: {c['summary_zh']}")
            for t in c["times"]:
                print(f"   time: {t['as_written']!r} -> {t['start_local']} {t['timezone']}")
            if c["questions"]:
                print(f"   questions: {c['questions']}")
            learned = c["learned"] or {}
            print(f"   learned: {len(learned.get('created', []))} new, {len(learned.get('strengthened', []))} strengthened")
            assert c["intent"] in ok_intents, f"expected {ok_intents}"
            if c["suggested_reply_id"]:
                s = await out.get_message(OWNER, c["suggested_reply_id"])
                print(f"   suggested reply ({s['language']}, draft): {s['subject']}\n     " + s["body"].replace("\n", "\n     ")[:600])
                print(f"     [EN] {s['body_en'][:160]}…")
            if name == "lumina":
                assert c["language"] == "Spanish" and c["times"] and c["times"][0]["start_local"].endswith("T17:00")
                assert c["times"][0]["timezone"] == "Europe/Madrid"
                assert learned.get("created") or learned.get("strengthened"), "a real reply teaches the playbook"
                assert c["suggested_reply_id"] and any(w in s["body"].lower() for w in ("martes", "17"))
                assert c["questions"], "the MOQ question is captured"
            if name == "dunes":
                assert learned.get("created") or learned.get("strengthened")
                assert c["suggested_reply_id"] and "{SLOTS}" not in s["body"], "not_now: no call times"
            if name == "claro":
                assert c["blocked"] and not c["learned"] and not c["suggested_reply_id"]
                assert await out.is_blocked(OWNER, email)
                try:
                    await out.create_draft(OWNER, p["contact"]["id"], regenerate=True)
                    raise AssertionError("must refuse")
                except out.SendRefused as e:
                    print(f"   sending again refused: {e}")
        print(f"\nlessons in the playbook: {lessons_before} -> {len(await store.list_nodes(OWNER, 'lesson'))}")
        print("All reply-understanding checks passed")
    finally:
        for k, v in saved.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        await db().execute("DELETE FROM inbox_seen WHERE resend_id LIKE 'sim_%'")
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
