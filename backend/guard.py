"""Safe to share: what demo (Try demo guest) accounts may do, and how much AI they may use.

Demo accounts are the per-visitor guests (user_guest_*). Our own accounts, the shared test account included, are
never limited.
  - email: always test mode + dry run (nothing ever leaves), phone calls off (browser calls and rehearsals work)
  - per account per day: LIMITS (searches, rehearsals, browser-call minutes, AI drafts)
  - all demo accounts together: an estimated OpenAI spend cap per day (DEMO_DAILY_USD, default 20)
Spend is estimated from the token counts of every AI request made for a guest (the request's owner travels with
the work in a context variable, into background tasks too) and from live-voice minutes.
"""
import contextvars
import logging
from datetime import date, datetime, timezone
from typing import Optional

from fastapi import HTTPException

from core import db
from settings import settings

logger = logging.getLogger("bridge.guard")

GUEST_PREFIX = "user_guest_"
LIMITS = {"discovery": 3, "rehearsal": 5, "browser_seconds": 15 * 60, "ai_draft": 30}
# Estimated USD per 1M tokens (input, output). Conservative: better to stop early than overspend.
PRICES = {"gpt-6.2-sol": (5.0, 20.0), "gpt-6-luna": (0.5, 2.0), "text-embedding-3-small": (0.02, 0.0)}
DEFAULT_PRICE = (5.0, 20.0)
WEB_SEARCH_USD = 0.03          # per web search request
REALTIME_USD_PER_MIN = 0.30    # per live voice session minute (a rehearsal runs two sessions)
# Live voice, from the usage OpenAI reports at the end of each response (USD per 1M tokens). Conservative.
REALTIME_PRICES = {"audio_in": 32.0, "audio_in_cached": 0.4, "audio_out": 64.0, "text_in": 4.0, "text_in_cached": 0.4,
                   "text_out": 16.0}


def realtime_cost(u: dict) -> float:
    """USD for one voice session's summed usage {audio_in, audio_in_cached, audio_out, text_in, text_in_cached, text_out}."""
    return sum(u.get(k, 0) * p for k, p in REALTIME_PRICES.items()) / 1_000_000

SCHEMA = """
CREATE TABLE IF NOT EXISTS demo_usage (
    owner_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    day      DATE NOT NULL,
    kind     TEXT NOT NULL,
    amount   DOUBLE PRECISION NOT NULL DEFAULT 0,
    PRIMARY KEY (owner_id, day, kind)
);
CREATE TABLE IF NOT EXISTS demo_spend (
    day  DATE PRIMARY KEY,
    usd  DOUBLE PRECISION NOT NULL DEFAULT 0
);
"""

# Who the current work is for (set per request; asyncio tasks copy it when they start).
current_owner: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("current_owner", default=None)

MESSAGES = {
    "discovery": "The demo allows 3 searches a day per visitor. Your matches so far are all here; come back tomorrow for more.",
    "rehearsal": "The demo allows 5 rehearsals a day per visitor. Open Calls to replay the ones you've run.",
    "browser_seconds": "The demo allows 15 minutes of browser calls a day per visitor.",
    "ai_draft": "The demo allows 30 AI drafts a day per visitor.",
    "budget": "The demo has used today's AI budget for all visitors. Everything already in your account still works; "
              "new AI actions open again tomorrow (UTC).",
    "phone": "Phone calls are off in the demo. Try “Call in browser” or “Rehearse with AI buyer” instead.",
}


class Limited(HTTPException):
    def __init__(self, kind: str):
        # English text for API users; the page shows its own translated text for X-Limit-Kind (demo.limit.<kind>)
        super().__init__(status_code=429, detail=MESSAGES[kind], headers={"X-Limit-Kind": kind})
        self.kind = kind


def is_guest(owner_id: Optional[str]) -> bool:
    return bool(owner_id) and owner_id.startswith(GUEST_PREFIX)


def _today() -> date:
    return datetime.now(timezone.utc).date()


async def used(owner_id: str, kind: str) -> float:
    return float(await db().fetchval("SELECT amount FROM demo_usage WHERE owner_id = $1 AND day = $2 AND kind = $3",
                                     owner_id, _today(), kind) or 0)


async def spent_today() -> float:
    return float(await db().fetchval("SELECT usd FROM demo_spend WHERE day = $1", _today()) or 0)


async def over_budget() -> bool:
    return await spent_today() >= settings.demo_daily_usd


async def check(owner_id: str, kind: str, amount: float = 1) -> None:
    """Raise Limited (HTTP 429, friendly text) if a demo account may not do this now."""
    if not is_guest(owner_id):
        return
    if await over_budget():
        raise Limited("budget")
    if kind in LIMITS and await used(owner_id, kind) + amount > LIMITS[kind]:
        raise Limited(kind)


async def add(owner_id: str, kind: str, amount: float = 1) -> None:
    if not is_guest(owner_id):
        return
    await db().execute(
        """INSERT INTO demo_usage (owner_id, day, kind, amount) VALUES ($1, $2, $3, $4)
           ON CONFLICT (owner_id, day, kind) DO UPDATE SET amount = demo_usage.amount + EXCLUDED.amount""",
        owner_id, _today(), kind, amount)


async def take(owner_id: str, kind: str, amount: float = 1) -> None:
    """Use part of today's allowance, or raise Limited. Checking and counting happen in ONE statement, so requests
    fired in parallel can't all pass the check before any of them is counted."""
    if not is_guest(owner_id):
        return
    if await over_budget():
        raise Limited("budget")
    limit = LIMITS.get(kind)
    if limit is None:
        await add(owner_id, kind, amount)
        return
    took = await db().fetchval(
        """INSERT INTO demo_usage (owner_id, day, kind, amount) SELECT $1, $2::date, $3, $4::float8 WHERE $4::float8 <= $5::float8
           ON CONFLICT (owner_id, day, kind) DO UPDATE SET amount = demo_usage.amount + EXCLUDED.amount
           WHERE demo_usage.amount + EXCLUDED.amount <= $5::float8
           RETURNING amount""",
        owner_id, _today(), kind, float(amount), float(limit))
    if took is None:
        raise Limited(kind)


async def give_back(owner_id: str, kind: str, amount: float = 1) -> None:
    """Undo a take() when the action couldn't start (so a failed attempt doesn't cost the visitor)."""
    if not is_guest(owner_id):
        return
    await db().execute("UPDATE demo_usage SET amount = GREATEST(0, amount - $4::float8) WHERE owner_id = $1 AND day = $2 AND kind = $3",
                       owner_id, _today(), kind, float(amount))


async def remaining(owner_id: str) -> dict:
    out = {}
    for kind, limit in LIMITS.items():
        out[kind] = {"used": await used(owner_id, kind), "limit": limit}
    return {"limits": out, "budget_left": max(0.0, settings.demo_daily_usd - await spent_today()) > 0}


# ---------- spend ----------
async def note_spend(usd: float, owner_id: Optional[str] = None) -> None:
    """Add estimated spend if the work is for a demo account."""
    owner_id = owner_id or current_owner.get()
    if not is_guest(owner_id) or usd <= 0:
        return
    try:
        await db().execute(
            """INSERT INTO demo_spend (day, usd) VALUES ($1, $2)
               ON CONFLICT (day) DO UPDATE SET usd = demo_spend.usd + EXCLUDED.usd""", _today(), usd)
    except Exception:
        logger.exception("noting demo spend failed")


def token_cost(model: str, tokens_in: int, tokens_out: int) -> float:
    p_in, p_out = PRICES.get(model, DEFAULT_PRICE)
    return (tokens_in * p_in + tokens_out * p_out) / 1_000_000


async def before_ai() -> None:
    """Called before every AI request: a demo account over today's budget stops here."""
    if is_guest(current_owner.get()) and await over_budget():
        raise Limited("budget")
