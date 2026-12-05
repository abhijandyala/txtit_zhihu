from fastapi import APIRouter, Depends, Request, Response

from core import db, get_current_user, _token_from
from models import User

router = APIRouter(prefix="/api/auth", tags=["auth"])

# Sign-in routes (Try demo, email + password) arrive in Card 0.4; Zhihu login in Phase 6.


def _clear_cookie(response: Response):
    response.delete_cookie("session_token", path="/")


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
