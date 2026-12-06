"""The owner's company profile. Owner-only."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from company_profile import Profile, get_profile, save_profile
from core import db, get_current_user

router = APIRouter(prefix="/api/profile", tags=["profile"])


@router.get("", response_model=Profile, summary="Your company profile (empty fields if not set yet)")
async def read_profile(user=Depends(get_current_user)):
    return await get_profile(user["user_id"]) or Profile()


@router.put("", response_model=Profile, summary="Save your company profile")
async def write_profile(body: Profile, user=Depends(get_current_user)):
    if not body.company_name:  # spaces only count as empty: every draft, call and briefing needs the name
        raise HTTPException(status_code=422, detail=[{"loc": ["body", "company_name"], "msg": "Company name is required",
                                                      "type": "missing"}])
    saved = await save_profile(user["user_id"], body)
    from playbook.hub import ensure_hub
    await ensure_hub(user["user_id"])  # keep the "Your company" node's name and products current
    return saved


class LanguageIn(BaseModel):
    ui_language: Literal["en", "zh"]


@router.put("/language", summary="Remember the app language (English / 中文) for this owner")
async def write_language(body: LanguageIn, user=Depends(get_current_user)):
    # Just this column: works before the rest of the profile is filled in.
    await db().execute("""INSERT INTO profiles (owner_id, ui_language) VALUES ($1, $2)
                          ON CONFLICT (owner_id) DO UPDATE SET ui_language = EXCLUDED.ui_language, updated_at = now()""",
                       user["user_id"], body.ui_language)
    return {"ui_language": body.ui_language}
