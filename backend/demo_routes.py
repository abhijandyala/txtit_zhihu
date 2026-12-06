"""Demo accounts: put the snapshot back (Reset demo)."""
from fastapi import APIRouter, Depends, HTTPException

import demo
from core import get_current_user

router = APIRouter(prefix="/api/demo", tags=["demo"])


@router.post("/reset", summary="Demo accounts: replace everything with the saved demo snapshot again")
async def reset(user=Depends(get_current_user)):
    if not user.get("is_demo"):
        raise HTTPException(403, "Only demo accounts can be reset.")
    if not demo.SNAPSHOT.exists():
        raise HTTPException(409, "There is no demo snapshot yet (scripts/build_demo.py makes it).")
    return await demo.load(user["user_id"])


@router.get("/limits", summary="Demo accounts: what is left of today's allowance")
async def limits(user=Depends(get_current_user)):
    import guard
    if not guard.is_guest(user["user_id"]):
        return {"limited": False}
    return {"limited": True, **await guard.remaining(user["user_id"])}
