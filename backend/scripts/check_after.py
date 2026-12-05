"""Dev check for Card 4.7, after the call. Run from backend/ with `.venv/bin/python -m scripts.check_after`.
A throwaway user (removed at the end); about 3 minutes, a few cents.

  A. a Spain rehearsal runs, then on its own: EN + ZH summary, outcome, next step, EN/ZH per line, lessons marked
     practice, and a follow-up email draft in Spanish (with EN/ZH, attachments to add, nothing invented)
  B. a phone call (transcript written here) where the agent booked a time with book_meeting: outcome meeting_booked,
     the meeting is pending with its invite draft waiting for approval, no second follow-up email, and the lessons
     count as real conversation
  C. an unanswered call: no_answer, nothing learned, no follow-up
"""
import asyncio
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from calls import after, rehearsal  # noqa: E402
from calls.brain import run_tool  # noqa: E402
from company_profile import DEMO_PROFILE, save_profile  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from outreach.schedule import get_meeting  # noqa: E402
from outreach.send import get_message  # noqa: E402
from playbook import store  # noqa: E402
from playbook.seed import seed_country  # noqa: E402

OWNER = "user_aftercheck"


async def wait_processed(call_id: str, limit: float = 360) -> dict:
    t0 = time.monotonic()
    while time.monotonic() - t0 < limit:
        row = await db().fetchrow("SELECT * FROM calls WHERE id = $1", call_id)
        if row["processed_at"] or row["status"] == "failed":
            return dict(row)
        await asyncio.sleep(2)
    raise TimeoutError(call_id)


def show(row: dict) -> None:
    print(f"  status={row['status']} outcome={row['outcome']} duration={row['duration_s']}s error={row['error'] or row['after_error']}")
    print(f"  summary: {row['summary']}\n  摘要: {row['summary_zh']}")
    print(f"  next step: {row['next_step']} | {row['next_step_zh']}\n  to confirm: {row['to_confirm']}")
    l = row["learned"] or {}
    for k in ("created", "strengthened", "weakened"):
        for n in l.get(k, []):
            print(f"  {k}: [{n['source']}, strength {n['strength']}] {n['title']}")


async def main() -> None:
    await init_db()
    try:
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await db().execute("INSERT INTO users (user_id, email) VALUES ($1, 'aftercheck@bridge.local')", OWNER)
        await save_profile(OWNER, DEMO_PROFILE)
        await seed_country(OWNER, "Spain")
        p = await store.ensure_people(OWNER, country="Spain", company="Lumina Hoteles", contact="Lumina team")
        contact = p["contact"]["id"]
        await store.update_node(OWNER, contact, data={"is_team": True, "email": "compras@lumina.example",
                                                      "email_source": "https://lumina.example/contacto"})
        await store.update_node(OWNER, p["company"]["id"], data={"website": "https://lumina.example/",
                                                                 "summary": "Lighting for boutique hotels in Madrid."})

        print("[A] Spain rehearsal -> after the call")
        started = await rehearsal.start_rehearsal(OWNER, contact, max_turns=5)
        row = await wait_processed(started["id"])
        show(row)
        assert row["status"] == "completed" and not row["after_error"], row["after_error"]
        assert row["summary"] and row["summary_zh"] and row["next_step"] and row["outcome"]
        assert all(l.get("en") and l.get("zh") for l in row["transcript"]), "EN/ZH per line"
        learned = row["learned"]
        assert learned["source"] == "practice" and (learned["created"] or learned["strengthened"])
        assert all(n["source"] == "practice" for n in learned["created"])
        detail = await after.detail(OWNER, row)
        fu = detail["follow_up"]
        if row["outcome"] in ("not_interested", "no_answer", "wrong_person", "meeting_booked"):
            assert fu is None
            print("  (no follow-up for this outcome)")
        else:
            print(f"  follow-up draft ({fu['language']}, {fu['status']}): {fu['subject']}\n    "
                  + fu["body"].replace("\n", "\n    ")[:900])
            print(f"  EN: {fu['subject_en']} | attach: {fu['classification'].get('attach')}")
            assert fu["status"] == "draft" and fu["language"] == "Spanish" and fu["real_to_email"] == "compras@lumina.example"
            assert fu["body_en"] and fu["body_zh"] and "responder \"no\"" in fu["body"]

        print("\n[B] a phone call that booked a meeting")
        call_b = f"call_{uuid.uuid4().hex[:10]}"
        lines = [
            {"who": "agent", "t": 0.5, "text": "Hola, le habla Bridge, un asistente de inteligencia artificial que llama en nombre de Li Wei, de Shenzhen Brightway Lighting. Esta llamada se transcribe. ¿Es un buen momento para hablar?"},
            {"who": "them", "t": 9.0, "text": "Sí, claro. Recibimos su correo. Nos interesan los paneles cálidos para un hotel nuevo en Sevilla, unas 800 unidades."},
            {"who": "agent", "t": 15.0, "text": "Perfecto. ¿Le parece bien una videollamada con nuestro equipo para ver los detalles técnicos?"},
            {"who": "them", "t": 20.0, "text": "Sí. Prefiero por la mañana, nunca los lunes. Y antes de hablar de precios quiero ver el diseño."},
            {"who": "agent", "t": 26.0, "text": "Le propongo el martes a las 10:00, hora de Madrid. Le enviaremos la invitación por correo."},
            {"who": "them", "t": 31.0, "text": "Perfecto, el martes a las 10. Gracias, hasta luego."},
        ]
        await db().execute("""INSERT INTO calls (id, owner_id, contact_id, channel, status, language, transcript, duration_s)
                              VALUES ($1, $2, $3, 'phone', 'completed', 'Spanish', $4, 35)""", call_b, OWNER, contact, lines)
        times = await run_tool(OWNER, contact, call_b, "check_times", {})
        tuesday = next((t for t in times["times"] if "mar" in t["say"].lower() or "tue" in t["say"].lower()), times["times"][0])
        booked = await run_tool(OWNER, contact, call_b, "book_meeting", {"start": tuesday["start"][:11] + "10:00"})
        await run_tool(OWNER, contact, call_b, "note", {"fact": "New hotel in Seville, about 800 warm panels"})
        await run_tool(OWNER, contact, call_b, "end_call", {"outcome": "meeting_booked"})
        print(f"  booked: {booked}")
        row_b = await after.after_call(OWNER, call_b)
        show(row_b)
        m = await get_meeting(OWNER, row_b["meeting_id"])
        invite = await get_message(OWNER, m["invite_message_id"])
        print(f"  meeting: {m['status']} {m['contact_local']} = {m['owner_local']}; invite draft: {invite['status']} '{invite['subject'][:70]}'")
        assert row_b["outcome"] == "meeting_booked" and m["status"] == "pending" and invite["status"] == "draft"
        assert row_b["follow_up_id"] is None, "the invite is the follow-up"
        assert row_b["learned"]["source"] == "conversation"
        assert all(n["source"] == "conversation" for n in row_b["learned"]["created"])
        assert all(l.get("en") for l in row_b["transcript"])

        print("\n[C] an unanswered call")
        call_c = f"call_{uuid.uuid4().hex[:10]}"
        await db().execute("INSERT INTO calls (id, owner_id, contact_id, channel, status) VALUES ($1, $2, $3, 'phone', 'no_answer')",
                           call_c, OWNER, contact)
        row_c = await after.after_call(OWNER, call_c)
        print(f"  outcome={row_c['outcome']} learned={row_c['learned']} follow_up={row_c['follow_up_id']} | {row_c['summary']}")
        assert row_c["outcome"] == "no_answer" and row_c["learned"] == {} and row_c["follow_up_id"] is None
        again = await after.after_call(OWNER, call_b)
        assert again["processed_at"] == row_b["processed_at"], "runs once per call"
        print("\nCARD 4.7 CHECK PASSED")
    finally:
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
