"""QA card 7.4: accounts, sessions and owner isolation. Runs against the QA backend + bridge_qa (scripts/qa_env.sh).
  source scripts/qa_env.sh && cd backend && .venv/bin/python -m scripts.qa_isolation

  1. register / sign in / sign out: good account, duplicate, bad email, short password, wrong password vs unknown
     email (same answer), email case, the old cookie stops working, cookie flags
  2. isolation sweep: owner A (a demo guest: it has every kind of object) vs attacker B (a real owner) and C (another
     guest). Every route in /api/openapi.json is classified; each route that takes an id is called with A's ids and
     must answer 404/403/409 without A's content; list routes must not show any of A's content; A's things must be
     unchanged afterwards. The script fails if a route is missing from the table (new routes must be added).
  3. no cookie: every non-public route answers 401
  4. WebSockets: B opening A's live call feed or A's browser-call stream is refused
  5. Twilio status webhook: unsigned or forged requests get 403
"""
import asyncio
import json
from datetime import datetime, timedelta, timezone

import httpx
import websockets

from scripts.qa_common import BASE, PASSWORD, client, fresh_guest, fresh_owner, log_case, new_bug

from core import close_db, db, init_db  # noqa: E402

CARD = "7.4"
cleanup: list[str] = []
PUBLIC = {("GET", "/api/health"), ("POST", "/api/auth/demo"), ("POST", "/api/auth/login"),
          ("POST", "/api/auth/register"), ("POST", "/api/auth/logout")}


# ---------- 1 ----------
async def accounts() -> None:
    email = f"QA-Case-{datetime.now():%H%M%S%f}@Example.com"
    async with client() as c:
        r = await c.post("/auth/register", json={"email": email, "password": PASSWORD, "name": "QA"})
        user = r.json().get("user_id")
        cleanup.append(user)
        cookie = r.headers.get("set-cookie", "")
        flags = {f: f.lower() in cookie.lower() for f in ("HttpOnly", "SameSite", "Path=/", "Secure")}
        log_case(CARD, "register a good account", "200 + session cookie (HttpOnly, SameSite, Path=/)",
                 f"{r.status_code} · flags {flags}", r.status_code == 200 and flags["HttpOnly"] and flags["SameSite"])
        log_case(CARD, "cookie Secure flag follows COOKIE_SECURE", "absent locally (COOKIE_SECURE=false); present in production (checked in 6.1)",
                 f"Secure={flags['Secure']}", not flags["Secure"])
        me = await c.get("/auth/me")
        await c.post("/auth/logout")
        old = httpx.Cookies({"session_token": c.cookies.get("session_token") or ""})
    async with client(cookies=old) as c:
        after = await c.get("/auth/me")
    log_case(CARD, "sign out: the old cookie stops working", "me 200 before, 401 after", f"{me.status_code} → {after.status_code}",
             me.status_code == 200 and after.status_code == 401)
    async with client() as c:
        dup = await c.post("/auth/register", json={"email": email.lower(), "password": PASSWORD, "name": "QA"})
        bad = await c.post("/auth/register", json={"email": "not-an-email", "password": PASSWORD, "name": "QA"})
        short = await c.post("/auth/register", json={"email": f"short-{datetime.now():%f}@example.com", "password": "abc", "name": "QA"})
        case = await c.post("/auth/login", json={"email": email.upper(), "password": PASSWORD})
        wrong = await c.post("/auth/login", json={"email": email, "password": "wrong-password-123"})
        unknown = await c.post("/auth/login", json={"email": f"nobody-{datetime.now():%f}@example.com", "password": "wrong-password-123"})
    log_case(CARD, "register the same email again (different case)", "refused (4xx)", dup.status_code, 400 <= dup.status_code < 500)
    log_case(CARD, "register with a bad email", "422", bad.status_code, bad.status_code == 422)
    log_case(CARD, "register with a 3-character password", "refused (4xx)", short.status_code, 400 <= short.status_code < 500)
    if short.status_code == 200:
        cleanup.append(short.json().get("user_id"))
    log_case(CARD, "sign in with the email in different case", "200", case.status_code, case.status_code == 200)
    same = wrong.status_code == unknown.status_code and wrong.json().get("detail") == unknown.json().get("detail")
    log_case(CARD, "wrong password vs unknown email give the same answer", "same status + message",
             f"{wrong.status_code} {wrong.json().get('detail')!r} / {unknown.status_code} {unknown.json().get('detail')!r}", same)


# ---------- 2 + 3 ----------
async def a_things(a: str) -> dict:
    q = lambda sql: db().fetchval(sql, a)  # noqa: E731
    t = {
        "contact": await q("SELECT id FROM nodes WHERE owner_id = $1 AND kind = 'contact' ORDER BY created_at LIMIT 1"),
        "lesson": await q("SELECT id FROM nodes WHERE owner_id = $1 AND kind = 'lesson' ORDER BY created_at LIMIT 1"),
        "message": await q("SELECT id FROM messages WHERE owner_id = $1 AND status = 'draft' ORDER BY created_at LIMIT 1"),
        "meeting": await q("SELECT id FROM meetings WHERE owner_id = $1 LIMIT 1"),
        "call": await q("SELECT id FROM calls WHERE owner_id = $1 ORDER BY created_at LIMIT 1"),
        "job": await q("SELECT id FROM discoveries WHERE owner_id = $1 LIMIT 1"),
    }
    # unique text only A has (another demo guest shares the demo story, so shared text proves nothing)
    tag = f"QA-ONLY-A-{a[-8:]}"
    await db().execute("UPDATE nodes SET title = title || ' ' || $2 WHERE id = $1", t["contact"], tag + "-contact")
    await db().execute("UPDATE nodes SET title = title || ' ' || $2 WHERE id = $1", t["lesson"], tag + "-lesson")
    await db().execute("UPDATE messages SET subject = subject || ' ' || $2 WHERE id = $1", t["message"], tag + "-subject")
    await db().execute("UPDATE calls SET summary = $2 || ' ' || summary WHERE id = $1", t["call"], tag + "-call")
    # A's content that must never show up in someone else's response
    rows = await db().fetch("""SELECT title FROM nodes WHERE owner_id = $1 AND kind IN ('contact', 'company', 'lesson')
                               UNION ALL SELECT subject FROM messages WHERE owner_id = $1 AND subject <> ''
                               UNION ALL SELECT left(summary, 40) FROM calls WHERE owner_id = $1 AND summary <> ''""", a)
    t["markers"] = sorted({r[0] for r in rows if r[0] and len(r[0]) >= 12} | {tag})
    t["tag"] = tag
    t["snapshot"] = await db().fetchrow(
        """SELECT (SELECT body FROM messages WHERE id = $1) AS draft_body, (SELECT status FROM messages WHERE id = $1) AS draft_status,
                  (SELECT status FROM meetings WHERE id = $2) AS meeting_status, (SELECT status FROM calls WHERE id = $3) AS call_status,
                  (SELECT title FROM nodes WHERE id = $4) AS lesson_title""", t["message"], t["meeting"], t["call"], t["lesson"])
    return t


def routes_from(spec: dict) -> list[tuple[str, str]]:
    return sorted((m.upper(), p) for p, ms in spec["paths"].items() for m in ms)


def probe_table(t: dict) -> dict:
    """How the attacker calls each route with A's ids. kind: 'id' (must be refused), 'list' (must not show A's
    content), 'own' (acts on the caller's own data only, no foreign id possible), 'public'."""
    soon = (datetime.now(timezone.utc) + timedelta(days=3)).replace(hour=9, minute=0, second=0, microsecond=0).isoformat()
    c, m = t["contact"], t["message"]
    return {
        ("GET", "/api/calls/{call_id}"): ("id", {"url": f"/calls/{t['call']}"}),
        ("POST", "/api/calls/{call_id}/end"): ("id", {"url": f"/calls/{t['call']}/end"}),
        ("POST", "/api/calls"): ("id", {"url": "/calls", "json": {"contact_id": c, "channel": "browser"}}),
        ("POST", "/api/calls/rehearse"): ("id", {"url": "/calls/rehearse", "json": {"contact_id": c}}),
        ("GET", "/api/calls/check"): ("id", {"url": "/calls/check", "params": {"contact_id": c, "channel": "phone"}}),
        ("GET", "/api/calls"): ("list", {"url": "/calls", "params": {"contact_id": c}}),
        ("GET", "/api/discover/{job_id}"): ("id", {"url": f"/discover/{t['job']}"}),
        ("POST", "/api/discover/{job_id}/save"): ("id", {"url": f"/discover/{t['job']}/save", "json": {"candidate_index": 0}}),
        ("POST", "/api/outreach/dev/simulate-reply"): ("id", {"url": "/outreach/dev/simulate-reply", "json": {"message_id": m, "text": "Me interesa."}}),
        ("POST", "/api/outreach/drafts"): ("id", {"url": "/outreach/drafts", "json": {"contact_id": c}}),
        ("POST", "/api/outreach/meetings"): ("id", {"url": "/outreach/meetings", "json": {"contact_id": c, "start_utc": soon}}),
        ("GET", "/api/outreach/meetings"): ("list", {"url": "/outreach/meetings", "params": {"contact_id": c}}),
        ("POST", "/api/outreach/meetings/{meeting_id}/confirm"): ("id", {"url": f"/outreach/meetings/{t['meeting']}/confirm"}),
        ("PUT", "/api/outreach/messages/{message_id}"): ("id", {"url": f"/outreach/messages/{m}", "json": {"subject": "QA hijack"}}),
        ("POST", "/api/outreach/messages/{message_id}/send"): ("id", {"url": f"/outreach/messages/{m}/send"}),
        ("GET", "/api/outreach/slots"): ("id", {"url": "/outreach/slots", "params": {"contact_id": c}}),
        ("GET", "/api/outreach/threads/{contact_id}"): ("id", {"url": f"/outreach/threads/{c}"}),
        ("POST", "/api/outreach/contacts/{contact_id}/block"): ("id", {"url": f"/outreach/contacts/{c}/block"}),
        ("DELETE", "/api/outreach/contacts/{contact_id}/block"): ("id", {"url": f"/outreach/contacts/{c}/block"}),
        ("POST", "/api/calls/{call_id}/retry-summary"): ("id", {"url": f"/calls/{t['call']}/retry-summary"}),
        ("GET", "/api/playbook/briefing"): ("id", {"url": "/playbook/briefing", "params": {"contact_id": c}}),
        ("GET", "/api/playbook/nodes/{node_id}"): ("id", {"url": f"/playbook/nodes/{t['lesson']}"}),
        ("POST", "/api/playbook/nodes/{node_id}/rewrite"): ("id", {"url": f"/playbook/nodes/{t['lesson']}/rewrite"}),
        ("POST", "/api/playbook/nodes/{node_id}/rewrite/accept"): ("id", {"url": f"/playbook/nodes/{t['lesson']}/rewrite/accept",
                                                                         "json": {"text": "QA hijacked this lesson text", "zh": ""}}),
        # list / read-your-own routes: must never show A's content
        ("GET", "/api/discover"): ("list", {"url": "/discover"}),
        ("GET", "/api/outreach/summary"): ("list", {"url": "/outreach/summary"}),
        ("GET", "/api/outreach/status"): ("list", {"url": "/outreach/status"}),
        ("GET", "/api/playbook/graph"): ("list", {"url": "/playbook/graph"}),
        ("GET", "/api/playbook/moments"): ("list", {"url": "/playbook/moments"}),
        ("GET", "/api/playbook/export"): ("list", {"url": "/playbook/export"}),
        ("GET", "/api/today"): ("list", {"url": "/today"}),
        ("GET", "/api/today/email"): ("list", {"url": "/today/email"}),
        ("GET", "/api/profile"): ("list", {"url": "/profile"}),
        ("GET", "/api/demo/limits"): ("list", {"url": "/demo/limits"}),
        ("GET", "/api/calls/personas"): ("list", {"url": "/calls/personas"}),
        ("GET", "/api/auth/me"): ("list", {"url": "/auth/me"}),
        # act only on the caller's own data (no way to name A's things); not probed with A's ids
        ("POST", "/api/discover"): ("own", None), ("POST", "/api/outreach/check"): ("own", None),
        ("POST", "/api/playbook/interactions"): ("own", None), ("POST", "/api/playbook/seed-countries"): ("own", None),
        ("PUT", "/api/profile"): ("own", None), ("PUT", "/api/profile/language"): ("own", None),
        ("POST", "/api/today/email/send"): ("own", None), ("POST", "/api/demo/reset"): ("own", None),
        **{k: ("public", None) for k in PUBLIC},
    }


def leaked(text: str, markers: list[str]) -> list[str]:
    return [mk for mk in markers if mk in text or (mk.startswith("QA-ONLY-A-") and mk in text)]


async def own_text(owner: str) -> set:
    """Text the attacker legitimately owns (another demo guest has the same demo story): not a leak."""
    rows = await db().fetch("""SELECT title FROM nodes WHERE owner_id = $1 UNION ALL SELECT subject FROM messages WHERE owner_id = $1
                               UNION ALL SELECT left(summary, 40) FROM calls WHERE owner_id = $1""", owner)
    return {r[0] for r in rows if r[0]}


async def sweep(attacker: str, c: httpx.AsyncClient, t: dict, table: dict, attacker_id: str) -> tuple[int, list]:
    problems = []
    probed = 0
    mine = await own_text(attacker_id)
    t = {**t, "markers": [mk for mk in t["markers"] if mk not in mine]}
    for (method, path), (kind, req) in table.items():
        if kind not in ("id", "list"):
            continue
        probed += 1
        r = await c.request(method, req["url"], params=req.get("params"), json=req.get("json"))
        body = r.content.decode("utf-8", "replace") if not req["url"].endswith("/export") else r.content.decode("latin-1")
        found = leaked(body, t["markers"])
        if kind == "id":
            ok = r.status_code in (403, 404, 409, 422) and not found
            if path in ("/api/calls/check",) and r.status_code == 200:  # an answer about "may I call", must still say no
                ok = not found and r.json().get("allowed") is False
        else:
            ok = r.status_code in (200, 403, 404) and not found
        if r.status_code == 200 and method == "POST" and path.startswith("/api/calls") and isinstance(r.json(), dict) and r.json().get("id"):
            await c.post(f"/calls/{r.json()['id']}/end")  # stop anything that wrongly started
        if not ok:
            problems.append((method, path, r.status_code, found[:2]))
        print(f"    {'ok ' if ok else 'BAD'} {attacker} {method} {path} -> {r.status_code}{' LEAK ' + str(found[:2]) if found else ''}")
    return probed, problems


async def isolation() -> None:
    a, ca = await fresh_guest()
    cleanup.append(a)
    b, cb = await fresh_owner("isolation-b")
    cleanup.append(b)
    c_id, cc = await fresh_guest()
    cleanup.append(c_id)
    t = await a_things(a)
    async with client() as anon:
        spec = (await anon.get("/openapi.json")).json()
    table = probe_table(t)
    routes = routes_from(spec)
    missing = [r for r in routes if r not in table]
    log_case(CARD, "every route in openapi.json is in the isolation table", f"{len(routes)} of {len(routes)}",
             f"{len(routes) - len(missing)} of {len(routes)}" + (f"; missing {missing}" if missing else ""), not missing)
    total = []
    for name, cl, who in (("B (real owner)", cb, b), ("C (another guest)", cc, c_id)):
        probed, problems = await sweep(name, cl, t, table, who)
        bug = None
        if problems:
            bug = new_bug("P0", f"Owner isolation: {name} reached owner A's data", f"{len(problems)} routes", "404/403, no content",
                          "; ".join(f"{m} {p} -> {s} {f}" for m, p, s, f in problems), CARD)
        log_case(CARD, f"isolation sweep as {name} with A's ids", f"{probed} routes refused or empty, no A content",
                 f"{probed - len(problems)} of {probed} OK" + (f"; {problems}" if problems else ""), not problems, bug)
        total += problems
    after = await db().fetchrow(
        """SELECT (SELECT body FROM messages WHERE id = $1) AS draft_body, (SELECT status FROM messages WHERE id = $1) AS draft_status,
                  (SELECT status FROM meetings WHERE id = $2) AS meeting_status, (SELECT status FROM calls WHERE id = $3) AS call_status,
                  (SELECT title FROM nodes WHERE id = $4) AS lesson_title""", t["message"], t["meeting"], t["call"], t["lesson"])
    log_case(CARD, "A's draft, meeting, call and lesson unchanged after both sweeps", "identical", "identical" if dict(after) == dict(t["snapshot"]) else
             f"changed: { {k: (t['snapshot'][k], after[k]) for k in after.keys() if after[k] != t['snapshot'][k]} }", dict(after) == dict(t["snapshot"]))

    # 3: no cookie at all
    unauth = []
    async with client() as anon:
        for (method, path), (kind, req) in table.items():
            if kind == "public":
                continue
            url = req["url"] if req else path.replace("/api", "", 1)
            r = await anon.request(method, url, params=(req or {}).get("params"), json=(req or {}).get("json") or ({} if method in ("POST", "PUT") else None))
            if r.status_code != 401:
                unauth.append((method, path, r.status_code))
    log_case(CARD, "no cookie: every non-public route", "401", "all 401" if not unauth else f"not 401: {unauth}", not unauth)

    # 4: WebSockets
    ws_base = BASE.replace("http", "ws", 1)
    refused = []
    try:
        async with websockets.connect(f"{ws_base}/calls/{t['call']}/events",
                                      additional_headers={"Cookie": f"session_token={cb.cookies.get('session_token')}"}) as ws:
            msg = await asyncio.wait_for(ws.recv(), 5)
            refused.append(("events", f"received {str(msg)[:60]}"))
    except websockets.exceptions.ConnectionClosed as e:
        refused.append(("events", f"closed {e.rcvd.code if e.rcvd else '?'}"))
    except (websockets.exceptions.InvalidStatus, OSError) as e:
        refused.append(("events", f"refused {getattr(getattr(e, 'response', None), 'status_code', e)}"))
    except asyncio.TimeoutError:
        refused.append(("events", "open but silent"))
    contact = t["contact"]
    start = await ca.post("/calls", json={"contact_id": contact, "channel": "browser"})
    if start.status_code == 200:
        sp = start.json()["stream_path"]
        try:
            async with websockets.connect(f"{ws_base.rsplit('/api', 1)[0]}{sp}",
                                          additional_headers={"Cookie": f"session_token={cb.cookies.get('session_token')}"}) as ws:
                msg = await asyncio.wait_for(ws.recv(), 5)
                refused.append(("browser stream", f"received {str(msg)[:60]}"))
        except websockets.exceptions.ConnectionClosed as e:
            refused.append(("browser stream", f"closed {e.rcvd.code if e.rcvd else '?'}"))
        except (websockets.exceptions.InvalidStatus, OSError) as e:
            refused.append(("browser stream", f"refused {e}"))
        except asyncio.TimeoutError:
            refused.append(("browser stream", "open but silent"))
        await ca.post(f"/calls/{start.json()['id']}/end")
    else:
        refused.append(("browser stream", f"A could not start a browser call ({start.status_code}); not tested"))
    ws_ok = all(not s.startswith("received") and s != "open but silent" for _, s in refused)
    log_case(CARD, "B opens A's live call feed and A's browser-call stream", "refused / closed", refused, ws_ok,
             None if ws_ok else new_bug("P0", "WebSocket isolation", "B connects with its cookie to A's call", "refused", str(refused), CARD))

    # 5: Twilio status webhook
    async with client() as anon:
        form = {"CallSid": "CA" + "0" * 32, "CallStatus": "completed", "CallDuration": "60"}
        unsigned = await anon.post("/calls/twilio/status", params={"call": t["call"]}, data=form)
        forged = await anon.post("/calls/twilio/status", params={"call": t["call"]}, data=form,
                                 headers={"X-Twilio-Signature": "dGhpcyBpcyBub3QgYSByZWFsIHNpZ25hdHVyZQ=="})
    status_after = await db().fetchval("SELECT status FROM calls WHERE id = $1", t["call"])
    log_case(CARD, "Twilio status webhook: unsigned / forged signature", "403 / 403, the call unchanged",
             f"{unsigned.status_code} / {forged.status_code}, call {status_after}",
             unsigned.status_code == 403 and forged.status_code == 403 and status_after == t["snapshot"]["call_status"])
    for cl in (ca, cb, cc):
        await cl.aclose()


async def main() -> None:
    await init_db()
    try:
        print("== accounts"); await accounts()
        print("\n== isolation"); await isolation()
    finally:
        ids = [x for x in cleanup if x]
        if ids:
            await db().execute("DELETE FROM users WHERE user_id = ANY($1::text[])", ids)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
