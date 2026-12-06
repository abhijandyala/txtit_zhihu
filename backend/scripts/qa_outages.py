"""QA card 7.32: outages and errors. Most cases run the app in-process (FastAPI over ASGI) against bridge_qa with the
fault switches pointing a service at a dead or misbehaving local address; the Postgres restart uses the QA backend
(scripts/qa_backend.sh) and restarts the bridge-db container.
  source scripts/qa_env.sh && cd backend && .venv/bin/python -m scripts.qa_outages [--no-db-restart]

  1. the fault switches are off by default (no OPENAI_BASE_URL / OPENAI_REALTIME_URL / RESEND_API_BASE / TWILIO_API_BASE)
  2. OpenAI down, rate-limited (429) and slow (65 s per answer): a draft, a search, the briefing and a rehearsal end
     with a friendly message within a bounded time; nothing is left "running"
  3. the Realtime voice connection drops mid-call: the call ends, the transcript so far is kept, it is marked failed
  4. Resend down: sending fails cleanly (the message is marked failed); the inbox poller backs off and keeps going
  5. Twilio down: the phone call fails with a message and no call is left queued
  6. each background loop (inbox, digests, guest sweep, stuck calls) survives an exception and logs it
  7. Postgres restarted under the running backend: requests answer 503 meanwhile, then work again without a backend
     restart, and every background loop is still alive
"""
import asyncio
import json
import os
import subprocess
import sys
import time
import uuid

import httpx
import websockets

from scripts.qa_common import BASE, add_cost, fresh_owner, log_case, new_bug

import server  # noqa: E402
from company_profile import DEMO_PROFILE, save_profile  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from playbook import store  # noqa: E402

CARD = "7.32"
STUB = 8971          # a misbehaving "OpenAI" / "Resend" / "Twilio" (HTTP)
RT_STUB = 8972       # a Realtime server that drops the call
DEAD = "http://127.0.0.1:9"  # nothing listens here: connection refused
failed: list[str] = []


def check(label, expected, actual, ok):
    log_case(CARD, label, expected, actual, ok)
    if not ok:
        failed.append(label)


# ---------- the stubs ----------
async def http_stub(reader, writer):
    """/429/… answers 429; /slow/… waits 65 s; /500/… answers 500."""
    try:
        head = (await reader.readuntil(b"\r\n\r\n")).decode(errors="replace")
        path = head.split(" ", 2)[1]
        n = next((int(line.split(":")[1]) for line in head.split("\r\n") if line.lower().startswith("content-length")), 0)
        if n:
            await reader.readexactly(n)
        if path.startswith("/slow"):
            await asyncio.sleep(65)
            code, body = 500, b'{"error": {"message": "too slow"}}'
        elif path.startswith("/429"):
            code, body = 429, b'{"error": {"message": "Rate limit reached", "type": "rate_limit_exceeded"}}'
        else:
            code, body = 500, b'{"error": {"message": "server error"}}'
        extra = "retry-after: 1\r\n" if code == 429 else ""
        writer.write(f"HTTP/1.1 {code} X\r\ncontent-type: application/json\r\ncontent-length: {len(body)}\r\n{extra}connection: close\r\n\r\n".encode() + body)
        await writer.drain()
    except Exception:  # noqa: BLE001
        pass
    finally:
        writer.close()


async def realtime_stub(ws):
    """Says one agent line and one buyer line, then drops the connection like a crashed server."""
    try:
        async for raw in ws:
            ev = json.loads(raw)
            if ev.get("type") == "session.update":
                await ws.send(json.dumps({"type": "session.updated"}))
                await asyncio.sleep(0.4)
                await ws.send(json.dumps({"type": "response.output_audio_transcript.done", "item_id": "a1",
                                          "transcript": "Hola, le habla Bridge, un asistente de IA. ¿Tiene un momento?"}))
                await asyncio.sleep(0.4)
                await ws.send(json.dumps({"type": "conversation.item.input_audio_transcription.completed", "item_id": "b1",
                                          "transcript": "Sí, dígame, pero rápido."}))
                await asyncio.sleep(1.5)
                await ws.close(code=1011, reason="simulated crash")
                return
    except websockets.ConnectionClosed:
        pass


# ---------- helpers ----------
def env(**kw):
    for k, v in kw.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v


async def owner_with_contact(c=None) -> tuple[str, str]:
    o = "user_" + uuid.uuid4().hex[:12]
    await db().execute("INSERT INTO users (user_id, email, name) VALUES ($1, $2, 'QA outages')", o, f"{o}@qa.example")
    await save_profile(o, DEMO_PROFILE)
    p = await store.ensure_people(o, country="Spain", company="Caída SL (QA)", contact="Caída team")
    await store.update_node(o, p["contact"]["id"], data={"email": "compras@caida-qa.example"})
    return o, p["contact"]["id"]


async def asgi_client(o: str) -> httpx.AsyncClient:
    """The app in-process, signed in as `o` (a session row made directly)."""
    token = uuid.uuid4().hex
    await db().execute("INSERT INTO sessions (session_token, user_id, expires_at) VALUES ($1, $2, now() + interval '1 day')", token, o)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=server.app, raise_app_exceptions=False),
                             base_url="http://qa/api", cookies={"session_token": token}, timeout=400)


async def wait_status(table_sql: str, args, done, timeout=300):
    t0 = time.monotonic()
    row = None
    while time.monotonic() - t0 < timeout:
        row = await db().fetchrow(table_sql, *args)
        if row and done(row):
            return row, time.monotonic() - t0
        await asyncio.sleep(2)
    return row, time.monotonic() - t0


async def flows(label: str, o: str, cid: str, c: httpx.AsyncClient, slow: bool = False) -> None:
    """A draft, a search, the briefing and a rehearsal with OpenAI broken this way."""
    t0 = time.monotonic()
    r = await c.post("/outreach/drafts", json={"contact_id": cid})
    took = time.monotonic() - t0
    detail = (r.json() or {}).get("detail", "")
    check(f"OpenAI {label}: write a draft", "503 with a friendly message, in bounded time (< 150 s), no draft left",
          f"{r.status_code} {detail!r} after {took:.0f} s; drafts {await db().fetchval('SELECT count(*) FROM messages WHERE owner_id = $1', o)}",
          r.status_code == 503 and "try again" in detail.lower() and took < 150)
    if slow:
        return  # one slow case is enough (each costs ~2 minutes)
    r = await c.post("/discover", json={"goal": "LED distributors in Spain for small hotels QA " + uuid.uuid4().hex[:4]})
    job = r.json().get("id")
    row, took = await wait_status("SELECT status, error FROM discoveries WHERE id = $1", [job], lambda x: x["status"] != "running")
    check(f"OpenAI {label}: a search", "ends as failed with a friendly message (not left running)",
          f"start {r.status_code}; {row and row['status']}: {row and row['error']!r} after {took:.0f} s",
          bool(row) and row["status"] == "failed" and "try again" in (row["error"] or "").lower())
    r = await c.get("/today", params={"refresh": True})
    b = r.json().get("briefing", {})
    check(f"OpenAI {label}: Today's briefing", "the page still loads (200); the briefing says the AI is busy, in both languages",
          f"{r.status_code}; error {b.get('error')!r} / {b.get('error_zh')!r}", r.status_code == 200 and "try again" in (b.get("error") or "").lower() and b.get("error_zh"))
    r = await c.post("/calls/rehearse", json={"contact_id": cid, "max_turns": 2})
    call_id = (r.json() or {}).get("id")
    if call_id:
        row, took = await wait_status("SELECT status, error FROM calls WHERE id = $1", [call_id],
                                      lambda x: x["status"] in ("failed", "completed"), 240)
        ok = bool(row) and row["status"] == "failed"
        actual = f"start {r.status_code}; call {row and row['status']}: {(row and row['error'] or '')[:80]!r} after {took:.0f} s"
    else:
        ok, actual = r.status_code in (502, 503), f"refused at the start: {r.status_code} {r.json().get('detail')!r}"
    check(f"OpenAI {label}: a rehearsal", "fails with a reason (not left queued / in progress)", actual, ok)


async def loop_survives(name: str, run_loop, patch_target, attr: str) -> None:
    """Run a background loop with no waiting; its work raises once, then succeeds; the loop must carry on."""
    calls = {"n": 0}
    real = getattr(patch_target, attr)

    async def flaky(*a, **kw):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError(f"QA: {name} broke once")
        return []
    real_sleep = asyncio.sleep

    async def no_wait(s, *a, **kw):
        await real_sleep(0)
    setattr(patch_target, attr, flaky)
    asyncio.sleep = no_wait
    task = asyncio.ensure_future(run_loop())
    try:
        for _ in range(400):
            await real_sleep(0)
            if calls["n"] >= 3:
                break
    finally:
        task.cancel()
        asyncio.sleep = real_sleep
        setattr(patch_target, attr, real)
    check(f"background loop '{name}' after an exception", "logged and kept going (called again)", f"ran {calls['n']} times, still alive until stopped",
          calls["n"] >= 2)


async def main() -> None:
    await init_db()
    os.environ.update({"OUTREACH_TEST_MODE": "true", "OUTREACH_DRY_RUN": "false", "OUTREACH_TEST_TO": "owner-inbox@qa.example"})
    from settings import settings
    users = []
    try:
        print("== 1 switches off by default")
        dot_env = open(os.path.join(os.path.dirname(__file__), "..", ".env")).read()
        names = ["OPENAI_BASE_URL", "OPENAI_REALTIME_URL", "RESEND_API_BASE", "TWILIO_API_BASE"]
        in_env = [n for n in names if f"\n{n}=" in "\n" + dot_env or os.environ.get(n)]
        check("fault switches", "none set in backend/.env or the environment; defaults are the real services",
              f"set: {in_env or 'none'}; defaults {settings.openai_base_url or 'OpenAI'}, {settings.openai_realtime_url}, "
              f"{settings.resend_api_base}, {settings.twilio_api_base}",
              not in_env and settings.openai_realtime_url.startswith("wss://api.openai.com") and settings.resend_api_base == "https://api.resend.com"
              and settings.twilio_api_base == "https://api.twilio.com")

        http = await asyncio.start_server(http_stub, "127.0.0.1", STUB)
        rt = await websockets.serve(realtime_stub, "127.0.0.1", RT_STUB)

        print("== 2 OpenAI down, rate-limited, slow")
        for label, base, rt_url in [("down", DEAD + "/v1", "ws://127.0.0.1:9"), ("rate-limited (429)", f"http://127.0.0.1:{STUB}/429/v1", "ws://127.0.0.1:9")]:
            o, cid = await owner_with_contact()
            users.append(o)
            env(OPENAI_BASE_URL=base, OPENAI_REALTIME_URL=rt_url)
            async with await asgi_client(o) as c:
                await flows(label, o, cid, c)
        o, cid = await owner_with_contact()
        users.append(o)
        env(OPENAI_BASE_URL=f"http://127.0.0.1:{STUB}/slow/v1")
        async with await asgi_client(o) as c:
            await flows("slow (65 s per answer)", o, cid, c, slow=True)
        env(OPENAI_BASE_URL=None, OPENAI_REALTIME_URL=None)

        print("== 3 Realtime drops mid-call")
        o, cid = await owner_with_contact()
        users.append(o)
        env(OPENAI_REALTIME_URL=f"ws://127.0.0.1:{RT_STUB}")
        async with await asgi_client(o) as c:
            r = await c.post("/calls/rehearse", json={"contact_id": cid, "max_turns": 4})
            call_id = r.json()["id"]
            row, took = await wait_status("SELECT status, error, transcript FROM calls WHERE id = $1", [call_id],
                                          lambda x: x["status"] in ("failed", "completed"), 120)
        env(OPENAI_REALTIME_URL=None)
        lines = [(l["who"], l["text"][:30]) for l in (row["transcript"] or [])] if row else []
        check("Realtime drops mid-call (after one agent and one buyer line)", "the call ends, marked failed with the reason, the transcript so far kept",
              f"{row and row['status']} after {took:.0f} s: {row and row['error']!r}; transcript {lines}",
              bool(row) and row["status"] == "failed" and "dropped" in (row["error"] or "") and any(w == "agent" for w, _ in lines)
              and any(w == "them" for w, _ in lines))

        print("== 4 Resend down")
        o, cid = await owner_with_contact()
        users.append(o)
        mid = f"m_{uuid.uuid4().hex[:12]}"
        await db().execute("""INSERT INTO messages (id, owner_id, contact_id, direction, status, kind, language, subject, body, real_to_email)
                              VALUES ($1, $2, $3, 'out', 'draft', 'email', 'Spanish', 'Paneles', 'Hola…', 'compras@caida-qa.example')""", mid, o, cid)
        env(RESEND_API_BASE=DEAD, RESEND_API_KEY=os.environ.get("RESEND_API_KEY") or settings.resend_api_key or "re_qa_dummy")
        async with await asgi_client(o) as c:
            r = await c.post(f"/outreach/messages/{mid}/send")
        m = await db().fetchrow("SELECT status, error FROM messages WHERE id = $1", mid)
        check("Resend down: approve & send", "a clear refusal (409); the message marked failed with the reason; nothing marked sent",
              f"{r.status_code} {r.json().get('detail')!r}; status {m['status']}, error {(m['error'] or '')[:60]!r}",
              r.status_code == 409 and m["status"] == "failed")
        from outreach import inbox
        waits, fails = [], {"n": 0}
        real_check, real_sleep = inbox.check_inbox, asyncio.sleep

        async def broken():
            fails["n"] += 1
            raise httpx.ConnectError("QA: Resend down")

        async def record(s, *a, **k):
            waits.append(s)
            await real_sleep(0)
        env(RESEND_INBOUND_DOMAIN="reply.qa.example")
        inbox.check_inbox, asyncio.sleep = broken, record
        task = asyncio.ensure_future(inbox.poll_forever())
        for _ in range(300):
            await real_sleep(0)
            if len(waits) >= 9:
                break
        task.cancel()
        inbox.check_inbox, asyncio.sleep = real_check, real_sleep
        env(RESEND_API_BASE=None, RESEND_INBOUND_DOMAIN=None)
        check("Resend down: the inbox poller", "keeps going and waits longer each time (30 s → … → 10 min cap)",
              f"{fails['n']} failed checks; waits {waits[:9]}", fails["n"] >= 5 and waits[1] > waits[0] and max(waits) == inbox.MAX_BACKOFF_S)

        print("== 5 Twilio down")
        o, cid = await owner_with_contact()
        users.append(o)
        from calls import phone, rules
        real_may = phone.may_call

        async def allowed(*a, **k):
            return rules.CallDecision(True, "phone", "QA: allowed", True, to_number="+15005550006", real_to_number="+34911234567", code="ok")
        phone.may_call = allowed
        env(TWILIO_API_BASE=DEAD, PUBLIC_BASE_URL="https://qa-tunnel.example", TWILIO_ACCOUNT_SID=settings.twilio_account_sid or "ACqa",
            TWILIO_AUTH_TOKEN=settings.twilio_auth_token or "qa")
        try:
            async with await asgi_client(o) as c:
                r = await c.post("/calls", json={"contact_id": cid, "channel": "phone"})
        finally:
            phone.may_call = real_may
            env(TWILIO_API_BASE=None)
        calls = await db().fetch("SELECT status, error FROM calls WHERE owner_id = $1", o)
        check("Twilio down: start a phone call", "a clear error (502); the call row marked failed, none left queued",
              f"{r.status_code} {r.json().get('detail')!r}; calls {[(x['status'], (x['error'] or '')[:40]) for x in calls]}",
              r.status_code == 502 and calls and all(x["status"] == "failed" for x in calls))

        print("== 6 each background loop survives an exception")
        from owner import digest
        from calls import browser
        import demo
        from outreach import inbox as inbox2
        env(RESEND_API_KEY=settings.resend_api_key or "re_qa", RESEND_INBOUND_DOMAIN="reply.qa.example")
        await loop_survives("inbox poll", inbox2.poll_forever, inbox2, "check_inbox")
        env(RESEND_INBOUND_DOMAIN=None)
        await loop_survives("daily digests", digest.digest_forever, digest, "run_due")
        await loop_survives("guest sweep", server._sweep_guests_forever, demo, "sweep_guests")
        await loop_survives("stuck calls", server._stuck_calls_forever, browser, "fail_stuck")

        http.close()
        rt.close()

        print("== 7 Postgres restarted under the running backend")
        if "--no-db-restart" in sys.argv:
            log_case(CARD, "Postgres restart", "(skipped by flag)", "skipped", True)
        else:
            async with httpx.AsyncClient(base_url=BASE, timeout=60) as hc:
                before = (await hc.get("/health")).json()
                o2, c2 = await fresh_owner("outage-db")
                users.append(o2)
                ok0 = (await c2.get("/today")).status_code
                subprocess.run(["docker", "restart", "-t", "2", "bridge-db"], capture_output=True, timeout=120)
                during = []
                for _ in range(3):
                    try:
                        during.append((await c2.get("/today")).status_code)
                    except httpx.HTTPError as e:
                        during.append(type(e).__name__)
                    await asyncio.sleep(0.5)
                after, t0 = None, time.monotonic()
                while time.monotonic() - t0 < 60:
                    try:
                        after = (await c2.get("/today")).status_code
                        if after == 200:
                            break
                    except httpx.HTTPError:
                        pass
                    await asyncio.sleep(2)
                loops = (await hc.get("/health")).json().get("loops")
                await c2.aclose()
            await close_db()
            await init_db()  # this script's own pool also lost its connections
            check("Postgres restarted under the running backend", "503 meanwhile (no crash), then 200 again without a backend restart; all loops alive",
                  f"before {ok0}, loops {before.get('loops')}; during {during}; after {after} in {time.monotonic() - t0:.0f} s; loops {loops}",
                  ok0 == 200 and after == 200 and loops and all(loops.values()) and all(x in (200, 503) for x in during if isinstance(x, int)))

        bug = None if not failed else new_bug("P1", "Outage handling problems", "qa_outages.py", "every case passes", ", ".join(failed), CARD)
        log_case(CARD, "outages overall", "no outage crashes the backend or leaves stuck state; switches off by default",
                 failed or "all passed", not failed, bug)
        add_cost(CARD, 0.05, "a few real fast-model calls during the dropped call")
    finally:
        env(OPENAI_BASE_URL=None, OPENAI_REALTIME_URL=None, RESEND_API_BASE=None, TWILIO_API_BASE=None, OUTREACH_DRY_RUN="true")
        if users:
            await db().execute("DELETE FROM users WHERE user_id = ANY($1::text[])", users)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
