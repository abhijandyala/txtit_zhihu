"""Who Bridge may call, and which number actually rings.

- browser and rehearsal calls are always allowed: nobody outside is dialled.
- a phone call to a contact on the do-not-contact list (by email or by number) is never allowed.
- in test mode a phone call always rings CALL_TEST_TO (your own phone), never the contact.
- outside test mode a phone call needs the contact's consent: a reply asking for a call, a reply
  proposing a time, or a meeting with them (pending or invited). A cold contact is never phoned.
- outside test mode a phone call is only placed on their weekdays, 09:00-18:00 their time; otherwise it is refused
  with the next good time.
- demo accounts never place phone calls.
"""
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from typing import Literal, Optional

from core import db
from outreach.send import is_blocked
from playbook.store import get_node
from settings import settings

Channel = Literal["phone", "browser", "rehearsal"]
E164 = re.compile(r"^\+[1-9]\d{7,14}$")
CONSENT_INTENTS = ("wants_call", "proposes_time")


@dataclass
class CallDecision:
    allowed: bool
    channel: str
    reason: str
    test_mode: bool
    to_number: str = ""       # what actually rings (your phone in test mode)
    real_to_number: str = ""  # the contact's number
    consent: Optional[str] = None
    next_ok_utc: Optional[str] = None  # live calls outside their hours: the next good time

    def dict(self) -> dict:
        return asdict(self)


def phone_key(number: str) -> str:
    """How a phone number is stored on the do-not-contact list (beside email addresses)."""
    return "tel:" + re.sub(r"[^\d+]", "", number)


async def consent(owner_id: str, contact_id: str) -> Optional[str]:
    """Why this contact has agreed to a call, or None."""
    meeting = await db().fetchval(
        """SELECT status FROM meetings WHERE owner_id = $1 AND contact_id = $2 AND status IN ('pending', 'invited')
           ORDER BY created_at DESC LIMIT 1""", owner_id, contact_id)
    if meeting:
        return f"a meeting is {'booked' if meeting == 'invited' else 'agreed'}"
    intent = await db().fetchval(
        """SELECT classification->>'intent' FROM messages
           WHERE owner_id = $1 AND contact_id = $2 AND direction = 'in' AND classification->>'intent' = ANY($3::text[])
           ORDER BY created_at DESC LIMIT 1""", owner_id, contact_id, list(CONSENT_INTENTS))
    if intent:
        return "they asked for a call" if intent == "wants_call" else "they proposed a time"
    return None


async def blocked(owner_id: str, contact: dict) -> bool:
    d = contact.get("data") or {}
    if d.get("email") and await is_blocked(owner_id, d["email"]):
        return True
    if d.get("phone") and await is_blocked(owner_id, phone_key(d["phone"])):
        return True
    # anyone they wrote "stop" from is blocked, even if the contact's own address differs
    return bool(await db().fetchval(
        """SELECT 1 FROM messages m JOIN do_not_contact d ON d.owner_id = m.owner_id AND lower(d.email) = lower(m.from_email)
           WHERE m.owner_id = $1 AND m.contact_id = $2 AND m.direction = 'in' LIMIT 1""", owner_id, contact["id"]))


async def may_call(owner_id: str, contact_id: str, channel: Channel = "phone", now: Optional[datetime] = None) -> CallDecision:
    test = settings.call_test_mode
    contact = await get_node(owner_id, contact_id)
    if not contact or contact["kind"] != "contact":
        return CallDecision(False, channel, "No such contact.", test)
    import guard
    if channel == "phone" and guard.is_guest(owner_id):
        return CallDecision(False, channel, guard.MESSAGES["phone"], test)
    if channel in ("browser", "rehearsal"):
        what = "a browser call (you talk to the agent here)" if channel == "browser" else "a rehearsal with an AI buyer"
        return CallDecision(True, channel, f"Always allowed: {what}; nobody outside is dialled.", test)
    if channel != "phone":
        return CallDecision(False, channel, f"Unknown channel {channel!r}.", test)

    real = (contact.get("data") or {}).get("phone", "").strip()
    if await blocked(owner_id, contact):
        return CallDecision(False, channel, "They're on your do-not-contact list. Bridge never calls them.", test,
                            real_to_number=real)
    why = await consent(owner_id, contact_id)
    if test:
        mine = settings.call_test_to
        if not E164.match(mine):
            return CallDecision(False, channel, "Test mode: put your own phone (e.g. +1415…) in backend/.env as "
                                "CALL_TEST_TO. Test calls only ring you.", test, real_to_number=real, consent=why)
        return CallDecision(True, channel, f"Test mode: rings your phone {mine}, not {real or 'the contact'}.", test,
                            to_number=mine, real_to_number=real, consent=why)
    if not why:
        return CallDecision(False, channel, "They haven't agreed to a call yet. Bridge only phones people who asked "
                            "for a call, proposed a time or have a meeting. Email them first.", test, real_to_number=real)
    if not E164.match(real):
        return CallDecision(False, channel, f"No usable phone number for them ({real or 'none'}).", test,
                            real_to_number=real, consent=why)
    hours = await _their_hours(owner_id, contact_id, now)
    if not hours["ok"]:
        return CallDecision(False, channel, f"It's {hours['now']} for them. Bridge only phones buyers on their weekdays "
                            f"{CALL_START}-{CALL_END} their time. Next good time: {hours['next']} "
                            f"({hours['next_ours']} your time).", test, real_to_number=real, consent=why,
                            next_ok_utc=hours["next_utc"])
    return CallDecision(True, channel, f"Allowed: {why}.", test, to_number=real, real_to_number=real, consent=why)


# ---------- the contact's working hours (live calls only; test calls to your own phone are exempt) ----------
CALL_START, CALL_END = "09:00", "18:00"


async def _their_hours(owner_id: str, contact_id: str, now: Optional[datetime] = None) -> dict:
    from calls.brain import _people
    from company_profile import get_profile
    from outreach.countries import country_info
    from outreach.schedule import fmt
    p = await _people(owner_id, contact_id)
    info = country_info(p["country"]["title"] if p["country"] else None)
    tz = ZoneInfo(info.timezone)
    profile = await get_profile(owner_id)
    otz = ZoneInfo(profile.timezone if profile else "Asia/Shanghai")
    now = (now or datetime.now(timezone.utc)).astimezone(tz)

    def good(t: datetime) -> bool:
        return t.weekday() not in info.weekend and CALL_START <= t.strftime("%H:%M") < CALL_END

    if good(now):
        return {"ok": True}
    t = now.replace(second=0, microsecond=0)
    t += timedelta(minutes=(30 - t.minute % 30) % 30)
    for _ in range(8 * 48):
        if good(t):
            break
        t += timedelta(minutes=30)
    return {"ok": False, "now": fmt(now, "en"), "next": fmt(t, "en"), "next_ours": fmt(t.astimezone(otz), "en"),
            "next_utc": t.astimezone(timezone.utc).isoformat()}
