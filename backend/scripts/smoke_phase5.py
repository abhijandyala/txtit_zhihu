"""Phase 5 smoke test over the real HTTP API. Needs the backend on :8010 and backend/demo/snapshot.json.
Run from backend/: .venv/bin/python -m scripts.smoke_phase5

A fresh Try demo account:
  1. loads in under 3 s: Today, the graph (one connected web around your company), contacts, calls, a learning moment
  2. Today's counts match the database, and the Chinese briefing states the same numbers; "Send it now" records the
     briefing email (never delivered)
  3. it can't send a real email or dial, and stops at the rehearsal limit
Our own clean demo user (the shared test account, reset to the snapshot):
  4. a new Japan rehearsal records used_in links and "applied here" quotes, and a Japan lesson's timeline shows
     taught -> used
(The tour and the 中文 switch are checked in the browser.)
"""
import asyncio
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx  # noqa: E402

import ai  # noqa: E402
import demo  # noqa: E402
from core import close_db, db, init_db  # noqa: E402

BASE = os.environ.get("BRIDGE_API", "http://localhost:8010/api")  # the public https://DOMAIN/api on the server


async def main() -> None:
    assert demo.SNAPSHOT.exists()
    await init_db()
    guest = None
    try:
        async with httpx.AsyncClient(base_url=BASE, timeout=60) as c:
            print("[1] Try demo")
            t0 = time.monotonic()
            guest = (await c.post("/auth/demo")).json()["user_id"]
            today = (await c.get("/today")).json()
            graph = (await c.get("/playbook/graph")).json()
            contacts = (await c.get("/outreach/summary")).json()
            calls = (await c.get("/calls")).json()["calls"]
            took = time.monotonic() - t0
            hub = next(n for n in graph["nodes"] if n["kind"] == "you")
            adj: dict[str, set] = {}
            for l in graph["links"]:
                adj.setdefault(l["src"], set()).add(l["dst"])
                adj.setdefault(l["dst"], set()).add(l["src"])
            seen, todo = {hub["id"]}, [hub["id"]]
            while todo:
                for nb in adj.get(todo.pop(), ()):
                    if nb not in seen:
                        seen.add(nb)
                        todo.append(nb)
            people = [n for n in graph["nodes"] if n["kind"] == "contact"]
            print(f"    {guest}: everything in {took:.2f}s · {len(graph['nodes'])} nodes, {len(seen)} reachable from "
                  f"'{hub['title']}' · {len(people)} contacts · {len(calls)} calls · {len(today['moments'])} learning moments")
            assert took < 3 and people and calls and today["moments"]
            assert len(seen) == len(graph["nodes"]), "one connected web"

            print("\n[2] Today")
            k = today["counts"]
            since = datetime.fromisoformat(today["since"]["from"])
            db_counts = {
                "calls": await db().fetchval("SELECT count(*) FROM calls WHERE owner_id = $1 AND created_at >= $2::timestamptz",
                                             guest, since),
                "drafts": await db().fetchval("SELECT count(*) FROM messages WHERE owner_id = $1 AND status IN ('draft','failed') "
                                              "AND kind = 'email'", guest),
                "emails_sent": await db().fetchval("SELECT count(*) FROM messages WHERE owner_id = $1 AND direction = 'out' "
                                                   "AND status = 'sent' AND sent_at >= $2::timestamptz", guest, since),
            }
            print(f"    counts {k}\n    database {db_counts}")
            assert all(k[x] == db_counts[x] for x in db_counts)
            zh = "\n".join(today["briefing"]["zh"])
            print("    简报: " + zh.replace("\n", "\n          ")[:600])
            check = await ai.quick_yes_no(
                "Do the numbers in this Chinese briefing agree with these counts (no number contradicts them)? Counts: "
                + ", ".join(f"{a}={b}" for a, b in k.items()), zh)
            print(f"    the Chinese briefing agrees with the counts: {check}")
            assert check
            sent = (await c.post("/today/email/send")).json()
            print(f"    Send it now -> sent={sent['sent']} to {sent['to']} dry_run={sent['dry_run']}")
            assert sent["sent"] and sent["dry_run"] and sent["to"] == "demo-inbox@example.com"

            print("\n[3] safe to share")
            draft = await db().fetchrow("SELECT id FROM messages WHERE owner_id = $1 AND status = 'draft' AND kind = 'email' "
                                        "AND body NOT ILIKE '%[confirm%' LIMIT 1", guest)
            r = (await c.post(f"/outreach/messages/{draft['id']}/send")).json()
            phone = await c.post("/calls", json={"contact_id": people[0]["id"], "channel": "phone"})
            await db().execute("INSERT INTO demo_usage (owner_id, day, kind, amount) VALUES ($1, current_date, 'rehearsal', 5) "
                               "ON CONFLICT (owner_id, day, kind) DO UPDATE SET amount = 5", guest)
            rehearse = await c.post("/calls/rehearse", json={"contact_id": people[0]["id"]})
            print(f"    email -> delivered to {r['to_email']} (dry run {r['dry_run']}); phone -> HTTP {phone.status_code}; "
                  f"6th rehearsal -> HTTP {rehearse.status_code}")
            assert r["dry_run"] and r["to_email"] == "demo-inbox@example.com" and phone.status_code == 429 and rehearse.status_code == 429

        if "--demo-only" in sys.argv:  # production: the shared test login is off, so only the Try demo parts run
            print("\nPHASE 5 SMOKE TEST PASSED (Try demo parts)")
            return
        print("\n[4] our own clean demo user: a new rehearsal")
        await db().execute("UPDATE users SET is_demo = TRUE WHERE user_id = 'user_demo'")
        await demo.load("user_demo")  # clean: the snapshot story
        async with httpx.AsyncClient(base_url=BASE, timeout=60) as c:
            await c.post("/auth/demo", params={"shared": 1})
            g = (await c.get("/playbook/graph")).json()
            japan = next(n for n in g["nodes"] if n["kind"] == "country" and n["title"] == "Japan")
            jp_contacts = [n["src"] for n in g["links"] if n["kind"] == "in_country" and n["dst"] == japan["id"]
                           and any(x["id"] == n["src"] and x["kind"] == "contact" for x in g["nodes"])]
            called = {k["contact_id"] for k in (await c.get("/calls")).json()["calls"]}
            target = next((x for x in jp_contacts if x not in called), jp_contacts[0])
            used_in_before = sum(1 for l in g["links"] if l["kind"] == "used_in")
            started = (await c.post("/calls/rehearse", json={"contact_id": target})).json()
            t0 = time.monotonic()
            while time.monotonic() - t0 < 400:
                call = (await c.get(f"/calls/{started['id']}")).json()
                if call.get("processed_at"):
                    break
                await asyncio.sleep(4)
            applied = [a for a in call["applied_lessons"] if a["applied"]]
            g2 = (await c.get("/playbook/graph")).json()
            used_in_after = sum(1 for l in g2["links"] if l["kind"] == "used_in")
            print(f"    rehearsal {call['duration_s']}s, {call['outcome']}; carried {len(call['applied_lessons'])} lessons, "
                  f"applied {len(applied)}; used_in links {used_in_before} -> {used_in_after}")
            for a in applied[:3]:
                print(f"      ✓ {a['title'][:80]}\n        “{(a['quote_en'] or a['quote'])[:120]}”")
            assert used_in_after > used_in_before and applied and all(a["quote"] for a in applied)
            # a Japan lesson's story: taught by a conversation, then used
            lessons = [n for n in g2["nodes"] if n["kind"] == "lesson" and any(
                l["kind"] == "applies_to" and l["src"] == n["id"] and l["dst"] == japan["id"] for l in g2["links"])]
            story = None
            for n in lessons:
                tl = (await c.get(f"/playbook/nodes/{n['id']}")).json()["timeline"]
                kinds = [e["type"] for e in tl]
                if "taught" in kinds and "used" in kinds and kinds.index("taught") < len(kinds) - 1 - kinds[::-1].index("used"):
                    story = (n["title"], tl)
                    break
            assert story, "a Japan lesson taught, then used"
            print(f"    Japan lesson: {story[0][:80]}")
            for e in story[1]:
                print(f"      {e['type']:9} {e['at'][:16]} {e.get('source') or e.get('company') or ''} "
                      f"{'(applied)' if e.get('applied') else ''}")
        print("\nPHASE 5 SMOKE TEST PASSED (the tour and 中文 are checked in the browser)")
    finally:
        if guest:
            await db().execute("DELETE FROM users WHERE user_id = $1", guest)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
