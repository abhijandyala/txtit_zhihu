import os
import uuid
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Response, Header
from core import db, get_current_user, now_iso
from business import get_business, update_business
from csv_parser import parse_contacts, SAMPLE_CSV
from jev import sort_rows, JevUnavailable
from junk_rules import is_junk

router = APIRouter(prefix="/api/contacts", tags=["contacts"])
CSV_ERROR = "We couldn't read this file. Download the sample CSV to see the format."
MAX_CSV_BYTES = 5 * 1024 * 1024
PUBLIC_FIELDS = ("contact_id", "name", "phone", "email", "type", "type_source", "auto_sorted", "notes")
FLAG_FIELDS = ("flag_id", "name", "phone", "email", "type", "auto_sorted", "notes", "junk_score")
ROW_FIELDS = ("name", "phone", "phone_e164", "email", "type", "type_source", "auto_sorted", "notes", "row_index")


def _public(c: dict) -> dict:
    return {k: c.get(k) for k in PUBLIC_FIELDS}


def _public_flag(f: dict) -> dict:
    return {k: f.get(k) for k in FLAG_FIELDS}


async def contacts_summary(owner_id: str) -> dict:
    q = {"owner_id": owner_id}
    count = await db.contacts.count_documents(q)
    preview = await db.contacts.find(q, {"_id": 0}).sort("row_index", 1).to_list(5)
    last = await db.contact_imports.find_one(q, {"_id": 0, "owner_id": 0}, sort=[("created_at", -1)])
    flagged = await db.flagged_rows.find({**q, "kept": False}, {"_id": 0}).sort("row_index", 1).to_list(500)
    return {"count": count, "preview": [_public(c) for c in preview], "last_import": last,
            "flagged": [_public_flag(f) for f in flagged]}


async def _auto_sort(rows: list, force_fail: bool):
    """Applies Jev guesses in place; returns (status, junk rows). On failure: CSV type or past_customer, nothing flagged."""
    try:
        guesses = await sort_rows(rows, force_fail=force_fail) if rows else []
        status = "ok"
    except JevUnavailable:
        guesses, status = [{"type": None, "junk": 0.0}] * len(rows), "unavailable"
    keep, junk = [], []
    for c, g in zip(rows, guesses):
        if c["type"]:
            c.update(type_source="csv", auto_sorted=False)
        elif g["type"]:
            c.update(type=g["type"], type_source="auto", auto_sorted=True)
        else:
            c.update(type="past_customer", type_source="default", auto_sorted=False)
        c["junk_score"] = round(g["junk"], 3)
        (junk if status == "ok" and is_junk(c, g["junk"]) else keep).append(c)
    return status, keep, junk


@router.get("/sample.csv", summary="Download a sample customer CSV (synthetic data)")
async def sample_csv():
    return Response(content=SAMPLE_CSV, media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="sample-customers.csv"'})


@router.post("/import", summary="Import a customer CSV (replaces any previous import). Jev auto-sorts types and flags junk")
async def import_csv(file: UploadFile = File(...), user=Depends(get_current_user),
                     x_simulate_jev_failure: str | None = Header(None, description="Test hook; honoured only when JEV_ALLOW_SIMULATED_FAILURE=true")):
    business = await get_business(user)
    filename = os.path.basename(file.filename or "customers.csv")[:200]
    if not filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail=CSV_ERROR)
    raw = await file.read(MAX_CSV_BYTES + 1)
    if len(raw) > MAX_CSV_BYTES:
        raise HTTPException(status_code=400, detail="This CSV is too big. Keep it under 5 MB.")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="replace")
    parsed = parse_contacts(text)
    if parsed is None:
        raise HTTPException(status_code=400, detail=CSV_ERROR)
    rows, skipped = parsed
    force_fail = os.environ.get("JEV_ALLOW_SIMULATED_FAILURE", "").lower() == "true" and x_simulate_jev_failure == "1"
    status, keep, junk = await _auto_sort(rows, force_fail)
    owner_id, ts = user["user_id"], now_iso()
    import_id = f"imp_{uuid.uuid4().hex[:12]}"
    base = {"owner_id": owner_id, "business_id": business["business_id"], "import_id": import_id, "created_at": ts}
    docs = [{**{k: c[k] for k in ROW_FIELDS}, **base, "contact_id": f"ct_{uuid.uuid4().hex[:12]}",
             "consent_status": "unknown"} for c in keep]
    flags = [{**{k: c[k] for k in ROW_FIELDS}, **base, "flag_id": f"flag_{uuid.uuid4().hex[:12]}",
              "junk_score": c["junk_score"], "kept": False} for c in junk]
    await db.contacts.delete_many({"owner_id": owner_id})
    await db.flagged_rows.delete_many({"owner_id": owner_id})
    if docs:
        await db.contacts.insert_many([dict(d) for d in docs])
    if flags:
        await db.flagged_rows.insert_many([dict(f) for f in flags])
    summary = {"import_id": import_id, "filename": filename, "imported": len(docs), "skipped": skipped,
               "flagged": len(flags), "auto_sorting": status,
               "auto_sorted": sum(1 for d in docs if d["auto_sorted"]), "created_at": ts}
    await db.contact_imports.insert_one({**summary, "owner_id": owner_id})
    await update_business(owner_id, {"customers_skipped": False})
    return {**summary, "preview": [_public(d) for d in docs[:5]], "flagged_rows": [_public_flag(f) for f in flags]}


@router.post("/flagged/{flag_id}/keep", summary="Keep a junk-flagged row: adds it to contacts")
async def keep_flagged(flag_id: str, user=Depends(get_current_user)):
    owner_id = user["user_id"]
    f = await db.flagged_rows.find_one_and_update({"flag_id": flag_id, "owner_id": owner_id, "kept": False},
                                                  {"$set": {"kept": True, "kept_at": now_iso()}}, projection={"_id": 0})
    if not f:
        raise HTTPException(status_code=404, detail="Row not found")
    doc = {**{k: f[k] for k in ROW_FIELDS}, "owner_id": owner_id, "business_id": f["business_id"],
           "import_id": f["import_id"], "contact_id": f"ct_{uuid.uuid4().hex[:12]}", "consent_status": "unknown",
           "kept_from_flag_id": flag_id, "created_at": now_iso()}
    await db.contacts.insert_one(dict(doc))
    await db.contact_imports.update_one({"import_id": f["import_id"], "owner_id": owner_id},
                                        {"$inc": {"imported": 1, "flagged": -1}})
    return {"contact": _public(doc), "contacts": await contacts_summary(owner_id)}


@router.get("", summary="List the owner's contacts")
async def list_contacts(user=Depends(get_current_user)):
    q = {"owner_id": user["user_id"]}
    contacts = await db.contacts.find(q, {"_id": 0}).sort("row_index", 1).to_list(500)
    return {"count": await db.contacts.count_documents(q), "contacts": [_public(c) for c in contacts]}


@router.get("/{contact_id}", summary="Get one contact")
async def get_contact(contact_id: str, user=Depends(get_current_user)):
    c = await db.contacts.find_one({"contact_id": contact_id, "owner_id": user["user_id"]}, {"_id": 0})
    if not c:
        raise HTTPException(status_code=404, detail="Contact not found")
    return _public(c)
