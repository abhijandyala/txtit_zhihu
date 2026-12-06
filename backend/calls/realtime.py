"""The realtime voice bridge: one call = one audio side <-> one OpenAI Realtime session.

The audio side is whatever carries the other person's voice:
  - phone (Twilio Media Streams): G.711 mu-law 8 kHz, which OpenAI takes directly (audio/pcmu)
  - browser ("talk now"):         PCM16 24 kHz mono (audio/pcm)
  - rehearsal:                    another Realtime session playing the buyer (Card 4.6)

A side implements AudioSide; it pushes the person's audio in with bridge.feed_audio(b64) and calls
bridge.side_closed() when they hang up. The bridge:
  - configures the session (call plan, voice, formats, server VAD, live transcription, tools)
  - makes the agent speak first: the exact disclosure line from the plan
  - barge-in: when the person starts talking, the side stops playback (clear) and the agent's turn is
    truncated to what was actually heard, so the model knows where it was cut off
  - runs tool calls (calls.brain.run_tool) and continues the conversation with their results
  - keeps a transcript of both sides with times (seconds from the start), streamed to on_event and saved
  - ends the call itself: after each buyer turn a fast check asks whether they're wrapping up ("I have to go,
    thanks, goodbye"); then the agent says goodbye (asked for one if its reply wasn't one) and the line closes
    after it has played. The same goodbye runs 45 s before CALL_MAX_MINUTES and when a rehearsal hits its turn limit.
  - closes cleanly on hang-up or error
"""
import asyncio
import base64
import json
import logging
import ssl
import time
from datetime import datetime, timezone
from typing import Awaitable, Callable, Literal, Optional, Protocol

import certifi
import websockets

from calls import live
from calls.brain import call_plan, run_tool
from calls.translate import translate_lines
from core import db
from settings import settings

logger = logging.getLogger("bridge.calls")

SSL = ssl.create_default_context(cafile=certifi.where())
URL = "wss://api.openai.com/v1/realtime?model={model}"
TRANSCRIBE_MODEL = "gpt-live-transcribe"
Fmt = Literal["pcmu", "pcm16"]
FORMATS = {"pcmu": {"type": "audio/pcmu"}, "pcm16": {"type": "audio/pcm", "rate": 24000}}
BYTES_PER_MS = {"pcmu": 8, "pcm16": 48}  # 8 kHz x 1 byte; 24 kHz x 2 bytes
GOODBYE_GRACE_S = 0.6  # after end_call, let the last words finish playing


class AudioSide(Protocol):
    fmt: Fmt

    async def play(self, b64_audio: str) -> None: ...   # agent audio for the person to hear
    async def clear(self) -> None: ...                  # stop playback now (they started talking)
    async def hang_up(self) -> None: ...                # the bridge ended the call


EventFn = Callable[[dict], Awaitable[None]]


class CallBridge:
    def __init__(self, owner_id: str, contact_id: str, side: AudioSide, *, call_id: Optional[str] = None,
                 plan: Optional[dict] = None, model: Optional[str] = None, voice: Optional[str] = None,
                 max_minutes: Optional[float] = None, on_event: Optional[EventFn] = None,
                 opening: Optional[str] = None, speak_first: bool = True, transcribe: bool = True):
        self.owner_id, self.contact_id, self.side, self.call_id = owner_id, contact_id, side, call_id
        self.plan, self.on_event = plan, on_event
        self.model = model or settings.call_model
        self.voice = voice or settings.call_voice
        self.max_s = 60 * (max_minutes if max_minutes is not None else settings.call_max_minutes)
        self.opening = opening  # override the plan's first sentence (practice calls)
        self.speak_first = speak_first  # False for the AI buyer in a rehearsal: it answers the phone
        self.transcribe = transcribe
        self.ws = None
        self.t0 = 0.0
        self.transcript: list[dict] = []
        self.done = asyncio.Event()
        self.end_reason = ""
        self.outcome: Optional[str] = None
        self.error: Optional[str] = None
        self.interruptions = 0
        self.tool_calls: list[dict] = []
        # the agent audio item being played: for truncation on barge-in
        self._item: Optional[str] = None
        self._item_first = 0.0
        self._item_bytes = 0
        self._truncated: set[str] = set()
        self._speech_at: dict[str, float] = {}
        self._agent_started = 0.0
        self._translations: set[asyncio.Task] = set()
        self._closing = None        # None | "pending" (the reply in progress may be the goodbye) | "goodbye_sent"
        self._responding = False
        self._goodbye_tries = 0
        self._ready = asyncio.Event()

    # ---------- helpers ----------
    def now(self) -> float:
        return round(time.monotonic() - self.t0, 2) if self.t0 else 0.0

    async def _send(self, event: dict) -> None:
        if self.ws is not None:
            try:
                await self.ws.send(json.dumps(event))
            except websockets.ConnectionClosed:
                self._finish("openai_closed")

    async def _emit(self, event: dict) -> None:
        if self.call_id and self.speak_first:
            live.publish(self.call_id, event)
        if self.on_event:
            try:
                await self.on_event(event)
            except Exception:
                logger.exception("on_event failed")

    def _finish(self, reason: str) -> None:
        if not self.done.is_set():
            self.end_reason = reason
            self.done.set()

    async def _line(self, who: str, text: str, t: float, **extra) -> None:
        text = (text or "").strip()
        if not text:
            return
        line = {"who": who, "text": text, "t": t, "seq": len(self.transcript), **extra}
        self.transcript.append(line)
        await self._emit({"type": "transcript", **line})
        if self.speak_first:  # the agent's call: English + Chinese for the live screen (fast model)
            task = asyncio.create_task(self._translate(line))
            self._translations.add(task)
            task.add_done_callback(self._translations.discard)

    async def _translate(self, line: dict) -> None:
        out = (await translate_lines([dict(line)], self.plan.get("language", "")))[0]
        if out.get("en"):
            line["en"], line["zh"] = out["en"], out.get("zh", "")
            await self._emit({"type": "translation", "seq": line["seq"], "en": line["en"], "zh": line["zh"]})

    async def wrap_up(self, why: str) -> None:
        """End the call politely: the agent says goodbye (once), then the line closes."""
        if self._closing or self.done.is_set():
            return
        self.end_reason_hint = why
        if self._responding:
            self._closing = "pending"  # its reply to the buyer's goodbye is probably the goodbye; checked when done
        else:
            await self._ask_goodbye()

    async def _ask_goodbye(self) -> None:
        self._closing = "goodbye_sent"
        await self._send({"type": "response.create", "response": {"tool_choice": "none", "instructions":
            "Close the call now in one short turn, in the language you are speaking: repeat the agreed next step in one "
            "sentence (if there is one), thank them, and say goodbye. Nothing else."}})

    async def _check_ending(self, text: str) -> None:
        """After a buyer turn: are they wrapping up? (fast yes/no; the call goes on if unsure)"""
        if self._closing or self.done.is_set() or not text.strip():
            return
        recent = "\n".join(f"{'Agent' if l['who'] == 'agent' else 'Buyer'}: {l.get('en') or l['text']}" for l in self.transcript[-5:])
        try:
            import ai
            ending = await ai.quick_yes_no(
                "Is the BUYER ending this phone call in their last line: saying goodbye or farewell, saying they have to "
                "go now, or asking to end the call? Requests, questions, thanks or agreeing a next step without a goodbye "
                "are NOT an ending.",
                recent)
        except Exception:
            return
        if ending:
            logger.info(f"call {self.call_id}: the buyer is wrapping up")
            await self.wrap_up("goodbye")

    async def _was_goodbye(self) -> bool:
        last = next((l for l in reversed(self.transcript) if l["who"] == "agent"), None)
        if not last:
            return False
        try:
            import ai
            return await ai.quick_yes_no("Does this line end the phone call with a goodbye or farewell?", last.get("en") or last["text"])
        except Exception:
            return True

    async def nudge(self, text: str) -> None:
        """A system note mid-call (e.g. "wrap up now")."""
        await self._send({"type": "conversation.item.create", "item": {
            "type": "message", "role": "system", "content": [{"type": "input_text", "text": text}]}})

    # ---------- the side pushes audio in ----------
    async def feed_audio(self, b64_audio: str) -> None:
        if self._ready.is_set() and not self.done.is_set():
            await self._send({"type": "input_audio_buffer.append", "audio": b64_audio})

    def side_closed(self) -> None:
        self._finish("hung_up")

    # ---------- session ----------
    def _session(self) -> dict:
        fmt = FORMATS[self.side.fmt]
        return {
            "type": "realtime",
            "instructions": self.plan["instructions"],
            "output_modalities": ["audio"],
            "audio": {
                "input": {"format": fmt, "transcription": {"model": TRANSCRIBE_MODEL} if self.transcribe else None,
                          "noise_reduction": {"type": "near_field"} if self.side.fmt == "pcm16" else None,
                          "turn_detection": {"type": "server_vad", "threshold": 0.5, "prefix_padding_ms": 300,
                                             "silence_duration_ms": 600, "create_response": True,
                                             "interrupt_response": True}},
                "output": {"format": fmt, "voice": self.voice},
            },
            "tools": self.plan.get("tools") or [],
            "tool_choice": "auto" if self.plan.get("tools") else "none",
        }

    async def _say_opening(self) -> None:
        line = self.opening or self.plan["opening"]
        await self._send({"type": "response.create", "response": {
            "instructions": f"Start the call now. Say exactly this, in {self.plan['language']}, and then stop and "
                            f"wait for their answer:\n\"{line}\""}})

    async def _db(self, sql: str, *args) -> None:
        if self.call_id:
            try:
                await db().execute(sql, self.call_id, *args)
            except Exception:
                logger.exception("saving the call failed")

    # ---------- events from OpenAI ----------
    async def _barge_in(self, ev: dict) -> None:
        self._speech_at[ev.get("item_id", "")] = self.now()
        await self._emit({"type": "speech_started", "t": self.now()})
        if self._item and self._item_bytes and self._audio_left_s() > 0.05:
            heard_ms = min(int((time.monotonic() - self._item_first) * 1000),
                           self._item_bytes // BYTES_PER_MS[self.side.fmt])
            await self.side.clear()
            await self._send({"type": "conversation.item.truncate", "item_id": self._item,
                              "content_index": 0, "audio_end_ms": max(0, heard_ms)})
            self._truncated.add(self._item)
            for line in self.transcript:  # its text usually arrived before they cut in
                if line.get("item_id") == self._item:
                    line["interrupted"] = True
            self.interruptions += 1
            await self._emit({"type": "interrupted", "t": self.now(), "heard_ms": heard_ms, "item_id": self._item})
            self._item, self._item_bytes = None, 0

    async def _audio_delta(self, ev: dict) -> None:
        item = ev.get("item_id")
        if item != self._item:
            self._item, self._item_first, self._item_bytes = item, time.monotonic(), 0
            self._agent_started = self.now()
        self._item_bytes += len(ev["delta"]) * 3 // 4
        await self.side.play(ev["delta"])

    def _audio_left_s(self) -> float:
        """How much of the current agent audio is still playing on the far side (estimated)."""
        if not self._item:
            return 0.0
        total = self._item_bytes / BYTES_PER_MS[self.side.fmt] / 1000
        return max(0.0, total - (time.monotonic() - self._item_first))

    async def _tools(self, response: dict) -> None:
        if self._closing and response.get("status") in ("completed", "cancelled", "failed", "incomplete"):
            if response.get("status") == "cancelled" and self._goodbye_tries < 3:
                # they talked over it: keep listening, and check the agent's next reply for the goodbye
                self._goodbye_tries += 1
                self._closing = "pending"
                return
            if self._closing == "pending":
                await asyncio.sleep(0.4)  # its transcript lands just after response.done
                if not await self._was_goodbye():
                    await self._ask_goodbye()
                    return
            # this was the goodbye: let it finish playing, then hang up
            await asyncio.sleep(self._audio_left_s() + GOODBYE_GRACE_S)
            self._finish(getattr(self, "end_reason_hint", "goodbye"))
            return
        calls = [o for o in response.get("output", []) if o.get("type") == "function_call"]
        if not calls:
            return
        if self._closing:
            return
        hang_up = False
        for c in calls:
            result = await run_tool(self.owner_id, self.contact_id, self.call_id, c["name"], c.get("arguments") or "{}")
            self.tool_calls.append({"name": c["name"], "arguments": c.get("arguments"), "result": result, "t": self.now()})
            await self._emit({"type": "tool", "name": c["name"], "arguments": c.get("arguments"), "result": result,
                              "t": self.now()})
            if c["name"] == "end_call":
                self.outcome = result.get("outcome")
                hang_up = True
                result = {"ok": True, "now": "Say goodbye now, in one short turn: repeat the next step in one sentence, "
                                             "thank them, goodbye. Nothing else; the line closes after it."}
            await self._send({"type": "conversation.item.create", "item": {
                "type": "function_call_output", "call_id": c["call_id"], "output": json.dumps(result, ensure_ascii=False)}})
        if hang_up:
            self._closing = "goodbye_sent"
            await self._send({"type": "response.create", "response": {"tool_choice": "none"}})
        else:
            await self._send({"type": "response.create"})

    async def _handle(self, ev: dict) -> None:
        kind = ev.get("type", "")
        if kind == "session.updated" and not self._ready.is_set():
            self._ready.set()
            if self.speak_first:
                await self._say_opening()
        elif kind == "response.created":
            self._responding = True
        elif kind == "response.output_audio.delta":
            await self._audio_delta(ev)
        elif kind == "input_audio_buffer.speech_started":
            await self._barge_in(ev)
        elif kind == "response.output_audio_transcript.done":
            item = ev.get("item_id")
            await self._line("agent", ev.get("transcript", ""), self._agent_started,
                             interrupted=item in self._truncated, item_id=item)
        elif kind == "conversation.item.input_audio_transcription.completed":
            await self._line("them", ev.get("transcript", ""), self._speech_at.get(ev.get("item_id", ""), self.now()))
            if self.speak_first:  # the agent's call: is the buyer wrapping up?
                task = asyncio.create_task(self._check_ending(ev.get("transcript", "")))
                self._translations.add(task)
                task.add_done_callback(self._translations.discard)
        elif kind == "response.done":
            self._responding = False
            r = ev.get("response", {})
            if r.get("status") == "failed":
                logger.warning(f"response failed: {json.dumps(r.get('status_details'))[:300]}")
            await self._tools(r)
        elif kind == "error":
            err = ev.get("error", {})
            # truncating audio that already finished, or cancelling nothing, is harmless
            if err.get("code") in ("response_cancel_not_active",) or "truncate" in (err.get("message") or "").lower():
                logger.info(f"realtime: {err.get('message')}")
            else:
                logger.warning(f"realtime error: {err}")
                await self._emit({"type": "error", "message": err.get("message", "")})

    async def _reader(self) -> None:
        try:
            async for raw in self.ws:
                await self._handle(json.loads(raw))
                if self.done.is_set():
                    return
        except websockets.ConnectionClosed as e:
            if not self.done.is_set():
                self.error = f"OpenAI closed the connection ({e.code})"
        self._finish("openai_closed")

    async def _clock(self) -> None:
        warn = max(0.0, self.max_s - 45)
        try:
            await asyncio.wait_for(self.done.wait(), timeout=warn)
            return
        except asyncio.TimeoutError:
            pass
        if self.max_s > 60 and self.speak_first:
            await self.wrap_up("time_limit")  # 45 s left: say goodbye
        try:
            await asyncio.wait_for(self.done.wait(), timeout=self.max_s - warn)
        except asyncio.TimeoutError:
            self._finish("time_limit")

    # ---------- run ----------
    async def run(self) -> dict:
        """Runs the whole call. Returns the result (also saved on the calls row)."""
        self.plan = self.plan or await call_plan(self.owner_id, self.contact_id)
        if self.call_id and self.speak_first:
            live.register(self.call_id, self)
        started = datetime.now(timezone.utc)
        await self._db("""UPDATE calls SET status = 'in_progress', started_at = $2, language = $3, voice = $4, model = $5,
                          briefing_lesson_ids = $6 WHERE id = $1""",
                       started, self.plan["language"], self.voice, self.model, self.plan.get("lesson_ids", []))
        tasks = []
        try:
            self.ws = await websockets.connect(
                URL.format(model=self.model), ssl=SSL, open_timeout=20, max_size=None,
                additional_headers={"Authorization": f"Bearer {settings.openai_api_key}"})
            self.t0 = time.monotonic()
            await self._send({"type": "session.update", "session": self._session()})
            await self._emit({"type": "started", "language": self.plan["language"], "lesson_ids": self.plan.get("lesson_ids", []),
                              "lessons": [{k: l.get(k) for k in ("id", "text", "type", "scope", "source", "strength", "zh")}
                                          for l in self.plan.get("lessons", [])],
                              "opening": self.opening or self.plan.get("opening")})
            tasks = [asyncio.create_task(self._reader()), asyncio.create_task(self._clock())]
            await self.done.wait()
        except Exception as e:
            logger.exception("call bridge failed")
            self.error = f"{type(e).__name__}: {e}"[:300]
            self._finish("error")
        finally:
            for t in tasks:
                t.cancel()
            if self.ws is not None:
                try:
                    await self.ws.close()
                except Exception:
                    pass
        ended = datetime.now(timezone.utc)
        if self._translations:  # let the last lines' translations land in the saved transcript
            await asyncio.wait(list(self._translations), timeout=8)
        self.transcript.sort(key=lambda l: l["t"])
        for line in self.transcript:
            line.pop("item_id", None)
        result = {
            "end_reason": self.end_reason, "outcome": self.outcome, "error": self.error,
            "duration_s": int((ended - started).total_seconds()), "transcript": self.transcript,
            "interruptions": self.interruptions, "tool_calls": self.tool_calls,
            "language": self.plan["language"], "lesson_ids": self.plan.get("lesson_ids", []),
        }
        status = "failed" if self.error and not any(l["who"] == "them" for l in self.transcript) else "completed"
        await self._db("""UPDATE calls SET status = $2, ended_at = $3, duration_s = $4, transcript = $5, error = $6,
                          outcome = COALESCE(NULLIF(outcome, ''), $7) WHERE id = $1""",
                       status, ended, result["duration_s"], self.transcript, self.error, self.outcome or "")
        await self._emit({"type": "ended", "end_reason": self.end_reason, "outcome": self.outcome, "status": status})
        try:
            await self.side.hang_up()
        except Exception:
            pass
        import guard  # live voice minutes count toward the demo's daily budget
        await guard.note_spend(guard.REALTIME_USD_PER_MIN * result["duration_s"] / 60, self.owner_id)
        if self.call_id and self.speak_first:  # the agent's call (not the AI buyer's session): summary + learning
            from calls.after import schedule_after_call
            schedule_after_call(self.owner_id, self.call_id)
        return result


def b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode()
