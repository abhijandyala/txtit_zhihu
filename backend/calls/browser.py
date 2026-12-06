"""Browser calls ("talk now"): you talk with the agent from the app, no phone involved.

Practice mode: you play the buyer (in any language) and the agent calls exactly as it would for real, with the
contact's plan, lessons and tools. Nothing leaves the app except the OpenAI session (no outside requests from the
page, so it works from China).

start_browser_call()   records the call with a one-time token
handle_stream()        WebSocket /api/calls/browser/stream?call=<id>&t=<token>, signed-in owner only:
   in:  binary frames = PCM16 24 kHz mono from the microphone; text {"type": "end"} to hang up
   out: binary frames = the agent's PCM16 24 kHz audio; text JSON events (transcript, clear, interrupted, tool,
        started, ended). "clear" means: stop playing now, they started talking.
"""
import asyncio
import base64
import hmac
import json
import logging
import secrets
import uuid
from typing import Optional

from fastapi import WebSocket, WebSocketDisconnect

from calls.phone import get_call
from calls.realtime import CallBridge
from calls.rules import may_call
from core import db
from settings import settings

logger = logging.getLogger("bridge.calls")
STREAM_PATH = "/api/calls/browser/stream"
PRACTICE = "you (practice)"


class BrowserCallRefused(RuntimeError):
    pass


async def start_browser_call(owner_id: str, contact_id: str) -> dict:
    decision = await may_call(owner_id, contact_id, "browser")
    if not decision.allowed:
        raise BrowserCallRefused(decision.reason)
    call_id = f"call_{uuid.uuid4().hex[:12]}"
    token = secrets.token_urlsafe(24)
    await db().execute(
        """INSERT INTO calls (id, owner_id, contact_id, channel, status, test_mode, persona, voice, model, stream_token)
           VALUES ($1, $2, $3, 'browser', 'queued', $4, $5, $6, $7, $8)""",
        call_id, owner_id, contact_id, decision.test_mode, PRACTICE, settings.call_voice, settings.call_model, token)
    call = await get_call(owner_id, call_id)
    return {**call, "token": token, "stream_path": f"{STREAM_PATH}?call={call_id}&t={token}"}


async def _owner(ws: WebSocket) -> Optional[str]:
    token = ws.cookies.get("session_token")
    if not token:
        return None
    return await db().fetchval(
        "SELECT user_id FROM sessions WHERE session_token = $1 AND expires_at > now()", token)


class BrowserSide:
    fmt = "pcm16"

    def __init__(self, ws: WebSocket):
        self.ws = ws
        self.closed = False

    async def _text(self, msg: dict) -> None:
        if not self.closed:
            try:
                await self.ws.send_text(json.dumps(msg, ensure_ascii=False, default=str))
            except Exception:
                self.closed = True

    async def play(self, b64_audio: str) -> None:
        if not self.closed:
            try:
                await self.ws.send_bytes(base64.b64decode(b64_audio))
            except Exception:
                self.closed = True

    async def clear(self) -> None:
        await self._text({"type": "clear"})

    async def event(self, e: dict) -> None:
        await self._text(e)

    async def hang_up(self) -> None:
        if not self.closed:
            await self._text({"type": "bye"})
            self.closed = True
            try:
                await self.ws.close()
            except Exception:
                pass


async def handle_stream(ws: WebSocket, call_id: str, token: str) -> None:
    origin = ws.headers.get("origin")
    if origin and origin not in settings.cors_origins:
        await ws.close(code=4403)
        return
    owner = await _owner(ws)
    row = await db().fetchrow("SELECT owner_id, contact_id, stream_token FROM calls WHERE id = $1 AND channel = 'browser'",
                              call_id) if owner else None
    if not row or row["owner_id"] != owner or not row["stream_token"] or not hmac.compare_digest(row["stream_token"], token):
        await ws.close(code=4403)
        return
    await ws.accept()
    await db().execute("UPDATE calls SET stream_token = NULL WHERE id = $1", call_id)
    import guard
    guard.current_owner.set(owner)  # this WebSocket's work counts for this owner
    left_min = None
    if guard.is_guest(owner):
        left_min = max(0.5, (guard.LIMITS["browser_seconds"] - await guard.used(owner, "browser_seconds")) / 60)
    side = BrowserSide(ws)
    bridge = CallBridge(owner, row["contact_id"], side, call_id=call_id, on_event=side.event,
                        max_minutes=min(settings.call_max_minutes, left_min) if left_min else None)
    task = asyncio.create_task(bridge.run())
    try:
        while not task.done():
            msg = await ws.receive()
            if msg.get("type") == "websocket.disconnect":
                break
            if msg.get("bytes"):
                await bridge.feed_audio(base64.b64encode(msg["bytes"]).decode())
            elif msg.get("text"):
                try:
                    data = json.loads(msg["text"])
                except ValueError:
                    continue
                if data.get("type") == "end":
                    break
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        bridge.side_closed()
        try:
            result = await task
            await guard.add(owner, "browser_seconds", result.get("duration_s") or 0)
        except Exception:
            logger.exception("browser call bridge failed")


STUCK_AFTER_S = 120


async def fail_stuck() -> int:
    """Browser calls whose page never connected (closed before the stream opened) are marked failed after 2 minutes,
    so the Calls page has no rows stuck at "queued"."""
    r = await db().execute(
        f"""UPDATE calls SET status = 'failed', error = 'Never connected (the page was closed before the call started)',
                summary = 'No conversation: the call never connected.', summary_zh = '没有通话：通话未能接通。',
                stream_token = NULL, processed_at = now()
            WHERE channel = 'browser' AND status = 'queued' AND created_at < now() - interval '{STUCK_AFTER_S} seconds'""")
    n = int(r.split()[-1]) if r.startswith("UPDATE") else 0
    if n:
        logger.info(f"marked {n} browser call(s) that never connected as failed")
    return n
