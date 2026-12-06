"""Shared backend plumbing: the Postgres pool, time helpers and sessions."""
import json
import logging
from datetime import datetime, timezone
from typing import Optional

import asyncpg
from fastapi import Request, HTTPException
from pgvector.asyncpg import register_vector

from settings import settings
from playbook.schema import SCHEMA as PLAYBOOK_SCHEMA

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("bridge")

# Tables are created on startup. Later phases add their own (contacts, calls, playbook nodes/links).
SCHEMA = """
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS users (
    user_id       TEXT PRIMARY KEY,
    email         TEXT UNIQUE NOT NULL,
    name          TEXT NOT NULL DEFAULT '',
    picture       TEXT,
    password_hash TEXT,
    is_demo       BOOLEAN NOT NULL DEFAULT FALSE,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS sessions (
    session_token TEXT PRIMARY KEY,
    user_id       TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    expires_at    TIMESTAMPTZ NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS sessions_user_id_idx ON sessions(user_id);
"""

_pool: Optional[asyncpg.Pool] = None


SLOW_QUERY_S = 0.2


def _log_slow(record) -> None:
    """Every query over 200 ms is logged (with its time), so a missing index shows up in the logs."""
    if record.elapsed and record.elapsed > SLOW_QUERY_S:
        logging.getLogger("bridge.db").warning(f"slow query {record.elapsed * 1000:.0f} ms: {' '.join(record.query.split())[:220]}")


async def _setup_connection(conn: asyncpg.Connection) -> None:
    # Vectors (pgvector) and JSON columns come back as Python lists and dicts.
    await register_vector(conn)
    await conn.set_type_codec("jsonb", encoder=json.dumps, decoder=json.loads, schema="pg_catalog")
    conn.add_query_logger(_log_slow)


async def init_db() -> None:
    """Open the connection pool and make sure the tables exist."""
    global _pool
    settings.check_startup()
    # The vector extension must exist before pooled connections register its type.
    first = await asyncpg.connect(settings.database_url)
    try:
        await first.execute("CREATE EXTENSION IF NOT EXISTS vector")
    finally:
        await first.close()
    _pool = await asyncpg.create_pool(settings.database_url, min_size=1, max_size=10, init=_setup_connection)
    async with _pool.acquire() as conn:
        await conn.execute(SCHEMA)
        await conn.execute(PLAYBOOK_SCHEMA)
        # imported here: these modules use core themselves
        from zhihu import SCHEMA as ZHIHU_SCHEMA
        from company_profile import SCHEMA as PROFILE_SCHEMA
        from research import SCHEMA as RESEARCH_SCHEMA
        from discover.jobs import SCHEMA as DISCOVER_SCHEMA, mark_interrupted
        from outreach.schema import SCHEMA as OUTREACH_SCHEMA
        from outreach.inbox import SCHEMA as INBOX_SCHEMA
        from outreach.schedule import SCHEMA as MEETINGS_SCHEMA
        from calls.schema import SCHEMA as CALLS_SCHEMA
        from owner.today import SCHEMA as OWNER_SCHEMA
        from owner.digest import SCHEMA as DIGEST_SCHEMA
        from playbook.usage import SCHEMA as USAGE_SCHEMA
        from guard import SCHEMA as GUARD_SCHEMA
        await conn.execute(ZHIHU_SCHEMA)
        await conn.execute(PROFILE_SCHEMA)
        await conn.execute(RESEARCH_SCHEMA)
        await conn.execute(DISCOVER_SCHEMA)
        await conn.execute(OUTREACH_SCHEMA)
        await conn.execute(INBOX_SCHEMA)
        await conn.execute(MEETINGS_SCHEMA)
        await conn.execute(CALLS_SCHEMA)
        await conn.execute(OWNER_SCHEMA)
        await conn.execute(DIGEST_SCHEMA)
        await conn.execute(USAGE_SCHEMA)
        await conn.execute(GUARD_SCHEMA)
        await conn.execute("DELETE FROM sessions WHERE expires_at < now()")
    await mark_interrupted()
    logger.info("Database ready")


async def close_db() -> None:
    if _pool is not None:
        await _pool.close()


def db() -> asyncpg.Pool:
    if _pool is None:
        raise RuntimeError("Database not initialised")
    return _pool


def now() -> datetime:
    return datetime.now(timezone.utc)


def now_iso() -> str:
    return now().isoformat()


def _token_from(request: Request) -> Optional[str]:
    token = request.cookies.get("session_token")
    if token:
        return token
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth[7:].strip() or None
    return None


async def get_current_user(request: Request) -> dict:
    token = _token_from(request)
    if not token:
        raise HTTPException(status_code=401, detail="Please sign in")
    row = await db().fetchrow(
        """SELECT u.user_id, u.email, u.name, u.picture, u.is_demo
           FROM sessions s JOIN users u ON u.user_id = s.user_id
           WHERE s.session_token = $1 AND s.expires_at > now()""",
        token,
    )
    if not row:
        raise HTTPException(status_code=401, detail="Please sign in")
    from guard import current_owner
    current_owner.set(row["user_id"])  # demo spend + limits follow this request's work, background tasks included
    return dict(row)
