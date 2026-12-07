"""The opening line plays to the end even when the person talks over it (found on the real phone test: "Yep" and
"Oh" during the opening made the agent start the AI disclosure over three times).
Run from backend/:  .venv/bin/python -m scripts.check_opening [BASE]     (default http://localhost:8010)

A demo visitor starts a browser call to the Spanish contact; one second into the agent's opening a buyer says
"Hello? Hello? Sorry, can you speak English please?". Passes when the disclosure is said exactly once and in full,
and the agent then answers in English without starting over.
"""
import asyncio
import json
import ssl
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import certifi  # noqa: E402
import httpx  # noqa: E402
import websockets  # noqa: E402

from scripts.check_bridge import tts  # noqa: E402

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8010").rstrip("/")
ORIGIN = BASE if BASE.startswith("https://") else "http://localhost:3001"
TLS = ssl.create_default_context(cafile=certifi.where()) if BASE.startswith("https://") else None
FRAME, SILENCE = 960, b"\x00" * 960  # 20 ms of PCM16 24 kHz


async def main() -> None:
    async with httpx.AsyncClient(base_url=BASE, timeout=60, headers={"Origin": ORIGIN}) as c:
        await c.post("/api/auth/demo")
        graph = (await c.get("/api/playbook/graph")).json()
        spanish = next(n["id"] for n in graph["nodes"] if n["kind"] == "contact" and "Saltoki" in n["title"])
        start = (await c.post("/api/calls", json={"contact_id": spanish, "channel": "browser"})).json()
        url = BASE.replace("https://", "wss://").replace("http://", "ws://") + start["stream_path"]
        cookie = c.cookies.get("session_token")
    talk = await tts("Hello? Hello? Sorry, can you speak English please?", "en")

    events, first_audio = [], None
    async with websockets.connect(url, ssl=TLS, origin=ORIGIN, additional_headers={"Cookie": f"session_token={cookie}"}) as ws:
        async def receive():
            nonlocal first_audio
            async for msg in ws:
                if isinstance(msg, bytes):
                    first_audio = first_audio or time.monotonic()
                else:
                    events.append(json.loads(msg))
        rx = asyncio.create_task(receive())
        agent = lambda: [e for e in events if e.get("type") == "transcript" and e.get("who") == "agent"]  # noqa: E731
        t0, talked, t_answer = time.monotonic(), False, None
        while time.monotonic() - t0 < 75:
            if not talked and first_audio and time.monotonic() - first_audio > 1.0:
                for i in range(0, len(talk), FRAME):  # talk over the opening, in real time
                    await ws.send(talk[i:i + FRAME].ljust(FRAME, b"\x00"))
                    await asyncio.sleep(0.02)
                talked = True
            await ws.send(SILENCE)
            await asyncio.sleep(0.02)
            if talked and len(agent()) >= 2:
                t_answer = t_answer or time.monotonic()
                if time.monotonic() - t_answer > 8:
                    break
        await ws.send(json.dumps({"type": "end"}))
        try:
            await asyncio.wait_for(rx, 20)
        except asyncio.TimeoutError:
            rx.cancel()

    lines = [e for e in events if e.get("type") == "transcript"]
    for e in lines:
        print(f"  {e['who']:5}{' (cut off)' if e.get('interrupted') else ''}: {e['text'][:130]}")
    said = [e for e in lines if e["who"] == "agent"]
    openings = [e for e in said if "le habla txtit" in e["text"].lower() or "inteligencia artificial" in e["text"].lower()]
    print(f"\n  opening said {len(openings)}x, cut off: {any(e.get('interrupted') for e in openings)}; "
          f"agent lines after it: {len(said) - len(openings)}")
    assert len(openings) == 1 and not openings[0].get("interrupted"), "the disclosure must play once, in full"
    assert len(said) >= 2 and any(w in said[1]["text"].lower() for w in (" i ", "i'm", "yes", "sure", "of course", "english")), \
        "the agent should answer in English after the opening"
    print("\nOPENING CHECK PASSED")


if __name__ == "__main__":
    asyncio.run(main())
