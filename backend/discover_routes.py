"""Discovery routes: start a search, follow its progress, save a match into the playbook. Owner-only."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from core import get_current_user
from discover import jobs

router = APIRouter(prefix="/api/discover", tags=["discover"])


class DiscoverIn(BaseModel):
    goal: str = Field(min_length=6, max_length=300)


class SaveIn(BaseModel):
    candidate_index: int = Field(ge=0, le=50)
    contact_name: Optional[str] = Field(None, max_length=120)
    contact_role: Optional[str] = Field(None, max_length=120)


@router.post("", summary="Start a discovery (runs in the background, 1-3 minutes the first time)")
async def start(body: DiscoverIn, user=Depends(get_current_user)):
    import guard
    await guard.take(user["user_id"], "discovery")  # demo accounts: 3 searches a day (counted atomically)
    try:
        job_id = await jobs.start(user["user_id"], body.goal)
        return {"id": job_id}
    except jobs.DiscoveryError as e:
        await guard.give_back(user["user_id"], "discovery")  # it never started: don't charge the visitor
        raise HTTPException(status_code=409 if "already running" in str(e) else 422, detail=str(e))


@router.get("", summary="Your past discoveries, newest first")
async def list_discoveries(user=Depends(get_current_user)):
    return {"discoveries": await jobs.list_for(user["user_id"])}


@router.get("/{job_id}", summary="Status, progress and (when done) the ranked matches")
async def get_discovery(job_id: str, lang: str = "en", user=Depends(get_current_user)):
    job = await jobs.get(user["user_id"], job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Not found")
    if lang == "zh" and job["status"] == "done":  # Chinese for the matches, made once and saved
        from discover.translate import add_chinese
        job["result"] = await add_chinese(user["user_id"], job)
        from zh import zh_many  # people's job titles from the websites (not saved: cached per title)
        people = [x for c in (job["result"] or {}).get("candidates", []) for x in ((c.get("contacts") or {}).get("people") or [])]
        roles = await zh_many([x.get("role", "") for x in people])
        for x in people:
            if x.get("role") in roles:
                x["role_zh"] = roles[x["role"]]
    return {k: job[k] for k in ("id", "goal", "status", "progress", "result", "error", "created_at", "updated_at")}


@router.post("/{job_id}/save", summary="Save one match into the playbook as a company + contact")
async def save(job_id: str, body: SaveIn, user=Depends(get_current_user)):
    try:
        return await jobs.save_candidate(user["user_id"], job_id, body.candidate_index, body.contact_name, body.contact_role)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
