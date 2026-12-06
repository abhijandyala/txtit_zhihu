"""Phase 3 smoke test over the real HTTP API, as a clean demo user in test mode.

Run from backend/ with the server up:  .venv/bin/python -m scripts.smoke_phase3 [http://localhost:8010]
Start the server with OUTREACH_DRY_RUN=true if OUTREACH_TEST_TO isn't set yet (nothing is delivered then).
It CLEARS the demo user's playbook, searches and emails, then:
  1. seeds Spain's Zhihu notes, runs the (cached) Spain discovery, saves two matches
  2. drafts the Spanish first email (lessons + footer) and approves it
  3. a simulated "Me interesa. ¿El martes a las 17:00?" -> proposes_time, lessons learned, a suggested reply,
     a pending meeting (flagged outside the owner's hours), and the approved invite
  4. a simulated "No gracias." on the second contact -> do-not-contact, and drafting/sending again is refused
"""
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx  # noqa: E402

from core import close_db, db, init_db  # noqa: E402

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8010").rstrip("/") + "/api"
GOAL = "LED distributors in Spain for small hotels"


async def classification(c, contact_id):
    msgs = (await c.get(f"/outreach/threads/{contact_id}")).json()["messages"]
    return [m for m in msgs if m["direction"] == "in"][-1]


async def main() -> None:
    await init_db()
    for t in ("meetings", "messages", "do_not_contact", "discoveries"):
        await db().execute(f"DELETE FROM {t} WHERE owner_id = 'user_demo'")
    await db().execute("DELETE FROM nodes WHERE owner_id = 'user_demo'")
    await db().execute("DELETE FROM inbox_seen WHERE resend_id LIKE 'sim_%'")
    await close_db()

    async with httpx.AsyncClient(base_url=BASE, timeout=300) as c:
        assert (await c.post("/auth/demo", params={"shared": 1})).status_code == 200
        st = (await c.get("/outreach/status")).json()
        print(f"mode: test_mode={st['test_mode']} dry_run={st['dry_run']} test_inbox_set={st['test_inbox_set']} "
              f"replies_set={st['replies_set']}")
        assert st["test_mode"], "the smoke test only runs in test mode"

        print("\n[1] Spain notes + discovery + save two matches")
        seed = (await c.post("/playbook/seed-countries", json={"countries": ["Spain"]})).json()["results"][0]
        spain = {l["id"] for l in seed["created"] + seed["strengthened"]}
        job = (await c.post("/discover", json={"goal": GOAL})).json()["id"]
        t = time.monotonic()
        while (d := (await c.get(f"/discover/{job}")).json())["status"] == "running":
            await asyncio.sleep(2)
        assert d["status"] == "done", d.get("error")
        cands = d["result"]["candidates"]
        with_email = [i for i, m in enumerate(cands) if any(e["kind"] in ("role", "personal") for e in m["contacts"]["emails"])]
        first, second = with_email[0], with_email[1]
        a = (await c.post(f"/discover/{job}/save", json={"candidate_index": first})).json()
        b = (await c.post(f"/discover/{job}/save", json={"candidate_index": second})).json()
        print(f"    discovery {time.monotonic() - t:.0f}s; saved {cands[first]['name']!r} and {cands[second]['name']!r}")

        print("\n[2] Spanish first email: draft, check, approve")
        draft = (await c.post("/outreach/drafts", json={"contact_id": a["contact_id"]})).json()
        print(f"    {draft['language']} | {draft['subject']}\n      " + draft["body"].replace("\n", "\n      ")[:700])
        assert draft["language"] == "Spanish" and "responder \"no\"" in draft["body"] and "Encontramos esta dirección en" in draft["body"]
        assert set(draft["lesson_ids"]) & spain, "follows a Spain lesson"
        sent = (await c.post(f"/outreach/messages/{draft['id']}/send")).json()
        print(f"    sent: status={sent['status']} delivered_to={sent['to_email']} real={sent['real_to_email']} "
              f"dry_run={sent['dry_run']} reply_to={sent['reply_to']}")
        assert sent["status"] == "sent" and sent["real_to_email"] != sent["to_email"], "test mode never reaches the real company"

        print("\n[3] Reply 'Me interesa. ¿El martes a las 17:00?'")
        await c.post("/outreach/dev/simulate-reply", json={"message_id": sent["id"], "text": "Me interesa. ¿El martes a las 17:00?"})
        reply = await classification(c, a["contact_id"])
        k = reply["classification"]
        learned = (k["learned"] or {})
        print(f"    intent={k['intent']} time={[t['start_local'] for t in k['times']]} {k['times'][0]['timezone'] if k['times'] else ''}; "
              f"learned {len(learned.get('created', []))} new / {len(learned.get('strengthened', []))} strengthened")
        assert k["intent"] == "proposes_time" and k["times"][0]["start_local"].endswith("T17:00")
        assert learned.get("created") or learned.get("strengthened"), "the reply teaches the playbook"
        suggestion = next(m for m in (await c.get(f"/outreach/threads/{a['contact_id']}")).json()["messages"]
                          if m["id"] == k["suggested_reply_id"])
        print(f"    suggested reply (draft): {suggestion['body'][:200]!r}…")
        slots = (await c.get("/outreach/slots", params={"contact_id": a["contact_id"]})).json()
        print(f"    slots offered: {[s['contact_local'] for s in slots['slots']]} (window {slots['window_contact']} Madrid)")
        meeting = (await c.get("/outreach/meetings", params={"contact_id": a["contact_id"]})).json()["meetings"][0]
        print(f"    meeting: {meeting['contact_local']} = {meeting['owner_local_zh']}; outside your hours: {meeting['outside_hours']}")
        assert meeting["status"] == "pending" and meeting["outside_hours"]
        invited = (await c.post(f"/outreach/meetings/{meeting['id']}/confirm")).json()
        print(f"    invite approved -> status {invited['status']}, invite email {invited['invite']['status']} "
              f"(subject {invited['invite']['subject'][:70]!r}…)")
        assert invited["status"] == "invited" and invited["invite"]["status"] == "sent"
        r = await c.post(f"/outreach/messages/{suggestion['id']}/send")
        assert r.status_code == 200, r.text
        print("    suggested reply approved and sent")

        print("\n[4] 'No gracias.' on the second contact")
        d2 = (await c.post("/outreach/drafts", json={"contact_id": b["contact_id"]})).json()
        s2 = (await c.post(f"/outreach/messages/{d2['id']}/send")).json()
        await c.post("/outreach/dev/simulate-reply", json={"message_id": s2["id"], "text": "No gracias."})
        k2 = (await classification(c, b["contact_id"]))["classification"]
        print(f"    intent={k2['intent']} blocked={k2['blocked']} learned={bool(k2['learned'])} suggestion={bool(k2['suggested_reply_id'])}")
        assert k2["intent"] == "stop" and k2["blocked"] and not k2["suggested_reply_id"]
        summary = (await c.get("/outreach/summary")).json()
        assert s2["real_to_email"] in summary["blocked"]
        again = await c.post("/outreach/drafts", json={"contact_id": b["contact_id"], "regenerate": True})
        print(f"    drafting again -> HTTP {again.status_code}: {again.json()['detail']}")
        assert again.status_code == 409

        lessons = [n for n in (await c.get("/playbook/graph")).json()["nodes"] if n["kind"] == "lesson"]
        print(f"\nplaybook now has {len(lessons)} lessons; outreach summary: "
              f"{ {cid: v['meeting'] or v['last']['intent'] for cid, v in summary['contacts'].items()} }")
        print("PHASE 3 SMOKE TEST PASSED" + (" (dry run: nothing was delivered)" if st["dry_run"] else ""))


if __name__ == "__main__":
    asyncio.run(main())
