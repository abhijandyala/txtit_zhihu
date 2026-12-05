import uuid
from datetime import timedelta
import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from core import db, now, get_current_user, _token_from, logger
from models import SessionIn, User

router = APIRouter(prefix="/api/auth", tags=["auth"])
EMERGENT_SESSION_URL = "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data"
SESSION_DAYS = 7


def _set_cookie(response: Response, token: str):
    response.set_cookie("session_token", token, httponly=True, secure=True, samesite="none",
                        path="/", max_age=SESSION_DAYS * 24 * 3600)


@router.post("/session", response_model=User, summary="Exchange an Emergent session_id for a session cookie")
async def create_session(body: SessionIn, response: Response):
    async with httpx.AsyncClient(timeout=15) as c:
        r = await c.get(EMERGENT_SESSION_URL, headers={"X-Session-ID": body.session_id})
    if r.status_code != 200:
        logger.warning(f"Emergent session exchange failed: {r.status_code}")
        raise HTTPException(status_code=401, detail="Sign in failed. Please try again.")
    data = r.json()
    email = data["email"].strip().lower()
    existing = await db.users.find_one({"email": email}, {"_id": 0})
    if existing:
        user_id = existing["user_id"]
        await db.users.update_one({"user_id": user_id}, {"$set": {
            "name": data.get("name") or existing.get("name", ""), "picture": data.get("picture"), "updated_at": now()}})
    else:
        user_id = f"user_{uuid.uuid4().hex[:12]}"
        await db.users.insert_one({"user_id": user_id, "email": email, "name": data.get("name", ""),
                                   "picture": data.get("picture"), "created_at": now(), "updated_at": now()})
    token = data["session_token"]
    await db.user_sessions.update_one(
        {"session_token": token},
        {"$set": {"user_id": user_id, "expires_at": now() + timedelta(days=SESSION_DAYS), "created_at": now()}},
        upsert=True,
    )
    _set_cookie(response, token)
    user = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    return User(**user)


@router.get("/me", response_model=User, summary="Current signed-in owner")
async def me(user=Depends(get_current_user)):
    return User(**user)


@router.post("/logout", summary="Sign out")
async def logout(request: Request, response: Response):
    token = _token_from(request)
    if token:
        await db.user_sessions.delete_one({"session_token": token})
    response.delete_cookie("session_token", path="/", secure=True, samesite="none", httponly=True)
    return {"ok": True}
