"""Receiving replies.

check_inbox() lists the emails Resend received, reads each new one, works out which conversation it
belongs to, and stores only the new text (quoted history removed). It runs every POLL_SECONDS in the
background (webhooks need a public URL; local testing has none) and on demand (POST /api/outreach/check).

Matching, most reliable first:
  1. the reply+<token>@<inbound domain> address we put in Reply-To on every email we send
  2. In-Reply-To / References headers that mention one of our sent emails
  3. the sender's address = a contact we emailed (not in test mode, where replies come from the owner's inbox)
  4. the subject: "Re: <a subject we sent>"
Every Resend id is processed once (table inbox_seen), matched or not.
After a reply is stored, every function in REPLY_HANDLERS runs on it (Card 3.5 adds understanding + learning).
"""
import asyncio
import html as htmllib
import logging
import re
import uuid
from datetime import datetime
from typing import Awaitable, Callable, Optional

import httpx

from core import db
from settings import settings

logger = logging.getLogger("bridge.outreach")

RESEND_RECEIVING = "https://api.resend.com/emails/receiving"
POLL_SECONDS = 30
LIST_LIMIT = 50
TOKEN = re.compile(r"reply\+([0-9a-f]{16})@", re.I)
ADDRESS = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")

SCHEMA = """
CREATE TABLE IF NOT EXISTS inbox_seen (
    resend_id  TEXT PRIMARY KEY,
    matched    BOOLEAN NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
"""

# Called as handler(owner_id, inbound_message) after a reply is stored. Card 3.5 registers understanding.
REPLY_HANDLERS: list[Callable[[str, dict], Awaitable[None]]] = []

# Lines where quoted history starts, in the languages we write in.
QUOTE_STARTS = [
    r"^On .{4,120} wrote:\s*$", r"^El .{4,120} escribió:\s*$", r"^Le .{4,120} a écrit\s*:\s*$",
    r"^Am .{4,120} schrieb .{0,80}:\s*$", r"^Em .{4,120} escreveu:\s*$", r"^Il .{4,120} ha scritto:\s*$",
    r"^Op .{4,120} schreef .{0,80}:\s*$", r"^在.{2,120}写道[:：]\s*$", r"^.{2,80}(年|月).{0,60}(のメッセージ|書き込みました|wrote)[:：]?\s*$",
    r"^-{2,}\s*(Original Message|Mensaje original|Message d'origine|Ursprüngliche Nachricht|Mensagem original)\s*-{2,}",
    r"^_{10,}\s*$", r"^(From|De|Von|Da|发件人|差出人)\s*[:：].+$", r"^Sent from my ", r"^Enviado desde mi ",
]
QUOTE_RE = re.compile("|".join(QUOTE_STARTS), re.I)


def html_to_text(h: str) -> str:
    h = re.sub(r"(?is)<(script|style|head).*?</\1>", "", h or "")
    h = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>|</tr>", "\n", h)
    h = re.sub(r"(?is)<blockquote.*?</blockquote>", "\n", h)  # quoted replies in HTML mail
    return htmllib.unescape(re.sub(r"<[^>]+>", "", h))


def new_text(text: str) -> str:
    """Only what the person wrote now: drop quoted history and signatures' 'Sent from'."""
    out = []
    for line in (text or "").replace("\r\n", "\n").split("\n"):
        if QUOTE_RE.search(line.strip()):
            break
        if line.lstrip().startswith(">"):
            continue
        out.append(line.rstrip())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()


def _when(value) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def _base_subject(s: str) -> str:
    s = re.sub(r"^\s*((re|aw|fw|fwd|rv|res|sv|回复|答复|転送)\s*[:：]\s*)+", "", s or "", flags=re.I)
    return re.sub(r"^\[TEST → [^\]]+\]\s*", "", s).strip().lower()


async def _match(email: dict) -> Optional[dict]:
    """The outbound message this email replies to."""
    addresses = " ".join([*(email.get("to") or []), *(email.get("cc") or []), str((email.get("headers") or {}).get("to", ""))])
    m = TOKEN.search(addresses)
    if m:
        row = await db().fetchrow("SELECT * FROM messages WHERE reply_token = $1 AND direction = 'out'", m.group(1).lower())
        if row:
            return dict(row)
    headers = {k.lower(): str(v) for k, v in (email.get("headers") or {}).items()}
    refs = f"{headers.get('in-reply-to', '')} {headers.get('references', '')}"
    for pid in re.findall(r"<?([0-9a-f-]{36})(?:@[^>\s]*)?>?", refs):
        row = await db().fetchrow("SELECT * FROM messages WHERE provider_id = $1 AND direction = 'out'", pid)
        if row:
            return dict(row)
    sender = (ADDRESS.findall(email.get("from") or "") or [""])[0].lower()
    if sender and not settings.outreach_test_mode:
        row = await db().fetchrow("""SELECT * FROM messages WHERE lower(real_to_email) = $1 AND direction = 'out'
                                     AND status = 'sent' ORDER BY sent_at DESC LIMIT 1""", sender)
        if row:
            return dict(row)
    base = _base_subject(email.get("subject", ""))
    if base:
        row = await db().fetchrow("""SELECT * FROM messages WHERE direction = 'out' AND status = 'sent'
                                     AND lower(subject) = $1 ORDER BY sent_at DESC LIMIT 1""", base)
        if row:
            return dict(row)
    return None


async def ingest(email: dict) -> Optional[dict]:
    """Store one received email as a reply on its thread (once). Returns the stored message, or None."""
    rid = email["id"]
    if await db().fetchval("SELECT 1 FROM inbox_seen WHERE resend_id = $1", rid):
        return None
    original = await _match(email)
    await db().execute("INSERT INTO inbox_seen (resend_id, matched) VALUES ($1, $2) ON CONFLICT DO NOTHING",
                       rid, original is not None)
    if original is None:
        logger.info(f"inbox: no thread for {rid} from {email.get('from')!r} subject {email.get('subject')!r}")
        return None
    raw = email.get("text") or html_to_text(email.get("html") or "")
    text = new_text(raw) or raw.strip()
    msg_id = f"m_{uuid.uuid4().hex[:16]}"
    sender = (ADDRESS.findall(email.get("from") or "") or [""])[0]
    await db().execute(
        """INSERT INTO messages (id, owner_id, contact_id, direction, status, subject, body, from_email, to_email,
                                 real_to_email, provider_id, in_reply_to, sent_at)
           VALUES ($1, $2, $3, 'in', 'received', $4, $5, $6, $7, $8, $9, $10, $11)
           ON CONFLICT (provider_id) DO NOTHING""",
        msg_id, original["owner_id"], original["contact_id"], email.get("subject", ""), text, sender,
        ", ".join(email.get("to") or []), original["real_to_email"], rid, original["id"],
        _when(email.get("created_at")))
    stored = dict(await db().fetchrow("SELECT * FROM messages WHERE id = $1", msg_id))
    logger.info(f"inbox: reply {rid} -> thread of {original['id']} ({len(text)} chars)")
    for handler in REPLY_HANDLERS:
        try:
            await handler(original["owner_id"], stored)
        except Exception:
            logger.exception(f"reply handler {getattr(handler, '__name__', handler)} failed for {msg_id}")
    return stored


# ---------- Resend ----------

async def _resend_get(path: str = "", params: Optional[dict] = None) -> dict:
    settings.require("RESEND_API_KEY")
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.get(f"{settings.resend_api_base}/emails/receiving{path}", params=params,
                        headers={"Authorization": f"Bearer {settings.resend_api_key}"})
    r.raise_for_status()
    return r.json()


async def check_inbox(list_fn=None, get_fn=None) -> list[dict]:
    """Fetch and store new replies. list_fn/get_fn can be swapped for tests."""
    list_fn = list_fn or (lambda: _resend_get("", {"limit": LIST_LIMIT}))
    get_fn = get_fn or (lambda rid: _resend_get(f"/{rid}"))
    listing = await list_fn()
    items = listing.get("data", [])
    if not items:
        return []
    seen = {r["resend_id"] for r in await db().fetch("SELECT resend_id FROM inbox_seen WHERE resend_id = ANY($1::text[])",
                                                    [i["id"] for i in items])}
    stored = []
    for item in sorted((i for i in items if i["id"] not in seen), key=lambda i: i.get("created_at", "")):
        try:
            full = await get_fn(item["id"])
        except Exception as e:
            logger.warning(f"inbox: couldn't read {item['id']}: {e}")
            continue
        msg = await ingest({**item, **full})
        if msg:
            stored.append(msg)
    return stored


MAX_BACKOFF_S = 600


async def poll_forever() -> None:
    """Background loop: check every POLL_SECONDS while Resend is configured. When Resend fails it waits longer each
    time (30 s, 60 s, 2 min … up to 10 min) instead of hammering it, and says so once; it never stops."""
    failures = 0
    while True:
        await asyncio.sleep(min(POLL_SECONDS * 2 ** failures, MAX_BACKOFF_S))
        if not (settings.resend_api_key and settings.resend_inbound_domain):
            continue
        try:
            new = await check_inbox()
            if failures:
                logger.info(f"inbox: Resend answering again after {failures} failed checks")
            failures = 0
            if new:
                logger.info(f"inbox: {len(new)} new repl{'y' if len(new) == 1 else 'ies'}")
        except Exception as e:
            failures = min(failures + 1, 6)
            logger.warning(f"inbox check failed ({failures} in a row; next try in "
                           f"{min(POLL_SECONDS * 2 ** failures, MAX_BACKOFF_S)} s): {type(e).__name__}: {str(e)[:160]}")


async def simulate_reply(owner_id: str, message_id: str, text: str, sender: Optional[str] = None) -> dict:
    """Test mode only: feed a made-up reply through the same path a real one takes."""
    import guard
    if not (settings.outreach_test_mode or guard.is_guest(owner_id)):
        raise PermissionError("Simulated replies are only allowed in test mode (and in demo accounts)")
    row = await db().fetchrow("SELECT * FROM messages WHERE owner_id = $1 AND id = $2 AND direction = 'out' AND status = 'sent'",
                              owner_id, message_id)
    if not row:
        raise LookupError("Sent message not found")
    domain = settings.resend_inbound_domain or "inbound.test"
    email = {"id": f"sim_{uuid.uuid4().hex[:12]}", "from": sender or row["real_to_email"],
             "to": [f"reply+{row['reply_token']}@{domain}"], "subject": f"Re: {row['subject']}",
             "text": text, "created_at": None, "headers": {}}
    stored = await ingest(email)
    if stored is None:
        raise RuntimeError("The simulated reply wasn't matched to its thread")
    return stored
