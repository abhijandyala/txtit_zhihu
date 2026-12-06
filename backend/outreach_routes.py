"""Outreach routes: draft, edit, approve-and-send, and read a contact's thread. Owner-only."""
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from core import get_current_user
from outreach import inbox
from outreach import schedule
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


@router.get("/summary", summary="Per contact: where each conversation stands")
async def get_summary(user=Depends(get_current_user)):
    return await outreach.summary(user["user_id"])


@router.post("/drafts", summary="Draft (or return the existing draft of) the first email to a contact")
async def make_draft(body: DraftIn, user=Depends(get_current_user)):
    import guard
    await guard.take(user["user_id"], "ai_draft")  # demo accounts: 30 AI drafts a day
    try:
        return await outreach.create_draft(user["user_id"], body.contact_id, body.regenerate, body.language)
    except DraftError as e:
        raise HTTPException(status_code=404 if "not found" in str(e).lower() else 422, detail=str(e))
    except outreach.SendRefused as e:
        await guard.give_back(user["user_id"], "ai_draft")  # refused before any AI work: no cost to the visitor
        raise _refused(e)
    except Exception:  # the AI was down or the draft failed: this attempt doesn't count against the demo allowance
        await guard.give_back(user["user_id"], "ai_draft")
        raise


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
    from playbook import store
    node = await store.get_node(user["user_id"], contact_id)
    if not node:
        raise HTTPException(status_code=404, detail="No such contact")  # same answer whether it exists for someone else or not
    reason = await outreach.block_reason(user["user_id"], node)
    return {"messages": await outreach.thread(user["user_id"], contact_id), "blocked": reason is not None,
            "blocked_reason": reason, "blocked_by_owner": reason == "Blocked by the owner"}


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


class BookIn(BaseModel):
    contact_id: str
    start_utc: datetime
    minutes: int = Field(30, ge=15, le=120)


@router.post("/contacts/{contact_id}/block", summary="The owner puts a contact on the do-not-contact list")
async def block_contact(contact_id: str, user=Depends(get_current_user)):
    r = await outreach.block_contact(user["user_id"], contact_id)
    if r is None:
        raise HTTPException(status_code=404, detail="Contact not found")
    return r


@router.delete("/contacts/{contact_id}/block", summary="Take a contact off the do-not-contact list")
async def unblock_contact(contact_id: str, user=Depends(get_current_user)):
    r = await outreach.unblock_contact(user["user_id"], contact_id)
    if r is None:
        raise HTTPException(status_code=404, detail="Contact not found")
    return r


@router.get("/slots", summary="The next call times that work in both time zones (and the lessons applied)")
async def slots(contact_id: str, user=Depends(get_current_user)):
    try:
        return await schedule.propose_slots(user["user_id"], contact_id)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/meetings", summary="Book a call: a pending meeting + an unsent invite (sent on confirm)")
async def book_meeting(body: BookIn, user=Depends(get_current_user)):
    if body.start_utc.tzinfo is None:
        raise HTTPException(status_code=422, detail="start_utc needs a time zone (e.g. 2026-12-08T09:00:00Z)")
    try:
        return await schedule.book(user["user_id"], body.contact_id, body.start_utc, body.minutes)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except outreach.SendRefused as e:
        raise _refused(e)


@router.get("/meetings", summary="Meetings with one contact")
async def list_meetings(contact_id: str, user=Depends(get_current_user)):
    return {"meetings": await schedule.meetings_for(user["user_id"], contact_id)}


@router.post("/meetings/{meeting_id}/confirm", summary="The owner approves: send the calendar invite")
async def confirm_meeting(meeting_id: str, user=Depends(get_current_user)):
    try:
        m = await schedule.confirm(user["user_id"], meeting_id)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except outreach.SendRefused as e:
        raise _refused(e)
    m.pop("ics", None)
    return m
