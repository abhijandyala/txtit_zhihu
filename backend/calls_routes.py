"""Call routes. Owner-only, except the two Twilio endpoints, which check a per-call token / Twilio's signature."""
import json
from typing import Literal, Optional
from urllib.parse import parse_qsl

from fastapi import APIRouter, Depends, HTTPException, Request, Response, WebSocket
from pydantic import BaseModel, Field

from calls import after, browser, live, phone, rehearsal, twilio
from calls.rules import may_call
from core import get_current_user
from settings import settings

router = APIRouter(prefix="/api/calls", tags=["calls"])


class CallIn(BaseModel):
    contact_id: str
    channel: Literal["phone", "browser", "rehearsal"] = "phone"


def _public(call: dict) -> dict:
    return {k: v for k, v in call.items() if k != "stream_token"}


@router.get("/check", summary="Whether a contact may be called on a channel, and which number would ring")
async def check(contact_id: str, channel: Literal["phone", "browser", "rehearsal"] = "phone", user=Depends(get_current_user)):
    d = await may_call(user["user_id"], contact_id, channel)
    return {**d.dict(), "public_url_set": settings.public_base_url.startswith("https://")}


@router.post("", summary="Start a call. Phone: Twilio dials (your own phone in test mode). "
                          "Browser: returns the stream to open from the page (practice: you play the buyer)")
async def start_call(body: CallIn, user=Depends(get_current_user)):
    import guard
    if body.channel == "phone" and guard.is_guest(user["user_id"]):
        raise guard.Limited("phone")
    if body.channel == "browser":
        await guard.check(user["user_id"], "browser_seconds", 1)  # demo accounts: 15 minutes a day
        try:
            return _public(await browser.start_browser_call(user["user_id"], body.contact_id))
        except browser.BrowserCallRefused as e:
            raise HTTPException(409, str(e))
    if body.channel != "phone":
        raise HTTPException(400, "Rehearsals start at /api/calls/rehearse.")
    try:
        return _public(await phone.start_phone_call(user["user_id"], body.contact_id))
    except phone.CallRefused as e:
        d = getattr(e, "decision", None)
        rule = {"code": d.code, "params": d.params} if d and d.code else None
        raise HTTPException(409, str(e), headers={"X-Call-Rule": json.dumps(rule)} if rule else None)
    except twilio.TwilioError as e:
        raise HTTPException(502, str(e))


class RehearseIn(BaseModel):
    contact_id: str
    persona: Optional[str] = None  # a country (Japan, Spain, United Arab Emirates, Brazil); default: the contact's
    max_turns: int = 6
    buyer_brief: Optional[str] = Field(None, max_length=1000)  # a practice scenario for the AI buyer (e.g. a tough negotiator)


@router.post("/rehearse", summary="Practice call: the agent calls an AI buyer (runs in the background; poll the call)")
async def rehearse(body: RehearseIn, user=Depends(get_current_user)):
    import guard
    await guard.take(user["user_id"], "rehearsal")  # demo accounts: 5 rehearsals a day
    try:
        return await rehearsal.start_rehearsal(user["user_id"], body.contact_id, body.persona, max(2, min(10, body.max_turns)),
                                               brief=body.buyer_brief)
    except ValueError as e:
        await guard.give_back(user["user_id"], "rehearsal")  # it never started: don't charge the visitor
        raise HTTPException(409, str(e))


@router.get("/personas", summary="The AI buyers you can rehearse with")
async def personas(user=Depends(get_current_user)):
    return {"personas": rehearsal.persona_names()}


@router.get("", summary="Your calls, newest first (optionally for one contact)")
async def list_calls(request: Request, contact_id: Optional[str] = None, user=Depends(get_current_user)):
    from zh import wants_zh
    zh = wants_zh(request)
    return {"calls": [await after.detail(user["user_id"], c, zh) for c in await phone.calls_for(user["user_id"], contact_id)]}


@router.get("/{call_id}", summary="One call with its transcript")
async def get_call(call_id: str, request: Request, user=Depends(get_current_user)):
    from zh import wants_zh
    call = await phone.get_call(user["user_id"], call_id)
    if not call:
        raise HTTPException(404, "Call not found")
    return await after.detail(user["user_id"], call, wants_zh(request))


@router.post("/{call_id}/end", summary="Hang up a running call (phone, browser or rehearsal)")
async def end_call(call_id: str, user=Depends(get_current_user)):
    call = await phone.get_call(user["user_id"], call_id)
    if not call:
        raise HTTPException(404, "Call not found")
    ended = live.end(call_id)
    if not ended and call["channel"] == "phone" and call["twilio_sid"] and call["status"] in ("queued", "ringing"):
        await twilio.hang_up(call["twilio_sid"])  # still ringing: cancel it at Twilio
        ended = True
    return {"ended": ended}


@router.post("/{call_id}/retry-summary", summary="Summarise a call again after its summary failed (e.g. the AI was down)")
async def retry_summary(call_id: str, user=Depends(get_current_user)):
    from calls.after import retry
    try:
        done = await retry(user["user_id"], call_id)
    except ValueError as e:
        raise HTTPException(409, str(e))
    if done is None:
        raise HTTPException(404, "No such call")
    return _public(await phone.get_call(user["user_id"], call_id))


@router.websocket("/{call_id}/events")
async def call_events(ws: WebSocket, call_id: str):
    """The live feed of one of your calls: everything so far, then each new event."""
    origin = ws.headers.get("origin")
    owner = await browser._owner(ws)
    call = await phone.get_call(owner, call_id) if owner and (not origin or origin in settings.cors_origins) else None
    if not call:
        await ws.close(code=4403)
        return
    await ws.accept()
    past, q = live.subscribe(call_id)
    try:
        for e in past:
            await ws.send_json(e)
        if call.get("processed_at") and not any(e.get("type") == "processed" for e in past):
            await ws.send_json({"type": "processed"})
            return
        while True:
            e = await q.get()
            await ws.send_json(e)
            if e.get("type") == "processed":
                break
    except Exception:
        pass
    finally:
        live.unsubscribe(call_id, q)
        try:
            await ws.close()
        except Exception:
            pass


@router.websocket("/twilio/stream")
async def twilio_stream(ws: WebSocket):
    await phone.handle_stream(ws)


@router.websocket("/browser/stream")
async def browser_stream(ws: WebSocket, call: str = "", t: str = ""):
    await browser.handle_stream(ws, call, t)


@router.post("/twilio/status", include_in_schema=False)
async def twilio_status(request: Request, call: str = ""):
    form = parse_qsl((await request.body()).decode(), keep_blank_values=True)
    # Twilio signs the URL it called, i.e. the public one, not the local address behind the tunnel.
    url = settings.public_base_url + request.url.path + (f"?{request.url.query}" if request.url.query else "")
    if not twilio.valid_signature(url, form, request.headers.get("X-Twilio-Signature", "")):
        raise HTTPException(403, "Bad Twilio signature")
    await phone.handle_status(call, dict(form))
    return Response(status_code=204)
