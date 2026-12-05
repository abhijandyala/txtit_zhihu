"""The owner's company profile. Owner-only."""
from fastapi import APIRouter, Depends

from company_profile import Profile, get_profile, save_profile
from core import get_current_user

router = APIRouter(prefix="/api/profile", tags=["profile"])


@router.get("", response_model=Profile, summary="Your company profile (empty fields if not set yet)")
async def read_profile(user=Depends(get_current_user)):
    return await get_profile(user["user_id"]) or Profile()


@router.put("", response_model=Profile, summary="Save your company profile")
async def write_profile(body: Profile, user=Depends(get_current_user)):
    return await save_profile(user["user_id"], body)
