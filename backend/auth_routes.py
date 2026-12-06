import re
import uuid
import secrets
from datetime import timedelta

import bcrypt
from fastapi import APIRouter, Depends, HTTPException, Request, Response

from core import db, now, get_current_user, _token_from
from settings import settings
from models import User, RegisterIn, LoginIn
from company_profile import ensure_demo_profile

router = APIRouter(prefix="/api/auth", tags=["auth"])

SESSION_DAYS = 7
DEMO_EMAIL = "demo@bridge.local"
DEMO_NAME = "Demo Owner"
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _cookie_secure() -> bool:
    # Off on http://localhost, on in production (HTTPS). Set COOKIE_SECURE=true in the server's .env.
    return settings.cookie_secure


def _set_cookie(response: Response, token: str):
    secure = _cookie_secure()
    response.set_cookie(
        "session_token", token, httponly=True, secure=secure,
        samesite="none" if secure else "lax", path="/", max_age=SESSION_DAYS * 24 * 3600,
    )


def _clear_cookie(response: Response):
    secure = _cookie_secure()
    response.delete_cookie("session_token", path="/", secure=secure, httponly=True,
                           samesite="none" if secure else "lax")


def _hash(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def _check(password: str, hashed: str | None) -> bool:
    if not hashed:
        return False
    try:
        return bcrypt.checkpw(password.encode(), hashed.encode())
    except ValueError:
        return False


async def _start_session(response: Response, user_id: str) -> User:
    token = secrets.token_urlsafe(32)
    await db().execute(
        "INSERT INTO sessions (session_token, user_id, expires_at) VALUES ($1, $2, $3)",
        token, user_id, now() + timedelta(days=SESSION_DAYS),
    )
    _set_cookie(response, token)
    row = await db().fetchrow(
        "SELECT user_id, email, name, picture, is_demo FROM users WHERE user_id = $1", user_id)
    return User(**dict(row))


@router.post("/demo", response_model=User, summary="Try demo: a fresh demo account for this visitor, loaded from the snapshot")
async def demo(response: Response, shared: bool = False):
    """Each visitor gets their own guest account (deleted after 24 hours), filled in about 2 seconds from the saved
    snapshot. shared=true signs in to the one shared demo account instead (our own test scripts use it)."""
    if shared and not settings.allow_shared_demo:
        shared = False  # the public server only hands out separate guest accounts
    if not shared:
        import demo as demo_snapshot
        if demo_snapshot.SNAPSHOT.exists():
            return await _start_session(response, await demo_snapshot.new_guest())
    row = await db().fetchrow(
        """INSERT INTO users (user_id, email, name, is_demo) VALUES ($1, $2, $3, TRUE)
           ON CONFLICT (email) DO UPDATE SET updated_at = now()
           RETURNING user_id""",
        "user_demo", DEMO_EMAIL, DEMO_NAME,
    )
    await ensure_demo_profile(row["user_id"])
    return await _start_session(response, row["user_id"])


@router.post("/register", response_model=User, summary="Create an account with email + password")
async def register(body: RegisterIn, response: Response):
    email = body.email.strip().lower()
    if not _EMAIL.match(email):
        raise HTTPException(status_code=422, detail="Enter a valid email address")
    if email == DEMO_EMAIL:
        raise HTTPException(status_code=409, detail="That email is reserved")
    user_id = f"user_{uuid.uuid4().hex[:12]}"
    created = await db().fetchrow(
        """INSERT INTO users (user_id, email, name, password_hash) VALUES ($1, $2, $3, $4)
           ON CONFLICT (email) DO NOTHING RETURNING user_id""",
        user_id, email, body.name.strip(), _hash(body.password),
    )
    if not created:
        raise HTTPException(status_code=409, detail="An account with that email already exists")
    return await _start_session(response, user_id)


@router.post("/login", response_model=User, summary="Sign in with email + password")
async def login(body: LoginIn, response: Response):
    row = await db().fetchrow(
        "SELECT user_id, password_hash FROM users WHERE email = $1", body.email.strip().lower())
    if not row or not _check(body.password, row["password_hash"]):
        raise HTTPException(status_code=401, detail="Wrong email or password")
    return await _start_session(response, row["user_id"])


@router.get("/me", response_model=User, summary="Current signed-in owner")
async def me(user=Depends(get_current_user)):
    return User(**user)


@router.post("/logout", summary="Sign out")
async def logout(request: Request, response: Response):
    token = _token_from(request)
    if token:
        await db().execute("DELETE FROM sessions WHERE session_token = $1", token)
    _clear_cookie(response)
    return {"ok": True}
