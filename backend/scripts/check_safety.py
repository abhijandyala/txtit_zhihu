"""Dev check for Card 5.7, safe to share. Needs the backend on :8010 (normal settings) and the demo snapshot.
Run from backend/: .venv/bin/python -m scripts.check_safety

  1. a demo visitor's approved email is recorded, never delivered (dry run to a placeholder inbox)
  2. a demo visitor can't place a phone call (the check says why; starting one gets HTTP 429 with a friendly text)
  3. limits: the 6th rehearsal of the day and the 4th search are refused; our own accounts are never limited
  4. the shared daily AI budget: when it's used up, demo AI actions stop with a friendly message
  5. live phone calls (test mode off) only in the contact's weekday 09:00-18:00, else the next good time
"""
import asyncio
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx  # noqa: E402

import guard  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from calls.rules import may_call  # noqa: E402
from playbook import store  # noqa: E402

BASE = os.environ.get("BRIDGE_API", "http://localhost:8010/api")  # the public https://DOMAIN/api on the server
OWNER = "user_safetycheck"


async def main() -> None:
    await init_db()
    guest = None
    spend_before = await guard.spent_today()
    try:
        async with httpx.AsyncClient(base_url=BASE, timeout=60) as c:
            guest = (await c.post("/auth/demo")).json()["user_id"]
            print(f"demo visitor: {guest}")

            print("\n[1] email")
            drafts = [m for m in await db().fetch(
                "SELECT id, contact_id, subject FROM messages WHERE owner_id = $1 AND status = 'draft' AND kind = 'email' "
                "AND body NOT LIKE '%[confirm%' ORDER BY created_at", guest)]
            r = (await c.post(f"/outreach/messages/{drafts[0]['id']}/send")).json()
            print(f"    approve & send -> status={r['status']} dry_run={r['dry_run']} delivered_to={r['to_email']} "
                  f"(real address {r['real_to_email']} never used); subject {r['subject'][:40]!r}")
            assert r["status"] == "sent" and r["dry_run"] and r["to_email"] == "demo-inbox@example.com"

            print("\n[2] phone")
            contact = drafts[0]["contact_id"]
            chk = (await c.get("/calls/check", params={"contact_id": contact})).json()
            res = await c.post("/calls", json={"contact_id": contact, "channel": "phone"})
            print(f"    check: allowed={chk['allowed']} | {chk['reason']}\n    start -> HTTP {res.status_code}: {res.json()['detail']}")
            assert not chk["allowed"] and res.status_code == 429

            print("\n[3] daily limits")
            await db().execute("INSERT INTO demo_usage (owner_id, day, kind, amount) VALUES ($1, current_date, 'rehearsal', 4) "
                               "ON CONFLICT (owner_id, day, kind) DO UPDATE SET amount = 4", guest)
            fifth = await c.post("/calls/rehearse", json={"contact_id": contact})
            if fifth.status_code == 200:
                await asyncio.sleep(2)
                await c.post(f"/calls/{fifth.json()['id']}/end")  # we only needed it to start
            sixth = await c.post("/calls/rehearse", json={"contact_id": contact})
            print(f"    5th rehearsal -> HTTP {fifth.status_code}; 6th -> HTTP {sixth.status_code}: {sixth.json()['detail']}")
            assert fifth.status_code == 200 and sixth.status_code == 429
            await db().execute("INSERT INTO demo_usage (owner_id, day, kind, amount) VALUES ($1, current_date, 'discovery', 3) "
                               "ON CONFLICT (owner_id, day, kind) DO UPDATE SET amount = 3", guest)
            fourth = await c.post("/discover", json={"goal": "LED distributors in Spain for small hotels"})
            print(f"    4th search -> HTTP {fourth.status_code}: {fourth.json()['detail']}")
            assert fourth.status_code == 429
            limits = (await c.get("/demo/limits")).json()
            print(f"    left today: { {k: v['limit'] - v['used'] for k, v in limits['limits'].items()} }")
            await guard.check("user_demo", "rehearsal", 100)  # our own accounts: never limited
            print("    our shared test account: not limited")

            print("\n[4] the shared daily AI budget")
            await db().execute("INSERT INTO demo_spend (day, usd) VALUES (current_date, $1) "
                               "ON CONFLICT (day) DO UPDATE SET usd = $1", 1_000_000.0)
            drafted = await c.post("/outreach/drafts", json={"contact_id": contact, "regenerate": True})
            print(f"    a new AI draft with the budget used up -> HTTP {drafted.status_code}: {drafted.json()['detail'][:90]}…")
            assert drafted.status_code == 429
            today = await c.get("/today")
            print(f"    Today still opens (no AI needed): HTTP {today.status_code}")
            assert today.status_code == 200

        print("\n[5] live phone calls only in their working hours")
        os.environ["OUTREACH_TEST_MODE"] = "false"
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await db().execute("INSERT INTO users (user_id, email) VALUES ($1, 'safety@bridge.local')", OWNER)
        from company_profile import DEMO_PROFILE, save_profile
        await save_profile(OWNER, DEMO_PROFILE)
        p = await store.ensure_people(OWNER, country="Spain", company="Hours Check SL", contact="Hours team")
        await store.update_node(OWNER, p["contact"]["id"], data={"phone": "+34911000123", "email": "info@hours.example"})
        await db().execute("""INSERT INTO meetings (id, owner_id, contact_id, start_utc, end_utc, status, title, contact_tz, owner_tz, ics_uid)
                              VALUES ('mt_hours', $1, $2, now() + interval '3 days', now() + interval '3 days 30 minutes',
                                      'invited', 'Call', 'Europe/Madrid', 'Asia/Shanghai', 'u')""", OWNER, p["contact"]["id"])
        cases = [(datetime(2026, 12, 12, 10, 0, tzinfo=timezone.utc), False, "Saturday 11:00 Madrid"),
                 (datetime(2026, 12, 8, 19, 30, tzinfo=timezone.utc), False, "Tuesday 20:30 Madrid"),
                 (datetime(2026, 12, 8, 10, 0, tzinfo=timezone.utc), True, "Tuesday 11:00 Madrid")]
        for now, want, label in cases:
            d = await may_call(OWNER, p["contact"]["id"], "phone", now=now)
            print(f"    {label}: allowed={d.allowed} | {d.reason}")
            assert d.allowed == want
        sat = await may_call(OWNER, p["contact"]["id"], "phone", now=cases[0][0])
        assert sat.next_ok_utc.startswith("2026-12-14T08:00"), sat.next_ok_utc  # Monday 09:00 Madrid
        os.environ["OUTREACH_TEST_MODE"] = "true"
        os.environ["CALL_TEST_TO"] = "+14155550123"
        t = await may_call(OWNER, p["contact"]["id"], "phone", now=cases[0][0])
        print(f"    test mode, Saturday: allowed={t.allowed} (calls to your own phone are exempt)")
        assert t.allowed
        print("\nCARD 5.7 CHECK PASSED")
    finally:
        await db().execute("UPDATE demo_spend SET usd = $1 WHERE day = current_date", spend_before)
        await db().execute("DELETE FROM users WHERE user_id = ANY($1::text[])", [x for x in (OWNER, guest) if x])
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
