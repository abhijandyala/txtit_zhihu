import uuid
from pymongo.errors import DuplicateKeyError
from core import db, now_iso
from catalog import DEFAULT_VOICE, DEFAULT_ASSISTANT_NAME


def _default_business(user: dict) -> dict:
    ts = now_iso()
    return {
        "business_id": f"biz_{uuid.uuid4().hex[:12]}",
        "owner_id": user["user_id"],
        "owner_email": user["email"],
        "owner_name": "",
        "business_name": "",
        "cell_phone": "",
        "cell_phone_e164": None,
        "website": "",
        "details_confirmed": False,
        "voice_preset_id": DEFAULT_VOICE,
        "assistant_name": DEFAULT_ASSISTANT_NAME,
        "plan": {"plan_id": None, "label": None, "status": "none", "stripe_session_id": None,
                 "paid_at": None, "activated_at": None},
        "onboarding_step": 1,
        "furthest_step": 1,
        "customers_skipped": False,
        "onboarding_completed_at": None,
        "welcome_email": {"status": "not_sent", "email_id": None, "error": None, "at": None},
        "created_at": ts,
        "updated_at": ts,
    }


async def get_business(user: dict) -> dict:
    b = await db.businesses.find_one({"owner_id": user["user_id"]}, {"_id": 0})
    if b:
        return b
    doc = _default_business(user)
    try:
        await db.businesses.insert_one(dict(doc))
    except DuplicateKeyError:
        return await db.businesses.find_one({"owner_id": user["user_id"]}, {"_id": 0})
    return doc


async def update_business(owner_id: str, fields: dict) -> dict:
    fields = {**fields, "updated_at": now_iso()}
    return await db.businesses.find_one_and_update(
        {"owner_id": owner_id}, {"$set": fields}, projection={"_id": 0}, return_document=True)
