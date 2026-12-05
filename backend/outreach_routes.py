"""Outreach routes: draft, edit, approve-and-send, and read a contact's thread. Owner-only."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from core import get_current_user
from outreach import inbox
from outreach import understand  # noqa: F401  registers reply understanding + learning on every reply
from outreach import send as outreach
from outreach.write import DraftError

router = APIRouter(prefix="/api/outreach", tags=["outreach"])


class DraftIn(BaseModel):
    contact_id: str
    regenerate: bool = False
    language: Optional[str] = Field(None, max_length=40)


class EditIn(BaseModel):
    subject: Optional[str] = Field(None, max_length=300)
    body: Optional[str] = Field(None, max_length=10_000)
    to_email: Optional[str] = Field(None, max_length=254)


def _refused(e: Exception) -> HTTPException:
    return HTTPException(status_code=409, detail=str(e))


@router.get("/status", summary="Test mode, whether the test inbox and reply address are set, and today's count")
async def get_status(user=Depends(get_current_user)):
    return await outreach.status(user["user_id"])


@router.post("/drafts", summary="Draft (or return the existing draft of) the first email to a contact")
async def make_draft(body: DraftIn, user=Depends(get_current_user)):
    try:
        return await outreach.create_draft(user["user_id"], body.contact_id, body.regenerate, body.language)
    except DraftError as e:
        raise HTTPException(status_code=404 if "not found" in str(e).lower() else 422, detail=str(e))
    except outreach.SendRefused as e:
        raise _refused(e)


@router.put("/messages/{message_id}", summary="Edit an unsent draft")
async def edit(message_id: str, body: EditIn, user=Depends(get_current_user)):
    try:
        return await outreach.edit_draft(user["user_id"], message_id, subject=body.subject, body=body.body,
                                         to_email=body.to_email)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except outreach.SendRefused as e:
        raise _refused(e)


@router.post("/messages/{message_id}/send", summary="The owner approves: send this email")
async def approve_and_send(message_id: str, user=Depends(get_current_user)):
    try:
        return await outreach.send(user["user_id"], message_id)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except outreach.SendRefused as e:
        raise _refused(e)


@router.get("/threads/{contact_id}", summary="Every email with one contact, oldest first")
async def get_thread(contact_id: str, user=Depends(get_current_user)):
    return {"messages": await outreach.thread(user["user_id"], contact_id)}


class SimulateIn(BaseModel):
    message_id: str
    text: str = Field(min_length=1, max_length=5_000)
    sender: Optional[str] = Field(None, max_length=254)


@router.post("/check", summary="Check Resend for new replies now (also runs every 30 seconds)")
async def check_now(user=Depends(get_current_user)):
    try:
        new = await inbox.check_inbox()
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Couldn't check replies: {e}")
    return {"new": [m for m in new if m["owner_id"] == user["user_id"]]}


@router.post("/dev/simulate-reply", summary="Test mode only: pretend the contact replied (same path as a real reply)")
async def simulate(body: SimulateIn, user=Depends(get_current_user)):
    try:
        return await inbox.simulate_reply(user["user_id"], body.message_id, body.text, body.sender)
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
