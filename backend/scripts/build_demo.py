"""Builds the instant demo: runs the real flows once with a fresh account and saves backend/demo/snapshot.json.
Run from backend/:  .venv/bin/python -u -m scripts.build_demo      (about 10-15 minutes; uses AI, sends nothing)

1. the demo company profile; Zhihu exporter notes for Japan, Spain and the UAE
2. a search in each country (with the Chinese translation), and 7 contacts saved
3. first emails (recorded, never delivered) and replies in each language: Spain proposes a time (a meeting + an
   approved invite), Spain says no (do-not-contact), Japan asks for documents (a suggested reply waits), the UAE
   wants a call
4. three practice calls with AI buyers: Japan (teaches), the other Japanese company (applies it), the UAE
5. today's briefing; then everything is exported (scrubbed of private addresses) and the build account deleted
"""
import asyncio
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
# Nothing is ever delivered while building: a placeholder test inbox and dry run, for this process only.
os.environ.update({"OUTREACH_TEST_MODE": "true", "OUTREACH_DRY_RUN": "true", "OUTREACH_TEST_TO": "test-inbox@example.com"})

import demo  # noqa: E402
from calls import rehearsal  # noqa: E402
from company_profile import DEMO_PROFILE, save_profile  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from discover import jobs  # noqa: E402
from discover.translate import add_chinese  # noqa: E402
from outreach import inbox, schedule, understand  # noqa: E402,F401  (understand registers the reply handlers)
from outreach import send as out  # noqa: E402
from owner.today import today  # noqa: E402
from playbook.hub import ensure_hub  # noqa: E402
from playbook.seed import seed_country  # noqa: E402

OWNER = "user_demo_build"
SEARCHES = {
    "Japan": ("LED lighting wholesalers in Japan that supply business hotels", 3),
    "Spain": ("LED distributors in Spain for small hotels", 2),
    "United Arab Emirates": ("Lighting importers in the UAE for hotel projects", 2),
}
REPLIES = {  # (country, index among that country's saved contacts) -> reply
    ("Spain", 0): "Me interesa mucho, sobre todo los paneles cálidos de 2700K para habitaciones. ¿Podemos hablar el martes a las 17:00?",
    ("Spain", 1): "No gracias, ya trabajamos con un proveedor.",
    ("Japan", 0): "ご連絡ありがとうございます。社内で検討いたしますので、カタログと試験報告書、PSEマークの状況をメールでお送りいただけますでしょうか。",
    ("United Arab Emirates", 0): "Thank you for reaching out. We would be happy to have a short call next week to get to know your company and your hotel range.",
}
T0 = time.monotonic()


def log(msg: str) -> None:
    print(f"[{time.monotonic() - T0:6.0f}s] {msg}", flush=True)


async def wait_job(job_id: str) -> dict:
    while True:
        j = await jobs.get(OWNER, job_id)
        if j["status"] != "running":
            return j
        await asyncio.sleep(3)


async def wait_call(call_id: str) -> dict:
    while True:
        c = dict(await db().fetchrow("SELECT * FROM calls WHERE id = $1", call_id))
        if c["processed_at"] or c["status"] == "failed":
            return c
        await asyncio.sleep(4)


async def main() -> None:
    await init_db()
    try:
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await db().execute("INSERT INTO users (user_id, email, name) VALUES ($1, 'demo-build@bridge.local', 'Demo Owner')", OWNER)
        await save_profile(OWNER, DEMO_PROFILE.model_copy(update={"daily_briefing": False}))

        log("1. Zhihu notes")
        for country in SEARCHES:
            r = await seed_country(OWNER, country)
            log(f"   {country}: {len(r.get('created', []))} lessons")

        log("2. searches + saved contacts")
        saved: dict[str, list[str]] = {}
        for country, (goal, n) in SEARCHES.items():
            j = await wait_job(await jobs.start(OWNER, goal))
            assert j["status"] == "done", j.get("error")
            await add_chinese(OWNER, j)
            cands = j["result"]["candidates"]
            with_email = [i for i, c in enumerate(cands)
                          if any(e["kind"] == "role" for e in (c.get("contacts") or {}).get("emails", []))]
            picks = (with_email + [i for i in range(len(cands)) if i not in with_email])[:n]
            saved[country] = []
            for i in picks:
                s = await jobs.save_candidate(OWNER, j["id"], i)
                saved[country].append(s["contact_id"])
            log(f"   {country}: {len(cands)} matches, saved {[cands[i]['name'] for i in picks]}")
        await ensure_hub(OWNER)

        log("3. emails + replies")
        for (country, i), text in REPLIES.items():
            contact = saved[country][i]
            d = await out.create_draft(OWNER, contact)
            m = await out.send(OWNER, d["id"], transport=out.dry_run_transport)
            await inbox.simulate_reply(OWNER, m["id"], text)
            last = [x for x in await out.thread(OWNER, contact) if x["direction"] == "in"][-1]
            log(f"   {country}: '{d['subject'][:50]}' -> reply {last['classification'].get('intent')}")
        for mt in await db().fetch("SELECT id FROM meetings WHERE owner_id = $1 AND status = 'pending'", OWNER):
            await schedule.confirm(OWNER, mt["id"], transport=out.dry_run_transport)
            log("   meeting invite approved (recorded)")

        log("4. practice calls")
        for country, i in (("Japan", 0), ("Japan", 1), ("United Arab Emirates", 0)):
            started = await rehearsal.start_rehearsal(OWNER, saved[country][i], max_turns=5)
            c = await wait_call(started["id"])
            applied = [a["title"][:60] for a in c["applied_lessons"] if a["applied"]]
            log(f"   {country} #{i + 1}: {c['status']}, {c['duration_s']}s, {c['outcome']}; "
                f"learned {len((c['learned'] or {}).get('created', []))}, applied {applied}")

        log("5. briefing + export")
        t = await today(OWNER)
        log(f"   briefing: {t['briefing']['en'][:2]}")
        snap = await demo.export(OWNER)
        moments = await __import__("playbook.usage", fromlist=["moments"]).moments(OWNER, 3)
        snap["about"] = {"moments": len(moments), "built_by": "scripts/build_demo.py"}
        demo.SNAPSHOT.write_text(json.dumps(snap, ensure_ascii=False))
        log(f"   saved {demo.SNAPSHOT.name}: {{{', '.join(f'{k}: {len(v)}' for k, v in snap['tables'].items())}}}, "
            f"{demo.SNAPSHOT.stat().st_size / 1e6:.2f} MB, {len(moments)} learning moments")
    finally:
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
