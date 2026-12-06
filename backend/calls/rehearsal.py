"""Rehearsal: the agent calls an AI buyer, so it can practise and the whole loop can be tested without a person.

Two Realtime sessions, each a CallBridge:
  agent  the real call plan for this contact (lessons, tools, disclosure), speaks first
  buyer  a persona for the contact's country, in that language, answers the phone
Their audio is piped into each other in real time (20 ms frames, silence in between), like a phone line,
so each side's voice detection and interruptions behave as on a real call.

The call ends when the buyer wraps up and the agent has said goodbye, after MAX_TURNS buyer turns (the agent says goodbye),
or at the time limit. The agent's transcript is saved on the calls row; calls/after.py then adds English + Chinese for every line,
Lessons learned from it are marked "from practice" (Interaction.source = "practice", Card 4.7).
"""
import asyncio
import base64
import logging
import uuid
from typing import Awaitable, Callable, Optional

from calls.realtime import CallBridge
from calls.rules import may_call
from core import db
from outreach.countries import country_info
from playbook import store
from settings import settings

logger = logging.getLogger("bridge.calls")

FRAME_MS = 20
FRAME_BYTES = 48 * FRAME_MS  # PCM16 24 kHz mono
MAX_TURNS = 6
MAX_MINUTES = 3.0
WRAP_UP_GRACE_S = 40
BUYER_VOICE = "cedar"

# Buyer personas, from the country notes. {company} and {country} are filled in.
PERSONAS = {
    "Japan": {
        "name": "Sato Kenji (佐藤健二)", "role": "purchasing manager", "city": "Tokyo",
        "style": "Cautious and very polite (keigo). Never commits on a first call: the team decides together, so you say "
                 "things like 「社内で検討いたします」. You like documents (catalogue, certificates, test reports) by email "
                 "before any meeting. If the caller pushes for a decision, a price or a meeting date too early, you become "
                 "vaguer and more reserved. Short, careful answers.",
        "facts": "You buy about 3,000 LED downlights a year for business hotels in Tokyo from a Japanese supplier. You are "
                 "curious about warm 2700K panels for hotel rooms. Products sold in Japan need the PSE mark; ask whether "
                 "they have it.",
    },
    "Spain": {
        "name": "Lucía Fernández", "role": "head of purchasing", "city": "Madrid",
        "style": "Warm and chatty; likes to get to know people before business. Design first: asks how the lights look, "
                 "finishes, colour temperature, whether they suit boutique hotels. Dislikes jumping straight to price.",
        "facts": "You supply lighting for about 20 boutique hotel projects a year in Madrid and Barcelona. You would want "
                 "samples before any order.",
    },
    "United Arab Emirates": {
        "name": "Omar Al Mansoori", "role": "procurement director", "city": "Dubai",
        "style": "Relationship first: friendly, asks about the company, its history and who the owner is, and whether "
                 "they will visit Dubai. Unhurried; dislikes a hard sell. Speaks English.",
        "facts": "You fit out hotels and malls across the Gulf. Big projects, long timelines; you prefer meeting suppliers "
                 "in person before trusting them.",
    },
    "Brazil": {
        "name": "Rafael Souza", "role": "commercial director", "city": "São Paulo",
        "style": "Direct and friendly; price and samples matter most. Asks the price per unit, shipping time to Santos, "
                 "and import costs early. Wants samples quickly.",
        "facts": "You distribute LED panels to electrical shops and contractors. Price competition from other Chinese "
                 "suppliers is strong.",
    },
}
GENERIC = {
    "name": "Alex Morgan", "role": "purchasing manager", "city": "the capital",
    "style": "Busy and polite. Short answers; asks what makes this supplier different.",
    "facts": "You buy commercial lighting for hotels and offices.",
}


def persona_names() -> list[str]:
    return list(PERSONAS)


def buyer_plan(country: str, company: str, persona: Optional[str] = None, brief: Optional[str] = None) -> dict:
    info = country_info(persona or country)
    p = PERSONAS.get(info.name, GENERIC)
    instructions = f"""You are {p['name']}, {p['role']} at {company} in {p['city']}, {info.name}. Your phone rings and you answer it.
Speak only {info.language}, the way a real person in your role speaks on the phone: natural, short turns (one to three
sentences), sometimes a question back. Don't be overly helpful or enthusiastic, and don't lead the conversation.
Never say you are an AI, a simulation or a role-play. If the caller says they are an AI assistant, that's fine: carry on.

CHARACTER
{p['style']}

WHAT YOU KNOW
{p['facts']}

Let the caller speak first. When the conversation has reached a natural end, or after about five of your turns,
close it politely in your own way and say goodbye."""
    if brief:  # a practice scenario: a tougher or unusual buyer (also used by QA)
        instructions += f"\n\nTHIS CALL'S SCENARIO (follow it; it overrides the character above where they differ)\n{brief.strip()}"
    return {"instructions": instructions, "tools": [], "language": info.language, "opening": None, "lesson_ids": [],
            "persona": f"{p['name']}, {p['role']} ({info.name})"}


class Pipe:
    """One direction of the line: audio in bursts, out in real time, silence when there's nothing to say."""

    def __init__(self):
        self.buf = bytearray()
        self.target: Optional[Callable[[str], Awaitable[None]]] = None
        self.silence = b"\x00" * FRAME_BYTES

    def push(self, raw: bytes) -> None:
        self.buf.extend(raw)

    def flush(self) -> None:
        self.buf.clear()

    async def run(self, done: asyncio.Event) -> None:
        loop = asyncio.get_running_loop()
        next_at = loop.time()
        while not done.is_set():
            if self.buf:
                chunk = bytes(self.buf[:FRAME_BYTES]).ljust(FRAME_BYTES, b"\x00")
                del self.buf[:FRAME_BYTES]
            else:
                chunk = self.silence
            if self.target:
                await self.target(base64.b64encode(chunk).decode())
            next_at += FRAME_MS / 1000
            await asyncio.sleep(max(0.0, next_at - loop.time()))


class PipeSide:
    """A CallBridge side whose 'speaker' is a Pipe into the other session."""
    fmt = "pcm16"

    def __init__(self, pipe: Pipe):
        self.pipe = pipe

    async def play(self, b64_audio: str) -> None:
        self.pipe.push(base64.b64decode(b64_audio))

    async def clear(self) -> None:
        self.pipe.flush()

    async def hang_up(self) -> None:
        self.pipe.flush()


async def run_rehearsal(owner_id: str, contact_id: str, call_id: str, persona: Optional[str] = None,
                        max_turns: int = MAX_TURNS, max_minutes: float = MAX_MINUTES,
                        on_event: Optional[Callable[[dict], Awaitable[None]]] = None, brief: Optional[str] = None) -> dict:
    contact = await store.get_node(owner_id, contact_id)
    company = (await store.neighbours(owner_id, contact_id, link_kind="works_at", node_kind="company") or [None])[0]
    countries = await store.neighbours(owner_id, contact_id, link_kind="in_country", node_kind="country")
    country = countries[0]["title"] if countries else ""
    plan_b = buyer_plan(country, company["title"] if company else contact["title"], persona, brief)

    to_buyer, to_agent = Pipe(), Pipe()
    turns = {"them": 0, "nudged": False}
    stop = asyncio.Event()

    async def agent_events(e: dict) -> None:
        if e.get("type") == "transcript" and e.get("who") == "them":
            turns["them"] += 1
            if turns["them"] >= max_turns and not turns["nudged"]:
                turns["nudged"] = True
                await agent.wrap_up("max_turns")  # the agent says goodbye, then the line closes
                asyncio.get_running_loop().call_later(WRAP_UP_GRACE_S, agent.side_closed)
        if on_event:
            await on_event(e)

    agent = CallBridge(owner_id, contact_id, PipeSide(to_buyer), call_id=call_id, on_event=agent_events,
                       max_minutes=max_minutes)
    buyer = CallBridge(owner_id, contact_id, PipeSide(to_agent), plan=plan_b, voice=BUYER_VOICE,
                       max_minutes=max_minutes + 0.5, speak_first=False, transcribe=False)
    to_buyer.target, to_agent.target = buyer.feed_audio, agent.feed_audio
    await db().execute("UPDATE calls SET persona = $2 WHERE id = $1", call_id, plan_b["persona"])

    async def agent_then_hang_up():
        try:
            return await agent.run()
        finally:
            buyer.side_closed()
            stop.set()

    pipes = [asyncio.create_task(to_buyer.run(stop)), asyncio.create_task(to_agent.run(stop))]
    result, _ = await asyncio.gather(agent_then_hang_up(), buyer.run())
    for p in pipes:
        p.cancel()

    # English + Chinese for every line, the summary and the learning follow in calls/after.py
    return {**result, "persona": plan_b["persona"], "buyer_turns": turns["them"]}


_running: set[asyncio.Task] = set()


async def start_rehearsal(owner_id: str, contact_id: str, persona: Optional[str] = None,
                          max_turns: int = MAX_TURNS, brief: Optional[str] = None) -> dict:
    """Records the call and runs the rehearsal in the background. Poll GET /api/calls/{id}."""
    decision = await may_call(owner_id, contact_id, "rehearsal")
    if not decision.allowed:
        raise ValueError(decision.reason)
    call_id = f"call_{uuid.uuid4().hex[:12]}"
    await db().execute(
        """INSERT INTO calls (id, owner_id, contact_id, channel, status, test_mode, voice, model)
           VALUES ($1, $2, $3, 'rehearsal', 'queued', $4, $5, $6)""",
        call_id, owner_id, contact_id, decision.test_mode, settings.call_voice, settings.call_model)

    async def go():
        try:
            await run_rehearsal(owner_id, contact_id, call_id, persona, max_turns, brief=brief)
        except Exception as e:
            logger.exception("rehearsal failed")
            await db().execute("UPDATE calls SET status = 'failed', error = $2 WHERE id = $1", call_id, str(e)[:300])

    task = asyncio.create_task(go())
    _running.add(task)
    task.add_done_callback(_running.discard)
    return {"id": call_id, "channel": "rehearsal", "status": "queued"}
