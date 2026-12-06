"""Card 6.5: the real email loop and the real test call, on the production server, with the owner taking part.
Runs inside the server's backend container:
  ssh bridge@HOST 'cd /srv/bridge/app && docker compose -f docker-compose.prod.yml --env-file /srv/bridge/deploy.env \
      exec -T backend python -m scripts.check_real_loop [email|call|both]'

Test mode stays on: the "buyer" is a made-up contact (buyer@example.com), so the email goes to OUTREACH_TEST_TO (you)
and the call rings CALL_TEST_TO (you). Nothing can reach a real company.
  email: Bridge sends a first email -> you get it -> you reply "Tuesday 10am works" -> the reply comes back through
         Resend, is understood, and the invite (.ics) is approved and sent -> you get the invite
  call:  Bridge calls your phone -> it opens with the AI disclosure -> talk for a minute -> hang up ->
         the transcript, summary and lessons are saved
"""
import asyncio
import json
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from calls import phone  # noqa: E402
from company_profile import DEMO_PROFILE, save_profile  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from outreach import schedule, understand  # noqa: E402,F401  (registers reply understanding)
from outreach import send as out  # noqa: E402
from playbook import store  # noqa: E402
from settings import settings  # noqa: E402

OWNER = "user_owner_loop"
WAIT_REPLY_S = 20 * 60


async def owner_and_contact() -> str:
    if not await db().fetchval("SELECT 1 FROM users WHERE user_id = $1", OWNER):
        await db().execute("INSERT INTO users (user_id, email, name) VALUES ($1, 'owner-loop@bridge.local', 'Owner test')", OWNER)
        await save_profile(OWNER, DEMO_PROFILE.model_copy(update={"daily_briefing": False}))
    p = await store.ensure_people(OWNER, country="Spain", company="Prueba Hoteles SL", contact="Prueba team")
    await store.update_node(OWNER, p["contact"]["id"], data={"is_team": True, "email": "buyer@example.com",
                                                             "phone": "+34911000999", "email_source": "https://example.com/"})
    return p["contact"]["id"]


async def email_loop(contact: str) -> None:
    print(f"\n[email] test mode {settings.outreach_test_mode}; from {settings.email_from}; to you at {settings.outreach_test_to}; "
          f"replies via {settings.resend_inbound_domain}")
    assert settings.outreach_test_mode and settings.outreach_test_to and settings.resend_inbound_domain
    d = await out.create_draft(OWNER, contact, regenerate=True)
    m = await out.send(OWNER, d["id"])
    print(f"    sent '{m['subject']}' -> {m['to_email']} (Resend id {m['provider_id']})")
    print("    >>> Open that email and REPLY to it with: \"Me va bien el martes a las 10:00\" (or \"Tuesday 10am works\")")
    t0 = time.monotonic()
    while time.monotonic() - t0 < WAIT_REPLY_S:
        reply = await db().fetchrow("SELECT id, body, classification FROM messages WHERE owner_id = $1 AND contact_id = $2 "
                                    "AND direction = 'in' ORDER BY created_at DESC LIMIT 1", OWNER, contact)
        k = reply and reply["classification"]
        k = json.loads(k) if isinstance(k, str) else k
        if k:
            break
        await asyncio.sleep(10)
    else:
        raise TimeoutError("no reply arrived in 20 minutes (check RESEND_INBOUND_DOMAIN and the inbox poller logs)")
    print(f"    reply arrived and understood: intent {k.get('intent')}, times {[t.get('start_local') for t in k.get('times', [])]}")
    meeting = next((x for x in await schedule.meetings_for(OWNER, contact) if x["status"] == "pending"), None)
    if not meeting:
        slots = await schedule.propose_slots(OWNER, contact)
        meeting = await schedule.book(OWNER, contact, __import__("datetime").datetime.fromisoformat(slots["slots"][0]["start_utc"]))
    done = await schedule.confirm(OWNER, meeting["id"])
    print(f"    invite approved and sent: {done['contact_local']} = {done['owner_local']} -> check your inbox for the .ics")


async def call_loop(contact: str) -> None:
    print(f"\n[call] test mode {settings.call_test_mode}; rings you at {settings.call_test_to}; via {settings.public_base_url}")
    assert settings.call_test_mode and settings.call_test_to
    # consent for the call: in test mode the call always rings you, but keep the record honest
    await db().execute("""INSERT INTO meetings (id, owner_id, contact_id, start_utc, end_utc, status, title, contact_tz, owner_tz, ics_uid)
                          VALUES ($1, $2, $3, now(), now() + interval '30 minutes', 'invited', 'Test call', 'Europe/Madrid',
                                  'Asia/Shanghai', $1) ON CONFLICT DO NOTHING""", f"mt_{uuid.uuid4().hex[:10]}", OWNER, contact)
    call = await phone.start_phone_call(OWNER, contact)
    print(f"    calling now ({call.get('twilio_sid') or call['id']}). >>> ANSWER YOUR PHONE, listen to the AI disclosure, talk for a minute "
          f"(in Spanish or English), then hang up.")
    t0 = time.monotonic()
    while time.monotonic() - t0 < 15 * 60:
        c = await phone.get_call(OWNER, call["id"])
        if c["processed_at"] or c["status"] in ("no_answer", "failed"):
            break
        await asyncio.sleep(5)
    print(f"    status {c['status']}, {c['duration_s']}s, outcome {c['outcome']}")
    for line in c["transcript"]:
        print(f"      {line['t']:5.1f}s {line['who']:5}: {line['text'][:120]}")
    print(f"    summary: {c['summary']}\n    learned: {[n['title'][:70] for n in (c['learned'] or {}).get('created', [])]}")
    assert c["status"] == "completed" and c["transcript"] and "inteligencia artificial" in c["transcript"][0]["text"].lower()


async def main() -> None:
    which = sys.argv[1] if len(sys.argv) > 1 else "both"
    await init_db()
    try:
        contact = await owner_and_contact()
        if which in ("email", "both"):
            await email_loop(contact)
        if which in ("call", "both"):
            await call_loop(contact)
        print("\nCARD 6.5 CHECK PASSED")
    finally:
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
