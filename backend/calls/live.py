"""Live call feed: every event of a running call (transcript lines, translations, interruptions, tools, the end, and
"processed" when the summary and learning are ready), kept in memory so a screen can join at any time.

The bridge publishes; WS /api/calls/{id}/events replays what happened so far, then streams the rest.
POST /api/calls/{id}/end asks a running call to hang up (phone, browser or rehearsal).
"""
import asyncio
import time
from typing import Optional

KEEP_S = 15 * 60  # forget a finished call's feed after this

_feeds: dict[str, dict] = {}


def _feed(call_id: str) -> dict:
    f = _feeds.get(call_id)
    if f is None:
        f = _feeds[call_id] = {"events": [], "subs": set(), "bridge": None, "done_at": None}
    return f


def _sweep() -> None:
    now = time.monotonic()
    for cid in [c for c, f in _feeds.items() if f["done_at"] and now - f["done_at"] > KEEP_S]:
        _feeds.pop(cid, None)


def register(call_id: str, bridge) -> None:
    _sweep()
    _feed(call_id)["bridge"] = bridge


def publish(call_id: str, event: dict) -> None:
    f = _feed(call_id)
    f["events"].append(event)
    for q in list(f["subs"]):
        q.put_nowait(event)
    if event.get("type") == "processed":
        f["done_at"] = time.monotonic()
        f["bridge"] = None


def subscribe(call_id: str) -> tuple[list[dict], asyncio.Queue]:
    f = _feed(call_id)
    q: asyncio.Queue = asyncio.Queue()
    f["subs"].add(q)
    return list(f["events"]), q


def unsubscribe(call_id: str, q: asyncio.Queue) -> None:
    f = _feeds.get(call_id)
    if f:
        f["subs"].discard(q)


def end(call_id: str) -> bool:
    f = _feeds.get(call_id)
    bridge: Optional[object] = f and f.get("bridge")
    if bridge is None:
        return False
    bridge.side_closed()
    return True
