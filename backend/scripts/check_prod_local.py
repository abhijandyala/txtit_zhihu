"""Dev check for Card 6.1: the production stack (docker-compose.prod.yml) through Caddy.
Run from backend/:  .venv/bin/python -m scripts.check_prod_local [https://bridge.localhost:8443]
(Locally Caddy uses its own certificate authority, so certificate checks are off here; card 6.3 checks the real one.)

  1. the app: security headers (HSTS, CSP self-only, no framing), SPA routes, long cache for /static
  2. Try demo: a separate guest with a Secure + HttpOnly session cookie; the shared test login is off
  3. a rehearsal end to end (two live voice sessions on the server)
  4. a browser call over wss:// through Caddy: the agent opens with the disclosure, hears a buyer line, answers
"""
import asyncio
import base64
import json
import ssl
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx  # noqa: E402
import websockets  # noqa: E402

from scripts.check_bridge import tts  # noqa: E402

BASE = (sys.argv[1] if len(sys.argv) > 1 else "https://bridge.localhost:8443").rstrip("/")
INSECURE = ssl.create_default_context()
INSECURE.check_hostname = False
INSECURE.verify_mode = ssl.CERT_NONE


async def main() -> None:
    async with httpx.AsyncClient(base_url=BASE, verify=False, timeout=60) as c:
        print("[1] the app through Caddy")
        r = await c.get("/")
        h = r.headers
        print(f"    / -> {r.status_code}, HSTS={h.get('strict-transport-security')!r}, frame={h.get('x-frame-options')}, "
              f"server header={'server' in h}")
        csp = h.get("content-security-policy", "")
        print(f"    CSP: {csp[:120]}…")
        assert r.status_code == 200 and "max-age" in h.get("strict-transport-security", "") and "default-src 'self'" in csp
        assert "script-src 'self'" in csp and "unsafe-inline" not in csp.split("script-src")[1].split(";")[0]
        assert "<script" in r.text and 'src="/static/js/' in r.text and "<script>" not in r.text, "no inline scripts"
        spa = await c.get("/playbook")
        js = r.text.split('src="')[1].split('"')[0]
        static = await c.get(js)
        print(f"    /playbook (app route) -> {spa.status_code}; {js} -> {static.status_code}, cache {static.headers.get('cache-control')!r}, "
              f"{static.headers.get('content-encoding') or 'not'} compressed")
        assert spa.status_code == 200 and "immutable" in static.headers.get("cache-control", "")

        print("\n[2] Try demo")
        t0 = time.monotonic()
        res = await c.post("/api/auth/demo")
        cookie = res.headers.get("set-cookie", "")
        me = res.json()
        today = (await c.get("/api/today")).json()
        print(f"    {me['user_id']} in {time.monotonic() - t0:.2f}s with Today ({len(today['moments'])} learning moments); "
              f"cookie: Secure={'Secure' in cookie} HttpOnly={'HttpOnly' in cookie}")
        assert me["user_id"].startswith("user_guest_") and "Secure" in cookie and "HttpOnly" in cookie
        async with httpx.AsyncClient(base_url=BASE, verify=False, timeout=30) as c2:
            shared = (await c2.post("/api/auth/demo", params={"shared": 1})).json()
        print(f"    shared test login asked for -> {shared['user_id']} (a guest: the shared login is off)")
        assert shared["user_id"].startswith("user_guest_")

        graph = (await c.get("/api/playbook/graph")).json()
        contact = next(n["id"] for n in graph["nodes"] if n["kind"] == "contact")

        print("\n[3] a rehearsal on the server")
        call = (await c.post("/api/calls/rehearse", json={"contact_id": contact, "max_turns": 3})).json()
        t0 = time.monotonic()
        while time.monotonic() - t0 < 300:
            d = (await c.get(f"/api/calls/{call['id']}")).json()
            if d.get("processed_at") or d["status"] == "failed":
                break
            await asyncio.sleep(4)
        them = [l for l in d["transcript"] if l["who"] == "them"]
        print(f"    {d['status']}, {d['duration_s']}s, {len(d['transcript'])} lines ({len(them)} from the AI buyer), "
              f"outcome {d['outcome']}, summary: {d['summary'][:90]}…")
        assert d["status"] == "completed" and them and d["summary"]

        print("\n[4] a browser call over wss://")
        spanish = next((n["id"] for n in graph["nodes"] if n["kind"] == "contact" and "Saltoki" in n["title"]), contact)
        start = (await c.post("/api/calls", json={"contact_id": spanish, "channel": "browser"})).json()
        url = BASE.replace("https://", "wss://") + start["stream_path"]
        session = c.cookies.get("session_token")
        line = await tts("Sí, dígame. ¿Qué paneles tienen para hoteles pequeños?", "es")
        events, audio_bytes = [], 0
        async with websockets.connect(url, ssl=INSECURE, origin=BASE,
                                      additional_headers={"Cookie": f"session_token={session}"}) as ws:
            async def receive():
                nonlocal audio_bytes
                async for msg in ws:
                    if isinstance(msg, bytes):
                        audio_bytes += len(msg)
                    else:
                        events.append(json.loads(msg))

            rx = asyncio.create_task(receive())
            frame, silence = 960, b"\x00" * 960
            agent_lines = lambda: [e for e in events if e.get("type") == "transcript" and e.get("who") == "agent"]  # noqa: E731
            t0 = time.monotonic()
            sent_line = False
            while time.monotonic() - t0 < 60:
                if not sent_line and agent_lines() and time.monotonic() - t0 > 12:
                    for i in range(0, len(line), frame):
                        await ws.send(line[i:i + frame].ljust(frame, b"\x00"))
                        await asyncio.sleep(0.02)
                    sent_line = True
                    t_said = time.monotonic()
                await ws.send(silence)
                await asyncio.sleep(0.02)
                if sent_line and len(agent_lines()) >= 2 and time.monotonic() - t_said > 6:
                    break
            await ws.send(json.dumps({"type": "end"}))
            try:
                await asyncio.wait_for(rx, 20)
            except asyncio.TimeoutError:
                rx.cancel()
        lines = [e for e in events if e.get("type") == "transcript"]
        for e in lines:
            print(f"    {e['who']:5}: {e['text'][:110]}")
        print(f"    agent audio received: {audio_bytes / 48000:.1f}s; ended: {any(e.get('type') == 'ended' for e in events)}")
        assert audio_bytes > 48000 * 3 and any(e["who"] == "them" for e in lines) and len([e for e in lines if e["who"] == "agent"]) >= 2
        assert "inteligencia artificial" in lines[0]["text"].lower()
        print("\nCARD 6.1 CHECK PASSED")


if __name__ == "__main__":
    asyncio.run(main())
