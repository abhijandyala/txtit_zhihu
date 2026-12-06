"""One-off: record lesson uses for calls and emails from before Card 5.5 (safe to run again).
Run from backend/: .venv/bin/python -m scripts.backfill_uses [owner_id]
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import close_db, db, init_db  # noqa: E402
from outreach.send import get_message  # noqa: E402
from playbook.usage import record_call, record_email  # noqa: E402


async def main() -> None:
    owner = sys.argv[1] if len(sys.argv) > 1 else None
    await init_db()
    calls = await db().fetch(
        """SELECT owner_id, id FROM calls WHERE processed_at IS NOT NULL AND jsonb_array_length(briefing_lesson_ids) > 0
             AND ($1::text IS NULL OR owner_id = $1) ORDER BY created_at""", owner)
    for c in calls:
        judged = await record_call(c["owner_id"], c["id"])
        print(f"call {c['id']}: applied {sum(j['applied'] for j in judged)}/{len(judged)}")
        for j in judged:
            if j["applied"]:
                print(f"    ✓ {j['title'][:70]}\n      “{j['quote_en'][:140]}”")
    emails = await db().fetch(
        """SELECT owner_id, id FROM messages WHERE status = 'sent' AND direction = 'out' AND jsonb_array_length(lesson_ids) > 0
             AND ($1::text IS NULL OR owner_id = $1)""", owner)
    for m in emails:
        await record_email(m["owner_id"], await get_message(m["owner_id"], m["id"]))
    print(f"{len(calls)} calls and {len(emails)} emails recorded")
    await close_db()


if __name__ == "__main__":
    asyncio.run(main())
