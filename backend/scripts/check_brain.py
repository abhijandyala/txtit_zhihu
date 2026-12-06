"""Dev check for Card 4.2, the call brain. Run from backend/ with `.venv/bin/python -m scripts.check_brain`.

Uses its own throwaway user with the demo profile, seeds Japan and Spain (Zhihu answers are cached), then:
  - a Japanese contact (cold): plan in Japanese, AI + transcription disclosure first, Japan lessons, no Spain lessons
  - a Spanish contact who replied with a time and has a pending meeting: plan in Spanish, Spain lessons,
    the reply and the meeting in "SO FAR"
  - no invented facts: the only facts about the exporter are the profile's, and no price / certificate shows up
  - the tools: check_times, book_meeting (pending meeting on the call), note, end_call
"""
import asyncio
import re
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from calls.brain import OPENINGS, TOOLS, call_plan, run_tool  # noqa: E402
from company_profile import DEMO_PROFILE, save_profile  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from outreach import schedule  # noqa: E402
from playbook import store  # noqa: E402
from playbook.seed import seed_country  # noqa: E402

OWNER = "user_braincheck"
JA_CHARS = re.compile(r"[぀-ヿ一-鿿]")
INVENTED = re.compile(r"(\$|€|¥|\bUSD\b|\bEUR\b|\bRMB\b|\b[Pp]er unit\b|ISO ?9001|\bCE\b|\bUL\b|\bMOQ\b)")


async def lessons_for(country_title: str) -> set[str]:
    rows = await db().fetch(
        """SELECT n.id FROM nodes n JOIN links l ON l.src = n.id AND l.kind = 'applies_to'
           JOIN nodes c ON c.id = l.dst AND c.kind = 'country' AND c.title = $2
           WHERE n.owner_id = $1 AND n.kind = 'lesson'""", OWNER, country_title)
    return {r["id"] for r in rows}


async def person(country, company, contact, data, kdata):
    p = await store.ensure_people(OWNER, country=country, company=company, contact=contact)
    await store.update_node(OWNER, p["contact"]["id"], data=data)
    await store.update_node(OWNER, p["company"]["id"], data=kdata)
    return p["contact"]["id"]


def show(plan):
    print(f"  language={plan['language']} lessons={len(plan['lesson_ids'])} meeting={plan['meeting_id']}")
    print(f"  opening: {plan['opening']}")
    print("  " + plan["instructions"].replace("\n", "\n  ")[:2600])


def facts_ok(plan):
    text = plan["instructions"]
    exporter = DEMO_PROFILE.summary()
    assert exporter in text, "the exporter's facts are exactly the profile summary"
    outside = text.replace(exporter, "")
    hits = [m.group(0) for m in INVENTED.finditer(outside) if m.group(0) not in exporter]
    assert not hits, f"possible invented facts: {hits}"
    assert "NEVER invent" in text


async def main() -> None:
    await init_db()
    try:
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await db().execute("INSERT INTO users (user_id, email) VALUES ($1, 'braincheck@bridge.local')", OWNER)
        await save_profile(OWNER, DEMO_PROFILE)
        for c in ("Japan", "Spain"):
            r = await seed_country(OWNER, c)
            print(f"seeded {c}: {len(r.get('created', []))} lessons")
        japan, spain = await lessons_for("Japan"), await lessons_for("Spain")
        assert japan and spain

        ja = await person("Japan", "Hikari Shoji", "Hikari Shoji team",
                          {"email": "info@hikari.example", "phone": "+81300000001", "is_team": True},
                          {"website": "https://hikari.example/", "summary": "Lighting wholesaler for hotels and offices in Tokyo.",
                           "talking_point": "You supply lighting for business hotels in Tokyo.",
                           "reasons": [{"text": "Distributes LED fixtures to hotels"}]})
        print("\n[1] Japanese contact, first contact")
        p1 = await call_plan(OWNER, ja)
        show(p1)
        assert p1["language"] == "Japanese" and p1["lang_code"] == "ja"
        assert p1["opening"] == OPENINGS["ja"].format(sender="Li Wei", company="Shenzhen Brightway Lighting")
        assert JA_CHARS.search(p1["opening"]) and "AI" in p1["opening"] and "文字起こし" in p1["opening"]
        assert f'"{p1["opening"]}"' in p1["instructions"] and "LANGUAGE: Japanese" in p1["instructions"]
        assert set(p1["lesson_ids"]) & japan, "uses Japan lessons"
        assert not set(p1["lesson_ids"]) & spain, "no Spain lessons in a Japan call"
        assert "first contact" in p1["instructions"].lower()
        facts_ok(p1)

        es = await person("Spain", "Lumina Hoteles", "Lumina team",
                          {"email": "ventas@lumina.example", "phone": "+34911000009", "is_team": True},
                          {"website": "https://lumina.example/", "summary": "Lighting distributor for boutique hotels.",
                           "talking_point": "Your boutique hotel projects in Madrid.", "reasons": [{"text": "Hotel lighting projects"}]})
        await db().execute(
            """INSERT INTO messages (id, owner_id, contact_id, direction, status, language, subject, body, body_en, sent_at)
               VALUES ($1, $2, $3, 'out', 'sent', 'Spanish', 'Iluminación LED', 'Estimados señores…', 'Dear team, we make LED…', now())""",
            f"m_{uuid.uuid4().hex[:10]}", OWNER, es)
        await db().execute(
            """INSERT INTO messages (id, owner_id, contact_id, direction, status, language, subject, body, classification)
               VALUES ($1, $2, $3, 'in', 'received', 'Spanish', 'Re: Iluminación LED', 'Me interesa. ¿El martes a las 17:00?', $4)""",
            f"m_{uuid.uuid4().hex[:10]}", OWNER, es,
            {"intent": "proposes_time", "mood": "warm", "summary": "Interested; proposes Tuesday 17:00 Madrid.", "questions": []})
        start = (datetime.now(timezone.utc) + timedelta(days=3)).replace(minute=0, second=0, microsecond=0)
        await schedule.book(OWNER, es, start)
        print("\n[2] Spanish contact with a reply and a pending meeting")
        p2 = await call_plan(OWNER, es)
        show(p2)
        assert p2["language"] == "Spanish" and "asistente de inteligencia artificial" in p2["opening"] and "transcribe" in p2["opening"]
        assert set(p2["lesson_ids"]) & spain and not set(p2["lesson_ids"]) & japan
        assert "Me interesa" in p2["instructions"] and "agreed (invite not sent yet)" in p2["instructions"]
        assert p2["meeting_id"] and "agreed call" in p2["goal"]
        facts_ok(p2)
        assert {t["name"] for t in TOOLS} == {"check_times", "book_meeting"}  # note/end_call retired in Card 5.9 (filler lines)

        print("\n[3] tools on a call row")
        await db().execute("INSERT INTO calls (id, owner_id, contact_id, channel, briefing_lesson_ids) "
                           "VALUES ('call_brain', $1, $2, 'browser', $3)", OWNER, ja, p1["lesson_ids"])
        t = await run_tool(OWNER, ja, "call_brain", "check_times", "{}")
        print(f"  check_times -> {t['timezone']}: {[x['say'] for x in t['times']]}")
        assert len(t["times"]) == 3
        b = await run_tool(OWNER, ja, "call_brain", "book_meeting", {"start": t["times"][0]["start"], "minutes": 30})
        print(f"  book_meeting -> {b}")
        assert b["ok"] and b["status"] == "pending"
        m = await schedule.get_meeting(OWNER, b["meeting_id"])
        assert m["status"] == "pending" and m["start_utc"].astimezone(ZoneInfo("Asia/Tokyo")).strftime("%Y-%m-%dT%H:%M") == t["times"][0]["start"]
        bad = await run_tool(OWNER, ja, "call_brain", "book_meeting", {"start": "2020-01-01T10:00"})
        assert "error" in bad, bad
        await run_tool(OWNER, ja, "call_brain", "note", '{"fact": "They buy about 2,000 downlights a quarter"}')
        e = await run_tool(OWNER, ja, "call_brain", "end_call", {"outcome": "meeting_booked", "summary": "Call with the team on the booked date"})
        assert e["hang_up"] and e["outcome"] == "meeting_booked"
        row = await db().fetchrow("SELECT meeting_id, notes, outcome FROM calls WHERE id = 'call_brain'")
        print(f"  call row: meeting={row['meeting_id']} outcome={row['outcome']} notes={[n['fact'] for n in row['notes']]}")
        assert row["meeting_id"] == b["meeting_id"] and row["outcome"] == "meeting_booked" and len(row["notes"]) == 2
        assert "error" in await run_tool(OWNER, ja, "call_brain", "fly_to_moon", {})
        print("\nCARD 4.2 CHECK PASSED")
    finally:
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
