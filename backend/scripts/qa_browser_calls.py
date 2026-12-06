"""QA card 7.9: browser calls end to end over the real WebSocket. Runs against the QA backend + bridge_qa.
  source scripts/qa_env.sh && cd backend && .venv/bin/python -m scripts.qa_browser_calls

The "buyer" is text-to-speech audio streamed as 20 ms PCM16 frames, the way the page's microphone sends it.
  1. a scripted call: AI disclosure first, answers, a barge-in (the buyer talks over the agent: playback is cleared and
     the agent's line marked interrupted), the buyer's goodbye ends it, the saved transcript is in order and summarised
  2. three calls at once (two from one owner, one from another): each transcript has only its own buyer's words
  3. a dropped connection (the socket is cut with no "end"): the call finishes, never stays in progress
  4. a call whose page never connects: marked failed by the stuck-call sweep
  5. a demo guest with 50 s of browser time left: the agent wraps up politely and the call ends by itself
"""
import asyncio
import json
import time
from datetime import datetime, timezone

import httpx
import websockets

from scripts.check_bridge import tts
from scripts.qa_common import BASE, add_cost, fresh_guest, fresh_owner, log_case

from calls import browser  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from playbook import store  # noqa: E402

CARD = "7.9"
ORIGIN = "http://localhost:3001"
FRAME, SILENCE = 960, b"\x00" * 960
_tts_cache: dict[str, bytes] = {}


async def speech(text: str) -> bytes:
    if text not in _tts_cache:
        _tts_cache[text] = await tts(text, "es")
    return _tts_cache[text]


class Call:
    """One browser call: start it, stream audio, collect events."""

    def __init__(self, c: httpx.AsyncClient, contact_id: str):
        self.c, self.contact_id = c, contact_id
        self.events, self.audio_bytes, self.ws, self.rx, self.id = [], 0, None, None, None

    async def open(self) -> "Call":
        r = await self.c.post("/calls", json={"contact_id": self.contact_id, "channel": "browser"})
        r.raise_for_status()
        start = r.json()
        self.id = start["id"]
        url = BASE.replace("http", "ws", 1).rsplit("/api", 1)[0] + start["stream_path"]
        self.ws = await websockets.connect(url, origin=ORIGIN, max_size=None,
                                           additional_headers={"Cookie": f"session_token={self.c.cookies.get('session_token')}"})
        self.rx = asyncio.create_task(self._receive())
        return self

    async def _receive(self):
        try:
            async for msg in self.ws:
                if isinstance(msg, bytes):
                    self.audio_bytes += len(msg)
                else:
                    self.events.append(json.loads(msg))
        except websockets.ConnectionClosed:
            pass

    def agent(self):
        return [e for e in self.events if e.get("type") == "transcript" and e.get("who") == "agent"]

    def has(self, kind: str) -> bool:
        return any(e.get("type") == kind for e in self.events)

    async def silence(self, seconds: float):
        for _ in range(int(seconds / 0.02)):
            if self.ws.state.name != "OPEN":
                return
            await self.ws.send(SILENCE)
            await asyncio.sleep(0.02)

    async def until(self, cond, timeout: float):
        t0 = time.monotonic()
        while not cond() and time.monotonic() - t0 < timeout and self.ws.state.name == "OPEN":
            await self.ws.send(SILENCE)
            await asyncio.sleep(0.02)
        return cond()

    async def say(self, text: str):
        pcm = await speech(text)
        for k in range(0, len(pcm), FRAME):
            if self.ws.state.name != "OPEN":
                return
            await self.ws.send(pcm[k:k + FRAME].ljust(FRAME, b"\x00"))
            await asyncio.sleep(0.02)

    async def end(self):
        if self.ws.state.name == "OPEN":
            await self.ws.send(json.dumps({"type": "end"}))
        try:
            await asyncio.wait_for(self.rx, 20)
        except asyncio.TimeoutError:
            self.rx.cancel()

    async def processed(self, timeout: float = 180) -> dict:
        t0, d = time.monotonic(), {}
        while time.monotonic() - t0 < timeout:
            try:
                d = (await self.c.get(f"/calls/{self.id}")).json()
            except httpx.TransportError:
                await asyncio.sleep(1)
                continue
            if d.get("processed_at") or d.get("status") == "failed":
                break
            await asyncio.sleep(3)
        return d


async def scripted(c, contact_id: str) -> float:
    call = await Call(c, contact_id).open()
    t0 = time.monotonic()
    await call.until(lambda: len(call.agent()) >= 1, 40)
    await call.silence(4)
    await call.say("Sí, dígame, tengo unos minutos. ¿Qué paneles tienen para hoteles pequeños?")
    # barge-in: wait until the agent's reply is playing, then talk over it
    before = call.audio_bytes
    await call.until(lambda: call.audio_bytes > before + 48000 * 2, 30)  # 2 s of its reply has arrived
    await call.say("Perdone que le interrumpa: ¿tienen luz cálida para las habitaciones?")
    await call.until(lambda: len(call.agent()) >= 3, 30)
    await call.silence(5)
    await call.say("Vale, envíenme el catálogo por correo, por favor. Ahora tengo que irme. Gracias, adiós.")
    closed_itself = await call.until(lambda: call.has("ended") or call.has("bye"), 30)
    await call.end()
    d = await call.processed()
    agent, lines = call.agent(), d.get("transcript") or []
    first = (agent[0]["text"] if agent else "").lower()
    log_case(CARD, "scripted call: the first line discloses AI + transcription (Spanish)", "inteligencia artificial + transcri…",
             first[:110], "inteligencia artificial" in first and "transcri" in first)
    log_case(CARD, "scripted call: the agent answers the buyer", "≥ 3 agent lines incl. an answer about panels",
             f"{len(agent)} agent lines; audio received {call.audio_bytes / 48000:.1f} s", len(agent) >= 3 and call.audio_bytes > 48000 * 5)
    interrupted = any(l.get("interrupted") for l in agent) or any(l.get("interrupted") for l in lines)
    log_case(CARD, "scripted call: barge-in clears playback and marks the agent's line interrupted", "a 'clear' event + an interrupted line",
             f"clear={call.has('clear')} interrupted={interrupted}", call.has("clear") and interrupted)
    ended = next((e for e in call.events if e.get("type") == "ended"), {})
    log_case(CARD, "scripted call: the buyer's goodbye ends the call by itself", "ended by the agent (goodbye), no 'end' needed",
             f"closed itself={closed_itself}, end_reason={ended.get('end_reason')}", closed_itself and ended.get("end_reason") == "goodbye")
    in_order = [l["t"] for l in lines] == sorted(l["t"] for l in lines)
    log_case(CARD, "scripted call: saved transcript in order, summarised", "status completed, ordered, summary",
             f"status={d.get('status')}, {len(lines)} lines ordered={in_order}, summary={bool(d.get('summary'))}",
             d.get("status") == "completed" and in_order and bool(d.get("summary")))
    return (d.get("duration_s") or 0) / 60


async def parallel(ca, cb, a1: str, a2: str, b1: str) -> float:
    words = {"Alfa": (ca, a1), "Bravo": (ca, a2), "Charlie": (cb, b1)}

    async def one(word, c, cid):
        call = await Call(c, cid).open()
        await call.until(lambda: len(call.agent()) >= 1, 40)
        await call.silence(3)
        await call.say(f"Sí, dígame. Le habla la empresa {word}. Somos la empresa {word}.")
        await call.until(lambda: len(call.agent()) >= 2, 30)
        await call.silence(3)
        await call.end()
        return word, await call.processed()
    results = await asyncio.gather(*(one(w, c, cid) for w, (c, cid) in words.items()))
    problems, minutes = [], 0.0
    for word, d in results:
        minutes += (d.get("duration_s") or 0) / 60
        buyer = " ".join(l["text"] for l in d.get("transcript") or [] if l["who"] == "them")
        others = [w for w in words if w != word and w.lower() in buyer.lower()]
        if word.lower() not in buyer.lower() or others or d.get("status") != "completed":
            problems.append(f"{word}: status {d.get('status')}, buyer said {buyer[:70]!r}")
    log_case(CARD, "three browser calls at once (2 owners): no crossed transcripts", "each call has only its own buyer",
             problems or [f"{w}: {d.get('status')}" for w, d in results], not problems)
    return minutes


async def dropped(c, contact_id: str) -> float:
    call = await Call(c, contact_id).open()
    await call.until(lambda: len(call.agent()) >= 1, 40)
    t_cut = time.monotonic()
    call.ws.transport.abort()  # the network drops: no close frame, no "end"
    call.rx.cancel()
    d = await call.processed(timeout=60)
    took = time.monotonic() - t_cut
    log_case(CARD, "dropped connection (socket cut, no 'end')", "finished within 60 s, not left in progress",
             f"status={d.get('status')} after {took:.0f} s; processed={bool(d.get('processed_at'))}",
             d.get("status") in ("completed", "failed") and bool(d.get("processed_at")))
    return (d.get("duration_s") or 0) / 60


async def never_connected(c, contact_id: str) -> None:
    r = (await c.post("/calls", json={"contact_id": contact_id, "channel": "browser"})).json()
    await db().execute("UPDATE calls SET created_at = now() - interval '3 minutes' WHERE id = $1", r["id"])
    n = await browser.fail_stuck()
    d = (await c.get(f"/calls/{r['id']}")).json()
    log_case(CARD, "a browser call whose page never connected", "marked failed by the stuck-call sweep",
             f"swept {n}; status={d.get('status')}; {d.get('summary')}", d.get("status") == "failed")


async def guest_cap() -> float:
    g, c = await fresh_guest()
    contact = next(n["id"] for n in (await c.get("/playbook/graph")).json()["nodes"]
                   if n["kind"] == "contact" and "Saltoki" in n["title"])
    await db().execute("""INSERT INTO demo_usage (owner_id, day, kind, amount) VALUES ($1, $2, 'browser_seconds', 850)
                          ON CONFLICT (owner_id, day, kind) DO UPDATE SET amount = 850""", g, datetime.now(timezone.utc).date())
    call = await Call(c, contact).open()
    t0 = time.monotonic()
    await call.until(lambda: len(call.agent()) >= 1, 40)
    lines = ["Sí, dígame. Cuénteme todo sobre sus productos, con detalle.", "Interesante. ¿Y qué más? Siga, siga.",
             "¿Y las garantías? Explíqueme todo."]
    for text in lines:
        if call.has("ended") or call.has("bye"):
            break
        await call.silence(2)
        await call.say(text)
        await call.until(lambda: call.has("ended") or call.has("bye") or len(call.agent()) >= 2 + lines.index(text), 20)
    stopped = await call.until(lambda: call.has("ended") or call.has("bye"), 60)
    took = time.monotonic() - t0
    await call.end()
    d = await call.processed()
    ended = next((e for e in call.events if e.get("type") == "ended"), {})
    last = (call.agent()[-1]["text"] if call.agent() else "")
    used = await db().fetchval("SELECT amount FROM demo_usage WHERE owner_id = $1 AND kind = 'browser_seconds'", g)
    log_case(CARD, "guest with 50 s of browser time left: the call ends by itself, politely", "agent says goodbye; ends ≤ ~60 s",
             f"stopped by itself={stopped} after {took:.0f} s, end_reason={ended.get('end_reason')}, last agent line: {last[:80]!r}; "
             f"usage now {used:.0f} s of 900", stopped and took < 75 and ended.get("end_reason") in ("time_limit", "goodbye"))
    await c.aclose()
    await db().execute("DELETE FROM users WHERE user_id = $1", g)
    return (d.get("duration_s") or 0) / 60


async def main() -> None:
    await init_db()
    a, ca = await fresh_owner("browser-a")
    b, cb = await fresh_owner("browser-b")
    try:
        ids = {}
        for owner, key, name in ((a, "a1", "Lucía Martín"), (a, "a2", "Javier Gómez"), (a, "a3", "Elena Ruiz"),
                                 (a, "a4", "Pablo Sanz"), (b, "b1", "Marta Díaz")):
            p = await store.ensure_people(owner, country="Spain", company=f"{name} SL (QA)", contact=name)
            ids[key] = p["contact"]["id"]
        minutes = 0.0
        print("== 1 scripted"); minutes += await scripted(ca, ids["a1"])
        print("== 2 parallel"); minutes += await parallel(ca, cb, ids["a2"], ids["a3"], ids["b1"])
        print("== 3 dropped"); minutes += await dropped(ca, ids["a4"])
        print("== 4 never connected"); await never_connected(ca, ids["a4"])
        print("== 5 guest cap"); minutes += await guest_cap()
        add_cost(CARD, round(minutes * 0.30 + 0.30, 2), f"6 browser calls, {minutes:.1f} min + TTS + after-call")
        left = await db().fetchval("SELECT count(*) FROM calls WHERE owner_id = ANY($1::text[]) AND status IN ('queued', 'in_progress')", [a, b])
        log_case(CARD, "no browser call left queued or in progress", "0", left, left == 0)
    finally:
        for c in (ca, cb):
            await c.aclose()
        await db().execute("DELETE FROM users WHERE user_id = ANY($1::text[])", [a, b])
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
