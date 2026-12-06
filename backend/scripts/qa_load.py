"""QA card 7.34: load, concurrency and spend accuracy. Runs against the QA backend (scripts/qa_backend.sh), one
uvicorn worker, as in production.  source scripts/qa_env.sh && cd backend && .venv/bin/python -m scripts.qa_load

  1. 20 Try-demo visitors at once, each opening every page's data: p95 per route (target < 500 ms for routes that
     don't call the AI), no errors; the backend's memory before / after
  2. 3 rehearsals + 2 browser calls at the same time: all finish, no line crosses between calls, memory stable
  3. 5 searches at once (5 visitors), and 2 at once for one owner: all finish, or the second waits with a message
  4. spend accuracy: one visitor's actions (a draft, Brief me, a reply, a rehearsal, a search); what guard.note_spend
     recorded vs the usage OpenAI reported for the same requests (tokens per answer, web searches, live-voice tokens):
     the record may not be more than 20% under
  5. slow queries: every query over 200 ms is logged by the backend (core._log_slow); none on the main pages
"""
import asyncio
import re
import statistics
import subprocess
import time
import uuid

import httpx

from scripts.qa_browser_calls import Call
from scripts.qa_common import BASE, OUT, add_cost, client, fresh_owner, log_case, new_bug

import guard  # noqa: E402
from core import close_db, db, init_db  # noqa: E402

CARD = "7.34"
LOG = OUT / "backend.log"
AI_ROUTES = {"/today"}  # may write the briefing with the AI (the demo's is cached)
failed: list[str] = []


def check(label, expected, actual, ok):
    log_case(CARD, label, expected, actual, ok)
    if not ok:
        failed.append(label)


def backend_rss_mb() -> float:
    pids = subprocess.run(["pgrep", "-f", "uvicorn server:app --port 8010"], capture_output=True, text=True).stdout.split()
    total = 0
    for p in pids:
        out = subprocess.run(["ps", "-o", "rss=", "-p", p], capture_output=True, text=True).stdout.strip()
        total += int(out or 0)
    return total / 1024


async def visitor(times: dict, errors: list) -> tuple[str, httpx.AsyncClient]:
    c = client(timeout=60)

    async def get(route: str, path: str, **kw):
        t0 = time.perf_counter()
        r = await c.get(path, **kw)
        times.setdefault(route, []).append((time.perf_counter() - t0) * 1000)
        if r.status_code >= 400:
            errors.append(f"{route} {r.status_code}")
        return r
    t0 = time.perf_counter()
    r = await c.post("/auth/demo")
    times.setdefault("POST /auth/demo (load the demo story)", []).append((time.perf_counter() - t0) * 1000)
    if r.status_code != 200:
        errors.append(f"/auth/demo {r.status_code}")
        return "", c
    uid = r.json()["user_id"]
    for route in ["/auth/me", "/today", "/playbook/graph", "/playbook/moments", "/discover", "/outreach/summary",
                  "/outreach/status", "/calls", "/profile", "/today/email", "/demo/limits"]:
        await get(route, route)
    graph = (await c.get("/playbook/graph")).json()
    lesson = next(n["id"] for n in graph["nodes"] if n["kind"] == "lesson")
    contact = next(n["id"] for n in graph["nodes"] if n["kind"] == "contact")
    jobs = (await c.get("/discover")).json()["discoveries"]
    await get("/playbook/nodes/{id}", f"/playbook/nodes/{lesson}")
    await get("/outreach/threads/{id}", f"/outreach/threads/{contact}")
    await get("/outreach/meetings", "/outreach/meetings", params={"contact_id": contact})
    if jobs:
        await get("/discover/{id}", f"/discover/{jobs[0]['id']}")
    return uid, c


def log_mark() -> int:
    return LOG.stat().st_size if LOG.exists() else 0


def log_since(mark: int) -> str:
    with open(LOG, "rb") as f:
        f.seek(mark)
        return f.read().decode(errors="replace")


async def searches(clients) -> None:
    print("== 3 five searches at once")
    goals = ["LED distributors in Spain for small hotels", "Lighting importers in the UAE for hotel projects",
             "Electrical wholesalers in Brazil", "Lighting wholesalers in Japan for business hotels",
             "LED panel distributors in Germany for offices"]
    starts = await asyncio.gather(*(c.post("/discover", json={"goal": g}) for c, g in zip(clients[5:10], goals)))
    ids = [(c, r.json().get("id")) for c, r in zip(clients[5:10], starts)]
    await asyncio.sleep(2)
    waiting = []
    for c, jid in ids:  # with more than two at once, the rest say they are waiting (in both languages)
        pr = (await c.get(f"/discover/{jid}")).json().get("progress") or {}
        if pr.get("text", "").startswith("Waiting"):
            waiting.append(pr.get("text_zh"))
    t0 = time.monotonic()
    states = {}
    while time.monotonic() - t0 < 600:
        states = {}
        for c, jid in ids:
            states[jid] = (await c.get(f"/discover/{jid}")).json()["status"] if jid else "not started"
        if all(s != "running" for s in states.values()):
            break
        await asyncio.sleep(5)
    took = time.monotonic() - t0
    o, oc = await fresh_owner("load")
    first, second = await asyncio.gather(oc.post("/discover", json={"goal": goals[0] + " (load A)"}),
                                         oc.post("/discover", json={"goal": goals[1] + " (load B)"}))
    both = sorted([first.status_code, second.status_code])
    refused = first if first.status_code == 409 else second
    check("5 searches at once (5 visitors); 2 at once for one owner", "all 5 finish (2 run, the rest wait with a message); the owner's second is refused with a message (409)",
          f"starts {[r.status_code for r in starts]}; waiting at first {len(waiting)} ({waiting[:1]}); ended {list(states.values())} in {took:.0f} s; one owner: {both}, "
          f"message {refused.json().get('detail')!r}",
          all(r.status_code == 200 for r in starts) and all(s == "done" for s in states.values()) and both == [200, 409])
    await db().execute("UPDATE discoveries SET status = 'failed' WHERE owner_id = $1 AND status = 'running'", o)
    await oc.aclose()
    await db().execute("DELETE FROM users WHERE user_id = $1", o)



async def main() -> None:
    await init_db()
    guests: list[str] = []
    clients: list[httpx.AsyncClient] = []
    start_mark = log_mark()
    only_searches = "--searches" in __import__("sys").argv  # re-run just the concurrent searches
    try:
        if only_searches:
            for _ in range(5):
                c = client(timeout=60)
                guests.append((await c.post("/auth/demo")).json()["user_id"])
                clients.append(c)
            clients[:0] = [None] * 5  # the searches use clients[5:10]
            await searches(clients)
            bug = None if not failed else new_bug("P2", "Concurrent searches", "qa_load.py --searches", "all finish", ", ".join(failed), CARD)
            log_case(CARD, "concurrent searches (re-run after the fix)", "all finish or queue with a message", failed or "all passed", not failed, bug)
            return
        print("== 1 twenty visitors at once")
        rss0 = backend_rss_mb()
        times, errors = {}, []
        t0 = time.monotonic()
        res = await asyncio.gather(*(visitor(times, errors) for _ in range(20)))
        wall = time.monotonic() - t0
        for uid, c in res:
            guests.append(uid)
            clients.append(c)
        rss1 = backend_rss_mb()
        table, slow = [], []
        for route, ms in sorted(times.items()):
            p95 = sorted(ms)[max(0, int(len(ms) * 0.95) - 1)]
            table.append(f"{route}: p50 {statistics.median(ms):.0f} / p95 {p95:.0f} ms")
            if route not in AI_ROUTES and not route.startswith("POST") and p95 > 500:
                slow.append(f"{route} p95 {p95:.0f} ms")
        check("20 Try-demo visitors in parallel, every page's data", "p95 < 500 ms on routes that don't call the AI; no errors",
              f"{wall:.1f} s for all; errors {errors or 0}; memory {rss0:.0f} → {rss1:.0f} MB; " + "; ".join(table)
              + (f"; OVER: {slow}" if slow else ""), not slow and not errors)

        print("== 2 three rehearsals and two browser calls at once")
        marks = {}
        jobs = []
        for i, c in enumerate(clients[:3]):  # rehearsals with three different contacts
            g = (await c.get("/playbook/graph")).json()
            companies = {n["id"]: n["title"] for n in g["nodes"] if n["kind"] == "company"}
            works = {l["src"]: l["dst"] for l in g["links"] if l["kind"] == "works_at"}
            contacts = [n for n in g["nodes"] if n["kind"] == "contact" and n["id"] in works]
            ct = contacts[i % len(contacts)]
            r = await c.post("/calls/rehearse", json={"contact_id": ct["id"], "max_turns": 4})
            marks[r.json()["id"]] = (c, companies[works[ct["id"]]])
        rss2 = backend_rss_mb()

        async def browser(c, word):
            g = (await c.get("/playbook/graph")).json()
            cid = next(n["id"] for n in g["nodes"] if n["kind"] == "contact")
            call = await Call(c, cid).open()
            await call.until(lambda: len(call.agent()) >= 1, 40)
            await call.silence(2)
            await call.say(f"Sí, dígame. Le habla la empresa {word}. Somos la empresa {word}.")
            await call.until(lambda: len(call.agent()) >= 2, 30)
            await call.silence(2)
            await call.end()
            return word, await call.processed()
        browser_res = await asyncio.gather(browser(clients[3], "Alfa"), browser(clients[4], "Bravo"))
        reh = {}
        for call_id, (c, company) in marks.items():
            d = {}
            for _ in range(120):
                d = (await c.get(f"/calls/{call_id}")).json()
                if d.get("processed_at") or d.get("status") == "failed":
                    break
                await asyncio.sleep(3)
            reh[call_id] = (company, d)
        rss3 = backend_rss_mb()
        problems = []
        for word, d in browser_res:
            buyer = " ".join(l["text"] for l in d.get("transcript") or [] if l["who"] == "them")
            other = "Bravo" if word == "Alfa" else "Alfa"
            if d.get("status") != "completed" or word.lower() not in buyer.lower() or other.lower() in buyer.lower():
                problems.append(f"browser {word}: {d.get('status')}, buyer {buyer[:60]!r}")
        all_companies = [co for co, _ in reh.values()]
        for call_id, (company, d) in reh.items():
            text = " ".join(l["text"] for l in d.get("transcript") or [])
            crossed = [o for o in all_companies if o != company and o.split()[0].lower() in text.lower() and company.split()[0].lower() not in o.lower()]
            if d.get("status") != "completed" or crossed:
                problems.append(f"rehearsal for {company}: {d.get('status')}, mentions {crossed}")
        check("3 rehearsals + 2 browser calls at the same time", "all finish (completed, processed); no line crosses between calls; memory settles",
              (problems or f"rehearsals {[d.get('status') for _, d in reh.values()]}, browser {[d.get('status') for _, d in browser_res]}")
              if problems else f"all 5 completed and processed; memory {rss1:.0f} → {rss2:.0f} (calls running) → {rss3:.0f} MB after",
              not problems and rss3 < rss1 + 300)

        await searches(clients)

        print("== 4 spend accuracy")
        await asyncio.sleep(20)  # let every background job above settle, so the log and the record are this visitor's alone
        c = clients[10]
        g = (await c.get("/playbook/graph")).json()
        summary = (await c.get("/outreach/summary")).json()["contacts"]
        contacts = [n for n in g["nodes"] if n["kind"] == "contact"]
        fresh = next((n for n in contacts if n["id"] not in summary), contacts[0])
        mark, before = log_mark(), await guard.spent_today()
        r1 = await c.post("/outreach/drafts", json={"contact_id": fresh["id"]})
        r2 = await c.get("/playbook/briefing", params={"contact_id": contacts[1]["id"], "goal": "Second call about samples"})
        sent = None
        for ct in contacts:
            msgs = (await c.get(f"/outreach/threads/{ct['id']}")).json()["messages"]
            sent = next((m for m in msgs if m["direction"] == "out" and m["status"] == "sent"), None)
            if sent:
                break
        r3 = await c.post("/outreach/dev/simulate-reply", json={"message_id": sent["id"], "text": "Gracias, nos interesa. ¿Pueden enviar precios para 500 unidades?"}) if sent else None
        r4 = await c.post("/calls/rehearse", json={"contact_id": contacts[2]["id"], "max_turns": 4})
        r5 = await c.post("/discover", json={"goal": "LED distributors in Portugal for hotels"})
        cid, jid = r4.json().get("id"), r5.json().get("id")
        for _ in range(150):
            d = (await c.get(f"/calls/{cid}")).json()
            j = (await c.get(f"/discover/{jid}")).json()
            if (d.get("processed_at") or d.get("status") == "failed") and j["status"] != "running":
                break
            await asyncio.sleep(4)
        await asyncio.sleep(10)
        recorded = await guard.spent_today() - before
        text = log_since(mark)
        actual, parts = 0.0, {"answers": 0.0, "embeddings": 0.0, "web searches": 0.0, "live voice": 0.0}
        for m in re.finditer(r"ai\.ask_json model=(\S+) tokens_in=(\d+) tokens_out=(\d+)", text):
            parts["answers"] += guard.token_cost(m[1], int(m[2]), int(m[3]))
        for m in re.finditer(r"ai\.embed model=(\S+) tokens_in=(\d+)", text):
            parts["embeddings"] += guard.token_cost(m[1], int(m[2]), 0)
        for m in re.finditer(r"web_search model=(\S+) tokens_in=(\d+) tokens_out=(\d+)", text):
            parts["web searches"] += guard.WEB_SEARCH_USD + guard.token_cost(m[1], int(m[2]), int(m[3]))
        for m in re.finditer(r"ai\.realtime .*usd_tokens=([\d.]+) usd_minutes=([\d.]+)", text):
            parts["live voice"] += float(m[1])
        actual = sum(parts.values())
        under = (actual - recorded) / actual if actual else 0
        check("spend: what the demo cap recorded vs the usage OpenAI reported (one visitor: a draft, Brief me, a reply, a rehearsal, a search)",
              "recorded ≥ 80% of the reported usage (never more than 20% under)",
              f"recorded ${recorded:.3f}; reported ${actual:.3f} ({', '.join(f'{k} ${v:.3f}' for k, v in parts.items())}); "
              f"{'under' if under > 0 else 'over'} by {abs(under):.0%}; requests {[x.status_code if x else None for x in (r1, r2, r3, r4, r5)]}",
              actual > 0 and recorded >= 0.8 * actual)

        print("== 5 slow queries")
        logged = log_since(start_mark)
        slowq = re.findall(r"slow query (\d+) ms: (.{0,120})", logged)
        by_query = {}
        for ms, q in slowq:
            by_query.setdefault(q[:90], []).append(int(ms))
        top = sorted(by_query.items(), key=lambda kv: -max(kv[1]))[:6]
        page_slow = [q for q, _ in top if not re.search(r"INSERT INTO|DELETE FROM|COPY|demo_|UPDATE", q)]
        check("database: queries over 200 ms during all of the above", "none on the main pages (reads); writes while loading demo copies reported",
              f"{len(slowq)} slow queries; worst {[(q[:70], max(v)) for q, v in top]}" if slowq else "none", not page_slow)

        bug = None if not failed else new_bug("P2", "Load / concurrency / spend problems", "qa_load.py", "all targets met", ", ".join(failed), CARD)
        log_case(CARD, "load, concurrency and spend overall", "targets met or bugs logged", failed or "all passed", not failed, bug)
        add_cost(CARD, 3.0, "20 demo visits, 3 rehearsals + 3 browser calls, 6 searches + 1 spend run")
    finally:
        for c in clients:
            if c:
                await c.aclose()
        if guests:
            await db().execute("DELETE FROM users WHERE user_id = ANY($1::text[])", [g for g in guests if g])
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
