"""QA card 7.3: Try demo, guests and demo limits. Runs against the QA backend + bridge_qa (scripts/qa_env.sh).

For the strongest check of "a guest can't reach anyone", start the QA backend with real sending switched on:
  OUTREACH_DRY_RUN=false scripts/qa_backend.sh      (test mode stays on and OUTREACH_TEST_TO is empty, so even a
                                                     guard bug could not deliver; guests must still be dry runs)
and with ALLOW_SHARED_DEMO=false to test the production setting (the script reads the same variable to know what
to expect). Run:  source scripts/qa_env.sh && cd backend && .venv/bin/python -m scripts.qa_demo

  1. two visitors at once: separate guests, the full story, under 3 s, and neither can open the other's things
  2. Reset demo puts the story back after each kind of change (contacts deleted, a draft sent, a rehearsal, profile edited)
  3. every daily limit through the API, including requests fired in parallel to slip past it
  4. no guest send or phone path reaches anyone (drafts, an edited "to" address, invites, the briefing email, phone)
  5. the shared daily AI budget: AI actions stop with a friendly message, everything stored still opens
  6. the 24-hour sweep removes old guests and every row they own
  7. ?shared=1 follows ALLOW_SHARED_DEMO
"""
import asyncio
import os
import re
from datetime import datetime, timedelta, timezone

from scripts.qa_common import ROOT, client, fresh_guest, log_case, new_bug, timer, add_cost  # noqa: F401  (guards the database)

import guard  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from settings import settings  # noqa: E402

CARD = "7.3"
DEMO_INBOX = "demo-inbox@example.com"
BACKEND_LOG = ROOT / "docs/qa/out/backend.log"
guests: list[str] = []


async def guest():
    g, c = await fresh_guest()
    guests.append(g)
    return g, c


async def set_usage(owner: str, kind: str, amount: float) -> None:
    await db().execute("""INSERT INTO demo_usage (owner_id, day, kind, amount) VALUES ($1, $2, $3, $4)
                          ON CONFLICT (owner_id, day, kind) DO UPDATE SET amount = $4""",
                       owner, datetime.now(timezone.utc).date(), kind, amount)


async def contacts(c) -> list[dict]:
    return [n for n in (await c.get("/playbook/graph")).json()["nodes"] if n["kind"] == "contact"]


async def clean_draft(owner: str) -> dict:
    return await db().fetchrow("SELECT id, contact_id FROM messages WHERE owner_id = $1 AND status = 'draft' AND kind = 'email' "
                               "AND body NOT LIKE '%[confirm%' ORDER BY created_at LIMIT 1", owner)


# ---------- 1 ----------
async def two_visitors() -> None:
    async def visit():
        t = timer()
        g, c = await guest()
        today, graph, summary, calls = await asyncio.gather(c.get("/today"), c.get("/playbook/graph"),
                                                             c.get("/outreach/summary"), c.get("/calls"))
        return g, c, t(), today.json(), graph.json(), calls.json()["calls"]
    (a, ca, ta, today_a, graph_a, calls_a), (b, cb, tb, _, graph_b, calls_b) = await asyncio.gather(visit(), visit())
    log_case(CARD, "two visitors at once get separate guests", "different user_guest_ ids", f"{a} / {b}",
             a != b and a.startswith("user_guest_") and b.startswith("user_guest_"))
    n_contacts = len([n for n in graph_a["nodes"] if n["kind"] == "contact"])
    full = n_contacts >= 7 and len(calls_a) >= 3 and today_a.get("moments")
    log_case(CARD, "each guest has the full story", "≥7 contacts, ≥3 calls, learning moments",
             f"{n_contacts} contacts, {len(calls_a)} calls, {len(today_a.get('moments') or [])} moments", bool(full))
    log_case(CARD, "both open everything in under 3 s", "< 3 s each", f"{ta:.2f}s / {tb:.2f}s", ta < 3 and tb < 3)
    ids_a = {n["id"] for n in graph_a["nodes"]}
    ids_b = {n["id"] for n in graph_b["nodes"]}
    log_case(CARD, "no shared node ids between the two guests", "0 overlap", f"{len(ids_a & ids_b)} overlap", not ids_a & ids_b)
    contact_a = next(n["id"] for n in graph_a["nodes"] if n["kind"] == "contact")
    probes = {
        "node": await cb.get(f"/playbook/nodes/{contact_a}"),
        "thread": await cb.get(f"/outreach/threads/{contact_a}"),
        "call": await cb.get(f"/calls/{calls_a[0]['id']}"),
        "meetings": await cb.get("/outreach/meetings", params={"contact_id": contact_a}),
    }
    leaks = {k: r.status_code for k, r in probes.items()
             if r.status_code == 200 and (k != "meetings" or r.json().get("meetings"))
             and (k != "thread" or (r.json().get("messages") or r.json().get("thread")))}
    log_case(CARD, "guest B can't open guest A's node, thread, call or meetings", "404 / empty",
             {k: r.status_code for k, r in probes.items()}, not leaks)
    await ca.aclose(); await cb.aclose()


# ---------- 2 ----------
async def reset_after_changes() -> None:
    g, c = await guest()
    base_contacts = len(await contacts(c))
    base_calls = len((await c.get("/calls")).json()["calls"])
    base_sent = await db().fetchval("SELECT count(*) FROM messages WHERE owner_id = $1 AND status = 'sent'", g)
    base_name = (await c.get("/profile")).json()["company_name"]

    async def reset():
        r = await c.post("/demo/reset")
        return r.status_code, r.json().get("ms")

    await db().execute("DELETE FROM nodes WHERE owner_id = $1 AND kind = 'contact'", g)
    code, ms = await reset()
    n = len(await contacts(c))
    log_case(CARD, "Reset after deleting every contact", f"{base_contacts} contacts back", f"{n} contacts ({ms} ms)", code == 200 and n == base_contacts)

    d = await clean_draft(g)
    await c.post(f"/outreach/messages/{d['id']}/send")
    code, ms = await reset()
    sent = await db().fetchval("SELECT count(*) FROM messages WHERE owner_id = $1 AND status = 'sent'", g)
    log_case(CARD, "Reset after sending a draft", f"{base_sent} sent (as before)", f"{sent} sent ({ms} ms)", code == 200 and sent == base_sent)

    contact = (await contacts(c))[0]["id"]
    r = await c.post("/calls/rehearse", json={"contact_id": contact})
    if r.status_code == 200:
        await asyncio.sleep(1.5)
        await c.post(f"/calls/{r.json()['id']}/end")
    code, ms = await reset()
    n_calls = len((await c.get("/calls")).json()["calls"])
    log_case(CARD, "Reset after a rehearsal", f"{base_calls} calls", f"{n_calls} calls ({ms} ms)", code == 200 and n_calls == base_calls)

    prof = (await c.get("/profile")).json()
    prof["company_name"] = "QA Changed Name Ltd"
    await c.put("/profile", json=prof)
    code, ms = await reset()
    name = (await c.get("/profile")).json()["company_name"]
    log_case(CARD, "Reset after editing the company profile", base_name, f"{name} ({ms} ms)", code == 200 and name == base_name)
    await c.aclose()


# ---------- 3 ----------
async def limits() -> None:
    g, c = await guest()
    contact = (await contacts(c))[0]["id"]
    cases = [
        ("discovery", 3, lambda: c.post("/discover", json={"goal": "LED distributors in Spain for small hotels"}), "4th search"),
        ("rehearsal", 5, lambda: c.post("/calls/rehearse", json={"contact_id": contact}), "6th rehearsal"),
        ("browser_seconds", 900, lambda: c.post("/calls", json={"contact_id": contact, "channel": "browser"}), "browser call after 15 min"),
        ("ai_draft", 30, lambda: c.post("/outreach/drafts", json={"contact_id": contact, "regenerate": True}), "31st AI draft"),
    ]
    for kind, full, call, label in cases:
        await set_usage(g, kind, full)
        r = await call()
        detail = r.json().get("detail") if r.headers.get("content-type", "").startswith("application/json") else r.text
        kind_header = r.headers.get("x-limit-kind")
        log_case(CARD, f"limit: {label}", "429, friendly text, X-Limit-Kind header",
                 f"{r.status_code} · {str(detail)[:70]} · header={kind_header}", r.status_code == 429 and kind_header == kind)
    # our own accounts are never limited
    await guard.check("user_demo", "rehearsal", 100)
    log_case(CARD, "non-guest accounts are never limited", "no 429", "no 429", True)

    # parallel requests at the edge of a limit
    async def burst(kind: str, used: float, n: int, call, label: str, allowed: int):
        g2, c2 = await guest()
        k = (await contacts(c2))[0]["id"]
        await set_usage(g2, kind, used)
        rs = await asyncio.gather(*(call(c2, k) for _ in range(n)), return_exceptions=True)
        ok = [r for r in rs if not isinstance(r, Exception) and r.status_code == 200]
        for r in ok:  # end anything that started
            if "/calls" in str(r.request.url):
                await c2.post(f"/calls/{r.json()['id']}/end")
        final = await db().fetchval("SELECT amount FROM demo_usage WHERE owner_id = $1 AND kind = $2 "
                                    "AND day = (now() AT TIME ZONE 'utc')::date", g2, kind)
        codes = sorted(r.status_code if not isinstance(r, Exception) else 0 for r in rs)
        good = len(ok) <= allowed and float(final or 0) <= guard.LIMITS[kind]
        bug = None if good else new_bug("P1", f"Parallel requests slip past the demo {kind} limit",
                                        f"guest at {used}/{guard.LIMITS[kind]}, {n} requests at the same instant",
                                        f"at most {allowed} accepted, usage ≤ limit", f"{len(ok)} accepted, usage {final}", CARD)
        log_case(CARD, f"parallel: {label}", f"≤{allowed} accepted, usage ≤ {guard.LIMITS[kind]}",
                 f"{len(ok)} accepted (codes {codes}), usage now {final}", good, bug)
        await c2.aclose()

    await burst("rehearsal", 4, 5, lambda cc, k: cc.post("/calls/rehearse", json={"contact_id": k}),
                "5 rehearsals at once with 1 left", 1)
    await burst("ai_draft", 29, 4, lambda cc, k: cc.post("/outreach/drafts", json={"contact_id": k, "regenerate": True}),
                "4 AI drafts at once with 1 left", 1)
    await burst("discovery", 2, 3, lambda cc, k: cc.post("/discover", json={"goal": "LED distributors in Spain for small hotels"}),
                "3 searches at once with 1 left", 1)
    await c.aclose()


# ---------- 4 ----------
def resend_posts_since(offset: int) -> int:
    if not BACKEND_LOG.exists():
        return 0
    with BACKEND_LOG.open("rb") as f:
        f.seek(offset)
        text = f.read().decode("utf-8", "replace")
    return len(re.findall(r"POST https://api\.resend\.com/emails", text))


async def nobody_reached() -> None:
    offset = BACKEND_LOG.stat().st_size if BACKEND_LOG.exists() else 0
    g, c = await guest()
    since = await db().fetchval("SELECT now()")  # the demo story already has sent emails (to a placeholder): only count new ones
    # a) approve and send a draft
    d = await clean_draft(g)
    r = (await c.post(f"/outreach/messages/{d['id']}/send")).json()
    log_case(CARD, "guest sends a draft", f"dry run to {DEMO_INBOX}", f"{r.get('status')} dry_run={r.get('dry_run')} to {r.get('to_email')}",
             r.get("dry_run") is True and r.get("to_email") == DEMO_INBOX)
    # b) edit the draft's "to" to an outside address, then send
    d2 = await clean_draft(g)
    edited = await c.put(f"/outreach/messages/{d2['id']}", json={"to_email": "buyer@example.org"})
    r2 = (await c.post(f"/outreach/messages/{d2['id']}/send")).json()
    log_case(CARD, "guest edits the 'to' address to an outside one, then sends", f"still a dry run to {DEMO_INBOX}",
             f"edit {edited.status_code}; {r2.get('status')} dry_run={r2.get('dry_run')} to {r2.get('to_email')} (real_to {r2.get('real_to_email')})",
             r2.get("to_email") == DEMO_INBOX and r2.get("dry_run") is True)
    # c) book + confirm a meeting (the invite)
    contact = d["contact_id"]
    start = (datetime.now(timezone.utc) + timedelta(days=3)).replace(hour=9, minute=0, second=0, microsecond=0)
    m = await c.post("/outreach/meetings", json={"contact_id": contact, "start_utc": start.isoformat()})
    conf = await c.post(f"/outreach/meetings/{m.json()['id']}/confirm") if m.status_code == 200 else m
    inv = await db().fetchrow("SELECT to_email, status FROM messages WHERE owner_id = $1 AND kind = 'invite' ORDER BY created_at DESC LIMIT 1", g)
    log_case(CARD, "guest confirms a meeting (calendar invite)", f"invite recorded to {DEMO_INBOX}",
             f"book {m.status_code}, confirm {conf.status_code}, invite to {inv and inv['to_email']}",
             conf.status_code == 200 and inv is not None and inv["to_email"] == DEMO_INBOX)
    # d) Today: send the briefing email now
    b = await c.post("/today/email/send")
    dig = await db().fetchrow("SELECT to_email, dry_run FROM owner_digests WHERE owner_id = $1 ORDER BY sent_at DESC NULLS LAST LIMIT 1", g)
    log_case(CARD, "guest presses Send it now (briefing email)", f"recorded to {DEMO_INBOX}, dry run",
             f"{b.status_code} {str(b.json())[:60]} · row {dict(dig) if dig else None}",
             b.status_code in (200, 409) and (dig is None or (dig["to_email"] == DEMO_INBOX and dig["dry_run"])))
    # e) phone
    chk = (await c.get("/calls/check", params={"contact_id": contact})).json()
    ph = await c.post("/calls", json={"contact_id": contact, "channel": "phone"})
    log_case(CARD, "guest tries a phone call", "check says no; POST /calls -> 429", f"allowed={chk.get('allowed')}; {ph.status_code}",
             chk.get("allowed") is False and ph.status_code == 429)
    # every 'sent' message of this guest went to the placeholder inbox, and Resend was never asked to send
    odd = await db().fetch("SELECT kind, to_email FROM messages WHERE owner_id = $1 AND direction = 'out' AND status = 'sent' "
                           "AND to_email <> $2 AND sent_at >= $3", g, DEMO_INBOX, since)
    old = await db().fetch("SELECT DISTINCT to_email FROM messages WHERE owner_id = $1 AND direction = 'out' AND status = 'sent' "
                           "AND sent_at < $2", g, since)
    log_case(CARD, "the demo story's earlier sent emails went to placeholders only", "@example.com addresses",
             [r["to_email"] for r in old], all(r["to_email"].endswith("@example.com") for r in old))
    posts = resend_posts_since(offset)
    log_case(CARD, "every message the guest 'sent' is a placeholder dry run; no Resend send request",
             f"0 elsewhere, 0 Resend POSTs (backend dry run: {settings.outreach_dry_run})",
             f"{len(odd)} elsewhere, {posts} Resend POSTs", not odd and posts == 0)
    await c.aclose()


# ---------- 5 ----------
async def budget() -> None:
    g, c = await guest()
    talked = (await c.get("/outreach/summary")).json()["contacts"]
    contact = next(n["id"] for n in await contacts(c) if n["id"] not in talked)  # never emailed: the draft would need the AI
    before = await guard.spent_today()
    try:
        await db().execute("INSERT INTO demo_spend (day, usd) VALUES (current_date, $1) ON CONFLICT (day) DO UPDATE SET usd = $1",
                           1_000_000.0)  # far over any cap (the backend may run with a raised one)
        r = await c.post("/outreach/drafts", json={"contact_id": contact, "regenerate": True})
        log_case(CARD, "shared AI budget used up: a new AI draft", "429 with the budget message",
                 f"{r.status_code} {str(r.json().get('detail'))[:70]}", r.status_code == 429 and "budget" in str(r.json().get("detail")))
        rs = {p: (await c.get(p)).status_code for p in ("/today", "/playbook/graph", "/calls", "/outreach/summary")}
        log_case(CARD, "budget used up: stored things still open", "all 200", rs, all(v == 200 for v in rs.values()))
    finally:
        await db().execute("UPDATE demo_spend SET usd = $1 WHERE day = current_date", before)
    await c.aclose()


# ---------- 6 ----------
async def sweep() -> None:
    import demo
    g, c = await guest()
    await c.aclose()
    tables = [r["table_name"] for r in await db().fetch(
        "SELECT table_name FROM information_schema.columns WHERE table_schema = 'public' AND column_name = 'owner_id'")]
    owned = {t: await db().fetchval(f"SELECT count(*) FROM {t} WHERE owner_id = $1", g) for t in tables}
    await db().execute("UPDATE users SET created_at = now() - interval '25 hours' WHERE user_id = $1", g)
    removed = await demo.sweep_guests()
    left = {t: n for t in tables if (n := await db().fetchval(f"SELECT count(*) FROM {t} WHERE owner_id = $1", g))}
    user_left = await db().fetchval("SELECT count(*) FROM users WHERE user_id = $1", g)
    log_case(CARD, "24-hour sweep removes an old guest and everything it owns",
             f"user + rows in {sum(1 for v in owned.values() if v)} tables gone",
             f"swept {removed}; user left {user_left}; rows left {left or 'none'}", user_left == 0 and not left)


# ---------- 7 ----------
async def shared_setting() -> None:
    expect_shared = os.environ.get("ALLOW_SHARED_DEMO", "true").lower() == "true"
    async with client() as c:
        me = (await c.post("/auth/demo", params={"shared": 1})).json()
    if me["user_id"].startswith("user_guest_"):
        guests.append(me["user_id"])
    got_shared = not me["user_id"].startswith("user_guest_")
    log_case(CARD, f"?shared=1 with ALLOW_SHARED_DEMO={'true' if expect_shared else 'false'}",
             "the shared test account" if expect_shared else "a fresh guest", me["user_id"], got_shared == expect_shared)


async def main() -> None:
    await init_db()
    try:
        for step in (two_visitors, reset_after_changes, limits, nobody_reached, budget, sweep, shared_setting):
            print(f"\n== {step.__name__}")
            await step()
    finally:
        if guests:
            await db().execute("DELETE FROM users WHERE user_id = ANY($1::text[])", guests)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
