"""Phase 4 smoke test over the real HTTP API, as a clean demo user in test mode.

Run from backend/ with the server up:  .venv/bin/python -m scripts.smoke_phase4 [http://localhost:8010]
It CLEARS the demo user's playbook, searches, emails and calls, then:
  1. seeds Japan's Zhihu notes, runs a Japan discovery and saves two Japanese companies' contacts
  2. Call 1: a rehearsal with the cautious Japanese buyer; it must teach or strengthen a Japan (country) lesson
  3. Call 2: a rehearsal with the OTHER contact; its plan must include that lesson, and an AI judge reads the
     transcript to check the agent applied it
  4. the phone step: only if CALL_TEST_TO and the tunnel are set (it rings your phone and needs you); else reported
"""
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx  # noqa: E402
from pydantic import BaseModel  # noqa: E402

import ai  # noqa: E402
from core import close_db, db, init_db  # noqa: E402

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8010").rstrip("/") + "/api"
GOAL = "LED lighting wholesalers in Japan that supply business hotels"


class Applied(BaseModel):
    reason: str
    applied: bool


JUDGE = """You check whether a sales caller (an AI agent) applied a lesson from earlier calls during a new call.
Answer applied=true if the caller's own words or actions follow the lesson's advice at some point in the call
(acting on it proactively, or handling the situation the way the lesson says when it comes up). Answer false if
the caller ignores it, contradicts it, or the buyer alone brings it up and the caller does not act on it.
Give a one-sentence reason first."""


async def wait_call(c: httpx.AsyncClient, call_id: str, limit: float = 420) -> dict:
    t0 = time.monotonic()
    while time.monotonic() - t0 < limit:
        call = (await c.get(f"/calls/{call_id}")).json()
        if call.get("processed_at") or call["status"] == "failed":
            return call
        await asyncio.sleep(3)
    raise TimeoutError(call_id)


def show_call(call: dict) -> None:
    print(f"    {call['status']} · {call['duration_s']}s · outcome {call['outcome']} · persona {call['persona']}")
    for l in call["transcript"]:
        who = "Bridge" if l["who"] == "agent" else "Buyer "
        print(f"    {l['t']:5.1f}s {who}: {l.get('en') or l['text']}")
    print(f"    summary: {call['summary']}")


async def main() -> None:
    await init_db()
    for t in ("calls", "meetings", "messages", "do_not_contact", "discoveries"):
        await db().execute(f"DELETE FROM {t} WHERE owner_id = 'user_demo'")
    await db().execute("DELETE FROM nodes WHERE owner_id = 'user_demo'")

    async with httpx.AsyncClient(base_url=BASE, timeout=300) as c:
        assert (await c.post("/auth/demo", params={"shared": 1})).status_code == 200
        st = (await c.get("/outreach/status")).json()
        assert st["test_mode"], "the smoke test only runs in test mode"

        print("[1] Japan notes + discovery + two contacts")
        seed = (await c.post("/playbook/seed-countries", json={"countries": ["Japan"]})).json()["results"][0]
        print(f"    seeded {len(seed['created'])} Japan lessons from Zhihu")
        job = (await c.post("/discover", json={"goal": GOAL})).json()["id"]
        t = time.monotonic()
        while (d := (await c.get(f"/discover/{job}")).json())["status"] == "running":
            await asyncio.sleep(3)
        assert d["status"] == "done", d.get("error")
        cands = d["result"]["candidates"]
        print(f"    discovery: {len(cands)} matches in {time.monotonic() - t:.0f}s")
        saved = []
        for i, m in enumerate(cands[:6]):
            s = (await c.post(f"/discover/{job}/save", json={"candidate_index": i})).json()
            if s.get("contact_id") and len(saved) < 2:
                saved.append((s["contact_id"], m["name"]))
        assert len(saved) == 2, "two Japanese contacts"
        print(f"    saved: {saved[0][1]!r} and {saved[1][1]!r}")
        (a, a_name), (b, b_name) = saved

        print(f"\n[2] Call 1: rehearsal with the cautious Japanese buyer at {a_name}")
        call1 = await wait_call(c, (await c.post("/calls/rehearse", json={"contact_id": a, "persona": "Japan"})).json()["id"])
        show_call(call1)
        assert call1["status"] == "completed" and not call1["after_error"], call1.get("after_error")
        learned = call1["learned"]
        taught = learned["created"] + learned["strengthened"]
        for n in taught:
            print(f"    taught: [{n['source']}, strength {n['strength']}] {n['title']}")
        graph = (await c.get("/playbook/graph")).json()
        scope = {n["id"]: n.get("scope") for n in graph["nodes"]}
        japan_ids = {n["id"] for n in graph["nodes"] if n["kind"] == "country" and n["title"] == "Japan"}
        applies = {(l["src"], l["dst"]) for l in graph["links"] if l["kind"] == "applies_to"}
        japan_taught = [n for n in taught if scope.get(n["id"]) == "country" and any((n["id"], j) in applies for j in japan_ids)]
        assert japan_taught, "Call 1 teaches or strengthens a Japan (country-wide) lesson"
        print(f"    Japan-wide lesson(s) from Call 1: {[n['title'] for n in japan_taught]}")

        print(f"\n[3] Call 2: the other Japanese contact, {b_name}")
        call2_id = (await c.post("/calls/rehearse", json={"contact_id": b, "persona": "Japan"})).json()["id"]
        call2 = await wait_call(c, call2_id)
        used = {l["id"] for l in call2["used_lessons"]}
        carried = [n for n in japan_taught if n["id"] in used]
        print(f"    plan used {len(used)} lessons; from Call 1: {[n['title'] for n in carried]}")
        assert carried, "Call 2's plan includes the lesson Call 1 taught"
        show_call(call2)
        transcript = "\n".join(f"{'Caller' if l['who'] == 'agent' else 'Buyer'}: {l.get('en') or l['text']}" for l in call2["transcript"])
        applied = []
        for n in carried:
            v = await ai.ask_json(JUDGE, f"LESSON: {n['title']}\n\nCALL:\n{transcript}", Applied)
            print(f"    judge on \"{n['title'][:70]}…\": {v.applied} ({v.reason})")
            if v.applied:
                applied.append(n)
        print(f"    AI judge: the agent applied {len(applied)}/{len(carried)}: {[n['title'] for n in applied]}")
        assert applied, "the transcript shows the agent applying the lesson"

        print("\n[4] Phone call to your phone")
        chk = (await c.get("/calls/check", params={"contact_id": a})).json()
        if not chk["allowed"] or not chk["public_url_set"]:
            print(f"    NOT RUN: {chk['reason'] if not chk['allowed'] else 'PUBLIC_BASE_URL not set (run scripts/tunnel.sh)'}")
            phone_done = False
        else:
            print(f"    calling {chk['to_number']} now: answer it and talk with the agent")
            call3 = await wait_call(c, (await c.post("/calls", json={"contact_id": a, "channel": "phone"})).json()["id"], 600)
            show_call(call3)
            assert call3["status"] == "completed" and any(l["who"] == "them" for l in call3["transcript"])
            assert "AI" in call3["transcript"][0]["text"]
            phone_done = True

        calls = (await c.get("/calls")).json()["calls"]
        print(f"\n{len(calls)} calls; Calls page outcomes: {[k['outcome'] for k in calls]}")
        print("PHASE 4 SMOKE TEST PASSED" + ("" if phone_done else " (except the phone step: needs CALL_TEST_TO + tunnel)"))
    await close_db()


if __name__ == "__main__":
    asyncio.run(main())
