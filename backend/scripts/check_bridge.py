"""Dev check for Card 4.3, the realtime voice bridge. Run from backend/ with
`.venv/bin/python -m scripts.check_bridge [es|ja]` (both by default). Takes about 2 minutes and a few cents.

A fake "line" streams the buyer's voice into CallBridge in real time, 20 ms frames, silence in between, like a
phone or browser would. The buyer's lines are made with OpenAI text-to-speech (a different voice from the agent).
  es: browser format (PCM16 24 kHz). The buyer talks over the agent's second answer: playback must be cleared
      and the agent's turn truncated. Then the buyer says goodbye: the agent closes and calls end_call.
  ja: phone format (G.711 mu-law 8 kHz, converted here from the TTS audio).
Checks: the agent opens with the disclosure, answers in the buyer's language, the transcript has both sides with
times, and it is saved on the calls row.
"""
import asyncio
import re
import sys
import uuid
from array import array
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import ai  # noqa: E402
from calls.realtime import CallBridge, b64  # noqa: E402
from company_profile import DEMO_PROFILE, save_profile  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from playbook import store  # noqa: E402

OWNER = "user_bridgecheck"
FRAME_MS = 20
TTS_MODEL, BUYER_VOICE = "gpt-4o-mini-tts", "cedar"
JA = re.compile(r"[぀-ヿ一-鿿]")
ES_WORDS = {"de", "que", "la", "el", "en", "y", "los", "las", "para", "con", "por", "su", "sus", "muy", "gracias",
            "nuestros", "usted", "ustedes", "productos", "hoteles"}

SCENES = {
    "es": {"country": "Spain", "fmt": "pcm16", "barge": 1,
           "lines": ["Sí, dígame, tengo unos minutos. Somos distribuidores de iluminación para hoteles en Madrid. "
                     "¿Qué productos ofrecen exactamente?",
                     "Perdone que le interrumpa. ¿Tienen paneles de luz cálida para habitaciones de hotel?",
                     "De acuerdo, envíenos el catálogo por correo, por favor. Ahora tengo que irme. Muchas gracias, adiós."]},
    "ja": {"country": "Japan", "fmt": "pcmu", "barge": None,
           "lines": ["はい、大丈夫です。弊社は東京でホテル向けの照明を扱っております。どのような製品がございますか。",
                     "なるほど。社内で検討いたしますので、資料をメールでお送りいただけますか。本日はありがとうございました。失礼いたします。"]},
}


# ---------- audio ----------
async def tts(text: str, lang: str) -> bytes:
    r = await ai.client().audio.speech.create(
        model=TTS_MODEL, voice=BUYER_VOICE, input=text, response_format="pcm",
        instructions="A busy purchasing manager on the phone, natural pace." if lang == "es" else
        "A polite, careful Japanese purchasing manager on the phone.")
    return r.read()  # PCM16 mono 24 kHz


def _ulaw(sample: int) -> int:
    sign = 0x80 if sample < 0 else 0
    sample = min(abs(sample), 32635) + 0x84
    exponent = max(0, sample.bit_length() - 8)
    mantissa = (sample >> (exponent + 3)) & 0x0F
    return ~(sign | (exponent << 4) | mantissa) & 0xFF


def pcm24k_to_ulaw8k(pcm: bytes) -> bytes:
    s = array("h", pcm[: len(pcm) // 2 * 2])
    return bytes(_ulaw((s[i] + s[i + 1] + s[i + 2]) // 3) for i in range(0, len(s) - 2, 3))


class Line:
    """The buyer's end of the call: hears the agent (play/clear) and talks in real time."""

    def __init__(self, fmt: str):
        self.fmt = fmt
        self.frame = (8 if fmt == "pcmu" else 48) * FRAME_MS
        self.silence = (b"\xff" if fmt == "pcmu" else b"\x00\x00") * (self.frame // (1 if fmt == "pcmu" else 2))
        self.queue: list[bytes] = []
        self.agent_bytes = 0
        self.agent_turn_started = asyncio.Event()
        self.clears = 0
        self.closed = False
        self.bridge: CallBridge | None = None

    async def play(self, b64_audio: str) -> None:
        self.agent_bytes += len(b64_audio)
        self.agent_turn_started.set()

    async def clear(self) -> None:
        self.clears += 1

    async def hang_up(self) -> None:
        self.closed = True

    def say(self, audio: bytes) -> None:
        self.queue.append(audio)

    async def stream(self) -> None:
        """Always sending, like a real line: queued speech, else silence."""
        loop = asyncio.get_running_loop()
        next_at = loop.time()
        buf = b""
        while not self.closed and not self.bridge.done.is_set():
            if not buf and self.queue:
                buf = self.queue.pop(0)
            chunk, buf = (buf[: self.frame], buf[self.frame:]) if buf else (self.silence, b"")
            if len(chunk) < self.frame:
                chunk += self.silence[: self.frame - len(chunk)]
            await self.bridge.feed_audio(b64(chunk))
            next_at += FRAME_MS / 1000
            await asyncio.sleep(max(0, next_at - loop.time()))

    def speaking(self) -> bool:
        return bool(self.queue)


async def wait_for(cond, timeout: float, step: float = 0.1) -> bool:
    for _ in range(int(timeout / step)):
        if cond():
            return True
        await asyncio.sleep(step)
    return cond()


async def run_scene(lang: str) -> dict:
    sc = SCENES[lang]
    people = await store.ensure_people(OWNER, country=sc["country"], company=f"Check {sc['country']} Lighting",
                                       contact=f"Check {sc['country']} team")
    contact = people["contact"]["id"]
    await store.update_node(OWNER, contact, data={"is_team": True})
    audio = [await tts(t, lang) for t in sc["lines"]]
    if sc["fmt"] == "pcmu":
        audio = [pcm24k_to_ulaw8k(a) for a in audio]
    call_id = f"call_{uuid.uuid4().hex[:10]}"
    await db().execute("INSERT INTO calls (id, owner_id, contact_id, channel) VALUES ($1, $2, $3, 'browser')",
                       call_id, OWNER, contact)

    line = Line(sc["fmt"])
    events: list[dict] = []

    async def on_event(e):
        events.append(e)
        if e["type"] == "transcript":
            print(f"    {e['t']:6.1f}s {e['who']:5}: {e['text']}" + ("  [interrupted]" if e.get("interrupted") else ""))
        elif e["type"] in ("interrupted", "tool", "ended", "error"):
            print(f"    {e.get('t', 0):6.1f}s -- {e['type']}: " + str({k: v for k, v in e.items() if k not in ('type', 't')})[:160])

    bridge = CallBridge(OWNER, contact, line, call_id=call_id, on_event=on_event, max_minutes=2.5)
    line.bridge = bridge
    agent_lines = lambda: [e for e in events if e["type"] == "transcript" and e["who"] == "agent"]  # noqa: E731
    run = asyncio.create_task(bridge.run())

    async def buyer():
        await wait_for(lambda: bridge._ready.is_set(), 25)
        streamer = asyncio.create_task(line.stream())
        for i, a in enumerate(audio):
            n = len(agent_lines())
            if i == sc["barge"]:
                # talk over the agent: start ~1.2 s into its answer
                line.agent_turn_started.clear()
                await asyncio.wait_for(line.agent_turn_started.wait(), 40)
                await asyncio.sleep(1.2)
            else:
                await wait_for(lambda: len(agent_lines()) > n - (0 if i == 0 else 0) and not bridge._audio_left_s() > 0, 45)
                await wait_for(lambda: bridge._audio_left_s() <= 0, 30)
                await asyncio.sleep(0.4)
            print(f"    {bridge.now():6.1f}s buyer starts line {i + 1}")
            line.say(a)
            await wait_for(lambda: not line.speaking(), 30)
            if i == sc["barge"]:
                line.agent_turn_started.clear()
            # wait for the agent's answer to this line
            await wait_for(lambda: len(agent_lines()) > n, 40)
        await wait_for(lambda: bridge.done.is_set(), 25)
        if not bridge.done.is_set():
            print("    (buyer hangs up)")
            bridge.side_closed()
        streamer.cancel()

    await asyncio.gather(buyer(), run)
    result = run.result()
    row = await db().fetchrow("SELECT status, transcript, duration_s, language, outcome FROM calls WHERE id = $1", call_id)
    return {"result": result, "row": dict(row), "line": line, "events": events}


def is_spanish(text: str) -> bool:
    words = re.findall(r"[a-záéíóúñü]+", text.lower())
    return sum(w in ES_WORDS for w in words) >= 2 or "¿" in text


async def main() -> None:
    langs = sys.argv[1:] or ["es", "ja"]
    await init_db()
    try:
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await db().execute("INSERT INTO users (user_id, email) VALUES ($1, 'bridgecheck@bridge.local')", OWNER)
        await save_profile(OWNER, DEMO_PROFILE)
        for lang in langs:
            sc = SCENES[lang]
            print(f"\n[{lang}] {sc['country']} buyer, {sc['fmt']} audio")
            out = await run_scene(lang)
            r, row, line = out["result"], out["row"], out["line"]
            agent = [l for l in r["transcript"] if l["who"] == "agent"]
            them = [l for l in r["transcript"] if l["who"] == "them"]
            print(f"  end={r['end_reason']} outcome={r['outcome']} duration={r['duration_s']}s interruptions={r['interruptions']} "
                  f"clears={line.clears} agent_lines={len(agent)} buyer_lines={len(them)} tools={[t['name'] for t in r['tool_calls']]}")
            assert not r["error"], r["error"]
            assert agent and them, "the transcript has both sides"
            assert all(isinstance(l["t"], float | int) for l in r["transcript"])
            assert r["transcript"] == sorted(r["transcript"], key=lambda l: l["t"])
            if lang == "es":
                assert "inteligencia artificial" in agent[0]["text"].lower() and "transcrib" in agent[0]["text"].lower(), agent[0]
                long = [l["text"] for l in agent if len(l["text"].split()) > 3]
                assert long and all(is_spanish(t) for t in long), [t for t in long if not is_spanish(t)]
                assert any("hotel" in l["text"].lower() for l in them), "buyer speech was transcribed"
                assert r["interruptions"] >= 1 and line.clears >= 1, "barge-in cleared playback and truncated the turn"
                assert any(l.get("interrupted") for l in agent)
            else:
                assert "AI" in agent[0]["text"] or "ＡＩ" in agent[0]["text"], agent[0]
                assert all(JA.search(l["text"]) for l in agent), "the agent answers in Japanese"
                assert any(JA.search(l["text"]) for l in them)
            assert r["end_reason"] in ("goodbye", "max_turns", "time_limit"), "the call closed itself after a goodbye"
            last = agent[-1]["text"].lower()
            assert any(w in last for w in ("adiós", "hasta", "gracias", "失礼", "ありがとう", "よろしく")), f"ends with a goodbye: {last}"
            assert row["status"] == "completed" and len(row["transcript"]) == len(r["transcript"]) and row["duration_s"] > 0
            print(f"  saved on the calls row: status={row['status']} lines={len(row['transcript'])} language={row['language']} "
                  f"outcome={row['outcome'] or '-'}")
        print("\nCARD 4.3 CHECK PASSED")
    finally:
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
