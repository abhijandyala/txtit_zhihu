"""Who Bridge may call, and which number actually rings.

- browser and rehearsal calls are always allowed: nobody outside is dialled.
- a phone call to a contact on the do-not-contact list (by email or by number) is never allowed.
- in test mode a phone call always rings CALL_TEST_TO (your own phone), never the contact.
- outside test mode a phone call needs the contact's consent: a reply asking for a call, a reply
  proposing a time, or a meeting with them (pending or invited). A cold contact is never phoned.
"""
import re
from dataclasses import asdict, dataclass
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


async def may_call(owner_id: str, contact_id: str, channel: Channel = "phone") -> CallDecision:
    test = settings.call_test_mode
    contact = await get_node(owner_id, contact_id)
    if not contact or contact["kind"] != "contact":
        return CallDecision(False, channel, "No such contact.", test)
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
    return CallDecision(True, channel, f"Allowed: {why}.", test, to_number=real, real_to_number=real, consent=why)
