"""Twilio Voice over plain REST (no SDK): place a call, hang it up, build the TwiML, check webhook signatures.

The call's TwiML connects the phone audio to our WebSocket:
  <Connect><Stream url="wss://PUBLIC_BASE_URL/api/calls/twilio/stream">
     <Parameter name="call" value="<call id>"/><Parameter name="t" value="<per-call token>"/>
  </Stream></Connect>
(Twilio stream URLs can't carry a query string, so the call id and token travel as custom parameters
and arrive in the stream's "start" message.)
"""
import base64
import hashlib
import hmac
from urllib.parse import urlencode
from typing import Iterable
from xml.sax.saxutils import quoteattr

import httpx

from settings import settings

API = "https://api.twilio.com/2010-04-01/Accounts/{sid}"


class TwilioError(RuntimeError):
    pass


def _auth() -> tuple[str, str]:
    settings.require("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_PHONE_NUMBER")
    return settings.twilio_account_sid, settings.twilio_auth_token


def stream_twiml(ws_url: str, params: dict[str, str]) -> str:
    inner = "".join(f"<Parameter name={quoteattr(k)} value={quoteattr(v)}/>" for k, v in params.items())
    return f'<?xml version="1.0" encoding="UTF-8"?><Response><Connect><Stream url={quoteattr(ws_url)}>{inner}</Stream></Connect></Response>'


async def place_call(to: str, twiml: str, status_url: str, time_limit_s: int) -> str:
    """Starts the call; returns Twilio's call SID."""
    sid, token = _auth()
    data: list[tuple[str, str]] = [
        ("To", to), ("From", settings.twilio_phone_number), ("Twiml", twiml),
        ("StatusCallback", status_url), ("StatusCallbackMethod", "POST"),
        ("Timeout", "30"), ("TimeLimit", str(time_limit_s)),
    ] + [("StatusCallbackEvent", e) for e in ("initiated", "ringing", "answered", "completed")]
    try:
        async with httpx.AsyncClient(timeout=20) as c:
            # encoded by hand: the form repeats StatusCallbackEvent, and this httpx can't send a list of pairs as data=
            r = await c.post(f"{settings.twilio_api_base}/2010-04-01/Accounts/{sid}/Calls.json", content=urlencode(data),
                             headers={"Content-Type": "application/x-www-form-urlencoded"}, auth=(sid, token))
    except httpx.HTTPError as e:  # Twilio down or unreachable: a clear failure, never an unhandled error
        raise TwilioError(f"Twilio couldn't be reached ({type(e).__name__}). Try again in a few minutes.") from e
    if r.status_code >= 300:
        try:
            msg = r.json().get("message", r.text)
        except ValueError:
            msg = r.text
        raise TwilioError(f"Twilio refused the call ({r.status_code}): {msg}"[:400])
    return r.json()["sid"]


async def hang_up(call_sid: str) -> None:
    sid, token = _auth()
    async with httpx.AsyncClient(timeout=15) as c:
        await c.post(f"{settings.twilio_api_base}/2010-04-01/Accounts/{sid}/Calls/{call_sid}.json", data={"Status": "completed"}, auth=(sid, token))


def signature(url: str, params: Iterable[tuple[str, str]], auth_token: str) -> str:
    """Twilio's X-Twilio-Signature: base64(HMAC-SHA1(auth token, full URL + every POST key+value, sorted by key))."""
    payload = url + "".join(k + v for k, v in sorted(params, key=lambda kv: (kv[0], kv[1])))
    return base64.b64encode(hmac.new(auth_token.encode(), payload.encode(), hashlib.sha1).digest()).decode()


def valid_signature(url: str, params: Iterable[tuple[str, str]], given: str) -> bool:
    if not given or not settings.twilio_auth_token:
        return False
    return hmac.compare_digest(signature(url, list(params), settings.twilio_auth_token), given)
