"""Dev check for Card 5.2, the daily briefing email. Run from backend/ with `.venv/bin/python -m scripts.check_digest`.
Nothing is delivered: a fake transport captures the email. Throwaway users, removed at the end.

  1. the schedule picks the right local time for a Shanghai owner (09:00 start, 21:00 end)
  2. a quiet day is skipped (and recorded, so it isn't re-checked all day)
  3. a day with something to report is sent once: to OUTREACH_TEST_TO in test mode, Chinese first, English below,
     links back to the app; a second pass the same day sends nothing
  4. demo accounts never get it on a schedule; the switch off stops it; "Send it now" works and counts as today's
"""
import asyncio
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from company_profile import DEMO_PROFILE, save_profile  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from owner import digest  # noqa: E402
from playbook import store  # noqa: E402

QUIET, BUSY, DEMO = "user_digest_quiet", "user_digest_busy", "user_digest_demo"
sent: list[dict] = []


async def fake(payload: dict) -> str:
    sent.append(payload)
    return f"fake_{len(sent)}"


def utc(h: int, m: int) -> datetime:
    return datetime(2026, 12, 7, h, m, tzinfo=timezone.utc)  # a Monday


async def main() -> None:
    os.environ.update({"OUTREACH_TEST_MODE": "true", "OUTREACH_TEST_TO": "owner-inbox@example.com", "OUTREACH_DRY_RUN": "false"})
    await init_db()
    try:
        print("[1] when it goes out (Shanghai owner, 09:00-21:00)")
        p = DEMO_PROFILE
        cases = [(utc(0, 59), False, "08:59"), (utc(1, 5), True, "09:05"), (utc(12, 59), True, "20:59"), (utc(13, 30), False, "21:30")]
        for now, want, label in cases:
            got = digest.due(p, False, now)
            print(f"    {label} Shanghai -> due {got}")
            assert got == want
        assert not digest.due(p, True, utc(1, 5)), "never twice"
        assert not digest.due(p.model_copy(update={"daily_briefing": False}), False, utc(1, 5)), "switch off"
        nxt = digest.next_send(p, False, utc(0, 30))
        print(f"    next send seen at 08:30 Shanghai: {nxt}")
        assert nxt.startswith("2026-12-07T09:00") and nxt.endswith("+08:00")
        assert digest.next_send(p, True, utc(1, 5)).startswith("2026-12-08T09:00"), "tomorrow once sent"

        always = p.model_copy(update={"work_start": "00:00", "work_end": "23:59"})  # due whenever this runs
        for uid, demo in ((QUIET, False), (BUSY, False), (DEMO, True)):
            await db().execute("DELETE FROM users WHERE user_id = $1", uid)
            await db().execute("INSERT INTO users (user_id, email, is_demo) VALUES ($1, $2, $3)", uid, f"{uid}@bridge.local", demo)
            await save_profile(uid, always)
        # something to report for BUSY and DEMO: a contact with an unsent first email
        for uid in (BUSY, DEMO):
            c = (await store.ensure_people(uid, country="Spain", company="Digest Hoteles", contact="Digest team"))["contact"]["id"]
            await db().execute("""INSERT INTO messages (id, owner_id, contact_id, direction, status, language, subject, body)
                                  VALUES ($1, $2, $3, 'out', 'draft', 'Spanish', 'Iluminación LED', 'Estimados…')""",
                               f"m_{uuid.uuid4().hex[:10]}", uid, c)

        print("\n[2] + [3] one pass of the schedule")
        done = {d["owner_id"]: d for d in await digest.run_due(transport=fake) if d["owner_id"] in (QUIET, BUSY, DEMO)}
        print(f"    quiet owner: {done.get(QUIET)}")
        print(f"    busy owner: sent={done.get(BUSY, {}).get('sent')} to {done.get(BUSY, {}).get('to')}")
        print(f"    demo owner: {'not touched' if DEMO not in done else done[DEMO]}")
        assert done[QUIET]["sent"] is False and "quiet" in done[QUIET]["reason"]
        assert done[BUSY]["sent"] and done[BUSY]["to"] == "owner-inbox@example.com"
        assert DEMO not in done, "demo accounts never get it on a schedule"
        mail = next(m for m in sent if m["to"] == ["owner-inbox@example.com"])
        text = mail["text"]
        print(f"    subject: {mail['subject']}")
        print("    " + text.replace("\n", "\n    ")[:1400])
        assert "今日简报" in mail["subject"] and "Today's briefing" in mail["subject"]
        assert text.index("今日简报") < text.index("Today's briefing"), "Chinese first, English below"
        assert "/contacts?open=" in text and "/today" in text and "<ul" in mail["html"]
        assert "1" in text and ("草稿" in text or "邮件" in text), "mentions the waiting draft"

        again = {d["owner_id"]: d for d in await digest.run_due(transport=fake) if d["owner_id"] in (QUIET, BUSY)}
        print(f"\n    second pass the same day: {again or 'nothing sent'}")
        assert not again and len([m for m in sent if m["to"] == ["owner-inbox@example.com"]]) == 1, "never twice"

        print("\n[4] Send it now (demo account, test mode)")
        r = await digest.send_briefing(DEMO, "manual", fake)
        st = await digest.status(DEMO)
        print(f"    sent={r['sent']} to={r['to']}; status: last={st['last']['how']} sent_today={st['sent_today']} next={st['next']}")
        assert r["sent"] and st["sent_today"] and st["last"]["how"] == "manual"
        print("\nCARD 5.2 CHECK PASSED")
    finally:
        for uid in (QUIET, BUSY, DEMO):
            await db().execute("DELETE FROM users WHERE user_id = $1", uid)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
