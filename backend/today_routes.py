"""Today / 今日: the owner's daily view and briefing."""
from fastapi import APIRouter, Depends, HTTPException

from core import get_current_user
from outreach.send import SendRefused
from owner import digest
from owner.today import today

router = APIRouter(prefix="/api/today", tags=["today"])


@router.get("", summary="Needs you, today's meetings, since yesterday, best next actions, and the briefing (中文 + English)")
async def get_today(refresh: bool = False, user=Depends(get_current_user)):
    if refresh:
        import guard
        await guard.take(user["user_id"], "ai_draft")
    return await today(user["user_id"], refresh)


@router.get("/email", summary="The daily briefing email: on/off, where it goes, last sent, next send")
async def email_status(user=Depends(get_current_user)):
    return await digest.status(user["user_id"])


@router.post("/email/send", summary="Send today's briefing email now (counts as today's)")
async def email_send(user=Depends(get_current_user)):
    try:
        return await digest.send_briefing(user["user_id"], "manual")
    except SendRefused as e:
        raise HTTPException(409, str(e))
