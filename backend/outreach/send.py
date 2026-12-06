"""Drafts and sending. Nothing is sent without the owner's approval (POST .../send).

Before every send, all of these must hold (otherwise SendRefused, with a plain reason):
  - the message is a draft (or a failed send being retried) and has a valid recipient address
  - the address is not on the owner's do-not-contact list
  - a FIRST email (not a reply) is the only first email to this contact
  - fewer than OUTREACH_DAILY_LIMIT emails were sent in the last 24 hours
  - in test mode (the default), OUTREACH_TEST_TO is set: the email goes there instead, and the
    subject shows who it would have gone to: "[TEST → ventas@x.es] ..."
Replies come back to reply+<token>@RESEND_INBOUND_DOMAIN, so each reply can be matched to its thread.
"""
import logging
import re
import secrets
import uuid
from typing import Awaitable, Callable, Optional

import httpx

from company_profile import get_profile
from core import db
from outreach.write import draft_first_email
from settings import settings

logger = logging.getLogger("bridge.outreach")

RESEND_URL = "https://api.resend.com/emails"
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PLACEHOLDER = re.compile(r"\[confirm[^\]]*\]", re.I)  # left for the owner to fill in (follow-up drafts)
MSG_COLS = ("id, contact_id, direction, status, kind, language, subject, body, subject_en, body_en, subject_zh, "
            "body_zh, to_email, real_to_email, from_email, provider_id, in_reply_to, classification, lesson_ids, "
            "error, created_at, sent_at")

# transport(payload) -> provider id. Swappable so the rules can be tested without sending anything.
Transport = Callable[[dict], Awaitable[str]]


class SendRefused(RuntimeError):
    pass


async def dry_run_transport(payload: dict) -> str:
    """OUTREACH_DRY_RUN=true: nothing leaves the machine."""
    logger.info(f"DRY RUN: would send {payload['subject']!r} to {payload['to']}")
    return f"dry_{uuid.uuid4().hex[:12]}"


async def resend_transport(payload: dict) -> str:
    settings.require("RESEND_API_KEY")
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.post(RESEND_URL, json=payload, headers={"Authorization": f"Bearer {settings.resend_api_key}"})
    body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if r.status_code >= 300 or "id" not in body:
        raise SendRefused(f"Resend refused the email ({r.status_code}): {body.get('message') or r.text[:200]}")
    return body["id"]


def _row(r) -> Optional[dict]:
    return dict(r) if r else None


async def get_message(owner_id: str, message_id: str) -> Optional[dict]:
    return _row(await db().fetchrow(f"SELECT {MSG_COLS} FROM messages WHERE owner_id = $1 AND id = $2",
                                    owner_id, message_id))


async def thread(owner_id: str, contact_id: str) -> list[dict]:
    rows = await db().fetch(f"SELECT {MSG_COLS} FROM messages WHERE owner_id = $1 AND contact_id = $2 ORDER BY created_at",
                            owner_id, contact_id)
    return [dict(r) for r in rows]


async def is_blocked(owner_id: str, email: str) -> bool:
    return bool(await db().fetchval("SELECT 1 FROM do_not_contact WHERE owner_id = $1 AND lower(email) = lower($2)",
                                    owner_id, email.strip()))


async def block(owner_id: str, email: str, reason: str) -> None:
    await db().execute("""INSERT INTO do_not_contact (owner_id, email, reason) VALUES ($1, lower($2), $3)
                          ON CONFLICT (owner_id, email) DO NOTHING""", owner_id, email.strip(), reason)


async def _first_email_sent(owner_id: str, contact_id: str, except_id: str = "") -> bool:
    return bool(await db().fetchval(
        """SELECT 1 FROM messages WHERE owner_id = $1 AND contact_id = $2 AND direction = 'out' AND kind = 'email'
             AND in_reply_to IS NULL AND status = 'sent' AND id <> $3""", owner_id, contact_id, except_id))


async def sent_last_24h(owner_id: str) -> int:
    return await db().fetchval("""SELECT count(*) FROM messages WHERE owner_id = $1 AND direction = 'out'
                                    AND status = 'sent' AND sent_at > now() - interval '24 hours'""", owner_id)


async def create_draft(owner_id: str, contact_id: str, regenerate: bool = False, language: Optional[str] = None) -> dict:
    """The contact's unsent first-email draft (made now if there is none, or if regenerate)."""
    if await _first_email_sent(owner_id, contact_id):
        raise SendRefused("You've already emailed this contact. Reply to their answer instead.")
    existing = await db().fetchrow(
        f"""SELECT {MSG_COLS} FROM messages WHERE owner_id = $1 AND contact_id = $2 AND direction = 'out'
              AND in_reply_to IS NULL AND status IN ('draft', 'failed') ORDER BY created_at DESC LIMIT 1""",
        owner_id, contact_id)
    if existing and not regenerate:
        return dict(existing)
    d = await draft_first_email(owner_id, contact_id, language=language)
    if d["to_email"] and await is_blocked(owner_id, d["to_email"]):
        raise SendRefused(f"{d['to_email']} asked not to be contacted.")
    if existing:
        await db().execute("DELETE FROM messages WHERE id = $1", existing["id"])
    msg_id = f"m_{uuid.uuid4().hex[:16]}"
    await db().execute(
        """INSERT INTO messages (id, owner_id, contact_id, direction, status, language, subject, body, subject_en,
                                 body_en, subject_zh, body_zh, real_to_email, lesson_ids)
           VALUES ($1, $2, $3, 'out', 'draft', $4, $5, $6, $7, $8, $9, $10, $11, $12)""",
        msg_id, owner_id, contact_id, d["language"], d["subject"], d["body"], d["subject_en"], d["body_en"],
        d["subject_zh"], d["body_zh"], d["to_email"], d["lesson_ids"])
    return await get_message(owner_id, msg_id)


async def edit_draft(owner_id: str, message_id: str, *, subject: Optional[str] = None, body: Optional[str] = None,
                     to_email: Optional[str] = None) -> dict:
    m = await get_message(owner_id, message_id)
    if not m:
        raise LookupError("Message not found")
    if m["status"] not in ("draft", "failed") or m["direction"] != "out":
        raise SendRefused("Only unsent drafts can be edited")
    fields = {k: v.strip() for k, v in (("subject", subject), ("body", body), ("real_to_email", to_email)) if v is not None}
    if "real_to_email" in fields and fields["real_to_email"] and not EMAIL.match(fields["real_to_email"]):
        raise SendRefused("That email address doesn't look right")
    if fields:
        sets = ", ".join(f"{k} = ${i + 3}" for i, k in enumerate(fields))
        await db().execute(f"UPDATE messages SET {sets} WHERE owner_id = $1 AND id = $2", owner_id, message_id, *fields.values())
    return await get_message(owner_id, message_id)


async def send(owner_id: str, message_id: str, transport: Transport = resend_transport,
               attachments: Optional[list[dict]] = None) -> dict:
    """The owner approved this message: check every rule, then send it."""
    m = await get_message(owner_id, message_id)
    if not m or m["direction"] != "out":
        raise LookupError("Message not found")
    if m["status"] not in ("draft", "failed"):
        raise SendRefused("This message was already sent")
    left = PLACEHOLDER.findall(f"{m['subject']}\n{m['body']}")
    if left:  # e.g. "[confirm PSE status]" in a follow-up: the owner must fill it in first
        raise SendRefused(f"Fill in the {len(left)} placeholder{'s' if len(left) > 1 else ''} first: {', '.join(left[:3])}")
    real_to = (m["real_to_email"] or "").strip()
    if not EMAIL.match(real_to):
        raise SendRefused("This contact has no email address. Add one before sending.")
    if await is_blocked(owner_id, real_to):
        raise SendRefused(f"{real_to} asked not to be contacted.")
    if m["kind"] == "email" and m["in_reply_to"] is None and await _first_email_sent(owner_id, m["contact_id"], message_id):
        raise SendRefused("You've already sent a first email to this contact.")
    limit = settings.outreach_daily_limit
    if await sent_last_24h(owner_id) >= limit:
        raise SendRefused(f"Daily limit reached ({limit} emails in 24 hours). Try again tomorrow.")
    import guard
    demo = guard.is_guest(owner_id)  # demo accounts: always test mode + dry run, nothing leaves
    dry = demo or (settings.outreach_dry_run and transport is resend_transport)
    if dry:
        transport = dry_run_transport
    if demo:
        to, subject = "demo-inbox@example.com", f"[DEMO → {real_to}] {m['subject']}"
    elif settings.outreach_test_mode:
        if not EMAIL.match(settings.outreach_test_to) and not dry:
            raise SendRefused("Test mode is on but OUTREACH_TEST_TO isn't set in backend/.env, so nothing can be sent.")
        to, subject = settings.outreach_test_to or "dry-run@nowhere.invalid", f"[TEST → {real_to}] {m['subject']}"
    else:
        to, subject = real_to, m["subject"]

    profile = await get_profile(owner_id)
    sender = (profile.sender_name if profile and profile.sender_name else "Bridge").replace('"', "")
    from_addr = settings.email_from or "onboarding@resend.dev"
    token = secrets.token_hex(8)
    payload = {"from": f"{sender} <{from_addr}>", "to": [to], "subject": subject, "text": m["body"],
               "headers": {"X-Bridge-Message": message_id}}
    if settings.resend_inbound_domain:
        payload["reply_to"] = f"reply+{token}@{settings.resend_inbound_domain}"
    if attachments:
        payload["attachments"] = attachments

    try:
        provider_id = await transport(payload)
    except Exception as e:
        await db().execute("UPDATE messages SET status = 'failed', error = $3 WHERE owner_id = $1 AND id = $2",
                           owner_id, message_id, str(e)[:500])
        raise SendRefused(f"Sending failed: {e}") if not isinstance(e, SendRefused) else e
    await db().execute(
        """UPDATE messages SET status = 'sent', sent_at = now(), to_email = $3, from_email = $4, reply_token = $5,
                               provider_id = $6, error = NULL WHERE owner_id = $1 AND id = $2""",
        owner_id, message_id, to, from_addr, token, provider_id)
    logger.info(f"sent {message_id} to {to} (real {real_to}, test mode {settings.outreach_test_mode}) id={provider_id}")
    try:  # the lessons this email followed count as used
        from playbook.usage import record_email
        await record_email(owner_id, await get_message(owner_id, message_id))
    except Exception:
        logger.exception("recording lesson use failed")
    return {**(await get_message(owner_id, message_id)), "reply_to": payload.get("reply_to"),
            "test_mode": settings.outreach_test_mode, "dry_run": dry}


async def status(owner_id: str) -> dict:
    import guard
    demo = guard.is_guest(owner_id)  # demo accounts: always test mode + dry run
    return {"demo": demo, "test_mode": settings.outreach_test_mode or demo, "dry_run": settings.outreach_dry_run or demo,
            "test_inbox_set": bool(EMAIL.match(settings.outreach_test_to)),
            "replies_set": bool(settings.resend_inbound_domain), "sent_last_24h": await sent_last_24h(owner_id),
            "daily_limit": settings.outreach_daily_limit}


async def summary(owner_id: str) -> dict:
    """Per contact: how the conversation stands (for dots and labels in the Contacts list)."""
    rows = await db().fetch(
        """SELECT DISTINCT ON (contact_id) contact_id, direction, status, kind, classification->>'intent' AS intent, created_at
           FROM messages WHERE owner_id = $1 ORDER BY contact_id, created_at DESC""", owner_id)
    drafts = {r["contact_id"]: r["n"] for r in await db().fetch(
        "SELECT contact_id, count(*) AS n FROM messages WHERE owner_id = $1 AND status = 'draft' GROUP BY contact_id", owner_id)}
    meetings = {r["contact_id"]: r["status"] for r in await db().fetch(
        """SELECT DISTINCT ON (contact_id) contact_id, status FROM meetings WHERE owner_id = $1 AND status <> 'cancelled'
           ORDER BY contact_id, start_utc""", owner_id)}
    blocked = {r["email"] for r in await db().fetch("SELECT email FROM do_not_contact WHERE owner_id = $1", owner_id)}
    out = {}
    for r in rows:
        out[r["contact_id"]] = {"last": {"direction": r["direction"], "status": r["status"], "kind": r["kind"],
                                         "intent": r["intent"], "at": r["created_at"].isoformat()},
                                "needs_reply": r["direction"] == "in", "drafts": drafts.get(r["contact_id"], 0),
                                "meeting": meetings.get(r["contact_id"])}
    return {"contacts": out, "blocked": sorted(blocked)}
