"""Shared backend plumbing: settings from .env, the Postgres pool, time helpers and sessions."""
import os
import logging
from pathlib import Path
from datetime import datetime, timezone
from typing import Optional

import asyncpg
from dotenv import load_dotenv
from fastapi import Request, HTTPException

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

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


async def init_db() -> None:
    """Open the connection pool and make sure the tables exist."""
    global _pool
    _pool = await asyncpg.create_pool(os.environ["DATABASE_URL"], min_size=1, max_size=10)
    async with _pool.acquire() as conn:
        await conn.execute(SCHEMA)
        await conn.execute("DELETE FROM sessions WHERE expires_at < now()")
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
    return dict(row)
