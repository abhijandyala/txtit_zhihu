"""Dev check for Card 5.6, the instant demo. Needs the backend on :8010 and backend/demo/snapshot.json.
Run from backend/: .venv/bin/python -m scripts.check_demo

  1. two visitors (separate browsers = separate cookies) click Try demo and get different guest accounts
  2. each opens Today, the playbook graph, contacts and calls in under 3 seconds in total, with the learning moment
     there, and no AI call (Today's briefing comes from the snapshot)
  3. times are shifted: the newest activity in the account is recent (Today counts it as "since yesterday")
  4. Reset demo puts the story back after a change; a non-demo account can't reset
  5. guest accounts older than 24 hours are removed by the sweep
"""
import asyncio
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx  # noqa: E402

import demo  # noqa: E402
from core import close_db, db, init_db  # noqa: E402

BASE = os.environ.get("BRIDGE_API", "http://localhost:8010/api")  # the public https://DOMAIN/api on the server


async def visit(label: str) -> tuple[str, dict]:
    async with httpx.AsyncClient(base_url=BASE, timeout=30) as c:
        t0 = time.monotonic()
        me = (await c.post("/auth/demo")).json()
        t_login = time.monotonic() - t0
        today = (await c.get("/today")).json()
        graph = (await c.get("/playbook/graph")).json()
        summary = (await c.get("/outreach/summary")).json()
        calls = (await c.get("/calls")).json()["calls"]
        total = time.monotonic() - t0
        contacts = [n for n in graph["nodes"] if n["kind"] == "contact"]
        print(f"  {label}: {me['user_id']} · sign-in+load {t_login:.2f}s · all pages {total:.2f}s · "
              f"{len(graph['nodes'])} nodes, {len(contacts)} contacts, {len(summary['contacts'])} threads, {len(calls)} calls, "
              f"{len(today['moments'])} learning moments, briefing cached={today['briefing'].get('cached')}")
        assert me["is_demo"] and me["user_id"].startswith(demo.GUEST_PREFIX)
        assert total < 3, f"opens in under 3 s ({total:.2f}s)"
        assert contacts and calls and today["moments"], "a full demo"
        assert today["briefing"].get("cached") is True, "no AI call to open Today"
        return me["user_id"], {"today": today, "calls": calls, "cookies": dict(c.cookies)}


async def main() -> None:
    assert demo.SNAPSHOT.exists(), "build the snapshot first: scripts/build_demo.py"
    await init_db()
    try:
        print("[1] + [2] two visitors")
        a, A = await visit("visitor A")
        b, B = await visit("visitor B")
        assert a != b, "separate accounts"
        m = A["today"]["moments"][0]
        print(f"  learning moment: {m['lesson']['text'][:80]}…\n    taught by {m['taught'].get('company') or m['taught'].get('source')} "
              f"→ applied with {m['applied']['company']}")

        print("\n[3] times shifted")
        newest = await db().fetchval("SELECT max(created_at) FROM calls WHERE owner_id = $1", a)
        oldest = await db().fetchval("SELECT min(created_at) FROM nodes WHERE owner_id = $1", a)
        age_h = (time.time() - newest.timestamp()) / 3600
        print(f"  newest call {age_h:.1f} h ago; oldest node {(time.time() - oldest.timestamp()) / 3600:.1f} h ago; "
              f"Today counts {A['today']['counts']['calls']} calls since yesterday")
        assert age_h < 24 and A["today"]["counts"]["calls"] > 0
        meet = await db().fetchrow("SELECT start_utc, contact_tz FROM meetings WHERE owner_id = $1 LIMIT 1", a)
        if meet:
            print(f"  meeting at {meet['start_utc'].astimezone(__import__('zoneinfo').ZoneInfo(meet['contact_tz'])):%A %H:%M} their time")

        print("\n[4] Reset demo")
        await db().execute("DELETE FROM nodes WHERE owner_id = $1 AND kind = 'contact'", a)
        async with httpx.AsyncClient(base_url=BASE, timeout=30, cookies=A["cookies"]) as c:
            r = (await c.post("/demo/reset")).json()
            n = len([x for x in (await c.get("/playbook/graph")).json()["nodes"] if x["kind"] == "contact"])
        print(f"  after deleting the contacts, reset took {r['ms']} ms -> {n} contacts again")
        assert n > 0 and r["ms"] < 2000
        async with httpx.AsyncClient(base_url=BASE, timeout=30) as c:
            await c.post("/auth/register", json={"email": f"real-{int(time.time())}@example.com", "password": "not-a-real-pass-1", "name": "Real"})
            denied = await c.post("/demo/reset")
        print(f"  a real account trying to reset -> HTTP {denied.status_code}")
        assert denied.status_code == 403

        print("\n[5] 24-hour sweep")
        await db().execute("UPDATE users SET created_at = now() - interval '25 hours' WHERE user_id = $1", b)
        removed = await demo.sweep_guests()
        still = await db().fetchval("SELECT count(*) FROM users WHERE user_id = ANY($1::text[])", [a, b])
        print(f"  swept {removed} old guest(s); A and B left: {still} (A is new, B was 25 h old)")
        assert still == 1
        print("\nCARD 5.6 CHECK PASSED")
    finally:
        await db().execute("DELETE FROM users WHERE user_id LIKE 'user_guest_%' AND user_id = ANY($1::text[])",
                           [x for x in (locals().get("a"), locals().get("b")) if x])
        await db().execute("DELETE FROM users WHERE email LIKE 'real-%@example.com'")
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
