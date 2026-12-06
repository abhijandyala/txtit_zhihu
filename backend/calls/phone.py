"""Phone calls: place them through Twilio and bridge Twilio's media stream to the voice agent.

start_phone_call()  checks may_call, records the call with a one-time stream token, and asks Twilio to dial.
                    In test mode the number dialled is CALL_TEST_TO (your phone), never the contact's.
handle_stream()     the WebSocket Twilio connects to once the call is answered: checks the token, then runs
                    the CallBridge (start / media / mark / stop events in, media / clear out).
handle_status()     Twilio's status callbacks (ringing, answered, completed, no answer...), signature checked.
"""
import asyncio
import hmac
import json
import logging
import secrets
import uuid
from typing import Awaitable, Callable, Optional

from fastapi import WebSocket, WebSocketDisconnect

from calls import twilio
from calls.realtime import CallBridge
from calls.rules import may_call
from core import db
from settings import settings

logger = logging.getLogger("bridge.calls")

Dial = Callable[[str, str, str, int], Awaitable[str]]
STREAM_PATH = "/api/calls/twilio/stream"
STATUS_PATH = "/api/calls/twilio/status"
CALL_COLS = """id, owner_id, contact_id, channel, status, test_mode, to_number, real_to_number, persona, language,
               voice, model, twilio_sid, started_at, ended_at, duration_s, transcript, notes, summary, summary_zh,
               outcome, briefing_lesson_ids, learned, meeting_id, error, created_at, follow_up_id, next_step,
               next_step_zh, to_confirm, processed_at, after_error, applied_lessons"""


class CallRefused(RuntimeError):
    def __init__(self, message: str, decision=None):
        super().__init__(message)
        self.decision = decision  # the CallDecision behind it (rule code + params for the page's own text)


async def get_call(owner_id: str, call_id: str) -> Optional[dict]:
    r = await db().fetchrow(f"SELECT {CALL_COLS} FROM calls WHERE owner_id = $1 AND id = $2", owner_id, call_id)
    return dict(r) if r else None


async def calls_for(owner_id: str, contact_id: Optional[str] = None) -> list[dict]:
    """Calls, newest first, with who they were with."""
    cols = ", ".join(f"c.{c.strip()}" for c in CALL_COLS.split(","))
    rows = await db().fetch(
        f"""SELECT {cols}, n.title AS contact_title,
                   (SELECT k.title FROM links l JOIN nodes k ON k.id = l.dst
                    WHERE l.src = c.contact_id AND l.kind = 'works_at' LIMIT 1) AS company_title
            FROM calls c LEFT JOIN nodes n ON n.id = c.contact_id
            WHERE c.owner_id = $1 AND ($2::text IS NULL OR c.contact_id = $2) ORDER BY c.created_at DESC""",
        owner_id, contact_id)
    return [dict(r) for r in rows]


def public_urls() -> tuple[str, str]:
    base = settings.public_base_url
    if not base.startswith("https://"):
        raise CallRefused("Phone calls need a public https address for Twilio. Run scripts/tunnel.sh "
                          "(it puts the address in backend/.env as PUBLIC_BASE_URL), then try again.")
    return "wss://" + base[len("https://"):] + STREAM_PATH, base + STATUS_PATH


async def start_phone_call(owner_id: str, contact_id: str, dial: Dial = twilio.place_call) -> dict:
    decision = await may_call(owner_id, contact_id, "phone")
    if not decision.allowed:
        raise CallRefused(decision.reason, decision)
    ws_url, status_url = public_urls()
    call_id = f"call_{uuid.uuid4().hex[:12]}"
    token = secrets.token_urlsafe(24)
    await db().execute(
        """INSERT INTO calls (id, owner_id, contact_id, channel, status, test_mode, to_number, real_to_number, voice, model,
                              stream_token)
           VALUES ($1, $2, $3, 'phone', 'queued', $4, $5, $6, $7, $8, $9)""",
        call_id, owner_id, contact_id, decision.test_mode, decision.to_number, decision.real_to_number,
        settings.call_voice, settings.call_model, token)
    twiml = twilio.stream_twiml(ws_url, {"call": call_id, "t": token})
    try:
        sid = await dial(decision.to_number, twiml, f"{status_url}?call={call_id}", settings.call_max_minutes * 60 + 60)
    except Exception as e:
        await db().execute("UPDATE calls SET status = 'failed', error = $2, stream_token = NULL WHERE id = $1",
                           call_id, str(e)[:400])
        raise
    await db().execute("UPDATE calls SET twilio_sid = $2 WHERE id = $1", call_id, sid)
    logger.info(f"call {call_id}: dialling {'your test phone' if decision.test_mode else 'the contact'} (twilio {sid})")
    return {**(await get_call(owner_id, call_id)), "reason": decision.reason}


class TwilioSide:
    """Twilio's end of the bridge: G.711 mu-law 8 kHz both ways."""
    fmt = "pcmu"

    def __init__(self, ws: WebSocket, stream_sid: str, call_sid: str):
        self.ws, self.stream_sid, self.call_sid = ws, stream_sid, call_sid
        self.closed = False

    async def _send(self, msg: dict) -> None:
        if not self.closed:
            try:
                await self.ws.send_text(json.dumps(msg))
            except Exception:
                self.closed = True

    async def play(self, b64_audio: str) -> None:
        await self._send({"event": "media", "streamSid": self.stream_sid, "media": {"payload": b64_audio}})

    async def clear(self) -> None:
        await self._send({"event": "clear", "streamSid": self.stream_sid})

    async def hang_up(self) -> None:
        if not self.closed:
            self.closed = True
            try:
                await self.ws.close()  # with nothing after <Connect>, Twilio ends the call
            except Exception:
                pass
        if self.call_sid and settings.twilio_auth_token:
            try:
                await twilio.hang_up(self.call_sid)
            except Exception:
                logger.info("twilio hang-up after the stream closed was not needed")


async def handle_stream(ws: WebSocket) -> None:
    await ws.accept()
    bridge: Optional[CallBridge] = None
    task: Optional[asyncio.Task] = None
    try:
        while True:
            msg = json.loads(await ws.receive_text())
            event = msg.get("event")
            if event == "start" and bridge is None:
                start = msg.get("start", {})
                params = start.get("customParameters") or {}
                call_id, token = params.get("call", ""), params.get("t", "")
                row = await db().fetchrow("SELECT owner_id, contact_id, stream_token, status, twilio_sid FROM calls "
                                          "WHERE id = $1 AND channel = 'phone'", call_id)
                if not row or not row["stream_token"] or not hmac.compare_digest(row["stream_token"], token):
                    logger.warning(f"twilio stream refused: bad call id or token ({call_id!r})")
                    await ws.close(code=4403)
                    return
                await db().execute("UPDATE calls SET stream_token = NULL, twilio_sid = COALESCE(twilio_sid, $2) "
                                   "WHERE id = $1", call_id, start.get("callSid"))
                side = TwilioSide(ws, start.get("streamSid") or msg.get("streamSid", ""), start.get("callSid", ""))
                bridge = CallBridge(row["owner_id"], row["contact_id"], side, call_id=call_id)
                task = asyncio.create_task(bridge.run())
            elif event == "media" and bridge is not None:
                media = msg.get("media", {})
                if media.get("track", "inbound") == "inbound":
                    await bridge.feed_audio(media.get("payload", ""))
            elif event == "stop":
                break
            if task is not None and task.done():
                break
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        if bridge is not None:
            bridge.side_closed()
        if task is not None:
            try:
                await task
            except Exception:
                logger.exception("call bridge task failed")


STATUS_MAP = {"queued": "queued", "initiated": "queued", "ringing": "ringing", "in-progress": "in_progress",
              "answered": "in_progress", "completed": "completed", "busy": "no_answer", "no-answer": "no_answer",
              "canceled": "no_answer", "failed": "failed"}
ORDER = ["queued", "ringing", "in_progress", "completed", "no_answer", "failed"]


async def handle_status(call_id: str, form: dict[str, str]) -> Optional[str]:
    """Applies one status callback. Never moves a call backwards (a finished call stays finished)."""
    new = STATUS_MAP.get(form.get("CallStatus", ""))
    row = await db().fetchrow("SELECT status, duration_s, transcript FROM calls WHERE id = $1", call_id)
    if not new or not row:
        return None
    current = row["status"]
    if current in ("completed", "failed", "no_answer"):
        return current  # finished: a late or replayed callback changes nothing
    if ORDER.index(new) <= ORDER.index(current):
        new = current
    if new == "completed" and not row["transcript"] and form.get("CallDuration", "0") == "0":
        new = "no_answer"
    duration = row["duration_s"] if row["duration_s"] is not None else (
        int(form["CallDuration"]) if form.get("CallDuration", "").isdigit() else None)
    error = None
    if form.get("CallStatus") == "failed":
        error = f"Twilio: call failed ({form.get('ErrorCode') or 'no code'})"
    await db().execute("UPDATE calls SET status = $2, duration_s = $3, twilio_sid = COALESCE(twilio_sid, $4), "
                       "error = COALESCE(error, $5), stream_token = CASE WHEN $2 IN ('completed', 'no_answer', 'failed') "
                       "THEN NULL ELSE stream_token END WHERE id = $1",
                       call_id, new, duration, form.get("CallSid"), error)
    return new
