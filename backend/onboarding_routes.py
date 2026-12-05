from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from core import db, get_current_user, now_iso, logger
from models import DetailsIn, VoiceIn, ProgressIn
from validation import normalize_phone, format_phone, normalize_website, valid_assistant_name
from catalog import VOICES, VOICE_IDS, PLANS, PLAN_ORDER
from business import get_business, update_business
from files_routes import public_file
from contacts_routes import contacts_summary
from emailer import send_email, welcome_email, EmailError

router = APIRouter(prefix="/api", tags=["onboarding"])
PHONE_ERROR = "Enter a valid phone number"
WEBSITE_ERROR = "Enter a valid website, like mikesplumbing.com"


@router.get("/catalog", summary="Voice presets and plans (public)")
async def catalog():
    return {"voices": VOICES, "plans": [PLANS[p] for p in PLAN_ORDER]}


@router.get("/onboarding", summary="Everything the owner has saved so far")
async def onboarding_state(user=Depends(get_current_user)):
    business = await get_business(user)
    files = await db.business_files.find(
        {"owner_id": user["user_id"], "is_deleted": False}, {"_id": 0}).sort("created_at", 1).to_list(20)
    return {
        "user": {k: user.get(k) for k in ("user_id", "email", "name", "picture")},
        "business": business,
        "files": [public_file(f) for f in files],
        "contacts": await contacts_summary(user["user_id"]),
        "voices": VOICES,
        "plans": [PLANS[p] for p in PLAN_ORDER],
    }


@router.get("/business", summary="The owner's business record")
async def get_my_business(user=Depends(get_current_user)):
    return await get_business(user)


@router.put("/business/details", summary="Autosave (final=false) or confirm (final=true) business details")
async def save_details(body: DetailsIn, user=Depends(get_current_user)):
    business = await get_business(user)
    fields = {"owner_name": body.owner_name.strip(), "business_name": body.business_name.strip(),
              "cell_phone": body.cell_phone.strip(), "website": body.website.strip()}
    unchanged = all(business.get(k) == v for k, v in fields.items())
    fields["details_confirmed"] = bool(business.get("details_confirmed")) and unchanged
    if body.final:
        errors = {}
        if not fields["owner_name"]:
            errors["owner_name"] = "Enter your name"
        if not fields["business_name"]:
            errors["business_name"] = "Enter your business name"
        phone = normalize_phone(fields["cell_phone"])
        website = normalize_website(fields["website"])
        if not phone:
            errors["cell_phone"] = PHONE_ERROR
        if not website:
            errors["website"] = WEBSITE_ERROR
        if errors:
            raise HTTPException(status_code=422, detail={"message": "Please fix the highlighted fields", "fields": errors})
        fields.update({"cell_phone": format_phone(phone), "cell_phone_e164": phone, "website": website,
                       "details_confirmed": True})
    return await update_business(user["user_id"], fields)


@router.put("/business/voice", summary="Save assistant voice preset and name")
async def save_voice(body: VoiceIn, user=Depends(get_current_user)):
    await get_business(user)
    if body.voice_preset_id not in VOICE_IDS:
        raise HTTPException(status_code=422, detail="Pick one of the voices")
    name = body.assistant_name.strip()
    if not valid_assistant_name(name):
        raise HTTPException(status_code=422, detail="Use letters only for the name, like Ava")
    return await update_business(user["user_id"], {"voice_preset_id": body.voice_preset_id, "assistant_name": name})


@router.put("/business/progress", summary="Remember which step the owner is on")
async def save_progress(body: ProgressIn, user=Depends(get_current_user)):
    business = await get_business(user)
    fields = {"onboarding_step": body.step, "furthest_step": max(business.get("furthest_step", 1), body.step)}
    if body.customers_skipped is not None:
        fields["customers_skipped"] = body.customers_skipped
    return await update_business(user["user_id"], fields)


async def _send_welcome(owner_id: str, to: str, owner_name: str, business_name: str, assistant_name: str):
    subject, html = welcome_email(owner_name, business_name, assistant_name)
    try:
        email_id = await send_email(to=to, subject=subject, html=html)
        result = {"status": "sent", "email_id": email_id, "error": None, "at": now_iso()}
        logger.info(f"Welcome email sent to owner {owner_id} ({email_id})")
    except (EmailError, ValueError) as e:
        result = {"status": "failed", "email_id": None, "error": str(e)[:300], "at": now_iso()}
        logger.error(f"Welcome email failed for owner {owner_id}: {e}")
    await update_business(owner_id, {"welcome_email": result})


@router.post("/onboarding/complete", summary="Finish onboarding and send the welcome email")
async def complete(background: BackgroundTasks, user=Depends(get_current_user)):
    business = await get_business(user)
    if not business.get("details_confirmed"):
        raise HTTPException(status_code=400, detail="Please finish your business details first")
    if business["plan"]["status"] not in ("paid", "active"):
        raise HTTPException(status_code=400, detail="Please pick a plan first")
    fields = {"onboarding_step": 5, "furthest_step": 5}
    if not business.get("onboarding_completed_at"):
        fields["onboarding_completed_at"] = now_iso()
    if business["welcome_email"]["status"] != "sent":
        fields["welcome_email"] = {**business["welcome_email"], "status": "sending"}
        background.add_task(_send_welcome, user["user_id"], user["email"], business["owner_name"],
                            business["business_name"], business["assistant_name"])
    return await update_business(user["user_id"], fields)
