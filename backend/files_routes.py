import os
import uuid
from urllib.parse import quote
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Response
from core import db, get_current_user, now_iso, logger
from business import get_business
from storage import put_object, get_object, APP_NAME

router = APIRouter(prefix="/api/files", tags=["files"])
ALLOWED = {
    "pdf": "application/pdf", "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
    "webp": "image/webp", "heic": "image/heic", "txt": "text/plain",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
MAX_BYTES = 15 * 1024 * 1024
MAX_FILES = 10
UNSUPPORTED = "This file type or size isn't supported"


def public_file(f: dict) -> dict:
    return {k: f.get(k) for k in ("file_id", "business_id", "original_filename", "extension",
                                  "content_type", "size", "study_status", "created_at")}


@router.post("", status_code=201, summary="Upload one business file (PDF, image, DOCX, TXT; 15 MB max; 10 files max)")
async def upload_file(file: UploadFile = File(...), user=Depends(get_current_user)):
    business = await get_business(user)
    filename = os.path.basename(file.filename or "").strip()[:200] or "file"
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED:
        raise HTTPException(status_code=400, detail=UNSUPPORTED)
    data = await file.read(MAX_BYTES + 1)
    if not data or len(data) > MAX_BYTES:
        raise HTTPException(status_code=400, detail=UNSUPPORTED)
    count = await db.business_files.count_documents({"owner_id": user["user_id"], "is_deleted": False})
    if count >= MAX_FILES:
        raise HTTPException(status_code=400, detail="You can upload up to 10 files. Remove one to add another.")
    path = f"{APP_NAME}/uploads/{user['user_id']}/{uuid.uuid4().hex}.{ext}"
    try:
        stored = await put_object(path, data, ALLOWED[ext])
    except Exception as e:
        logger.error(f"Storage upload failed: {e}")
        raise HTTPException(status_code=502, detail="Upload failed. Please try again.")
    doc = {
        "file_id": f"file_{uuid.uuid4().hex[:12]}", "owner_id": user["user_id"],
        "business_id": business["business_id"], "original_filename": filename, "extension": ext,
        "content_type": ALLOWED[ext], "size": len(data), "storage_path": stored["path"],
        "is_deleted": False, "study_status": "not_started", "created_at": now_iso(),
    }
    await db.business_files.insert_one(dict(doc))
    return public_file(doc)


@router.get("", summary="List the owner's business files")
async def list_files(user=Depends(get_current_user)):
    files = await db.business_files.find(
        {"owner_id": user["user_id"], "is_deleted": False}, {"_id": 0}).sort("created_at", 1).to_list(20)
    return [public_file(f) for f in files]


async def _owned(file_id: str, user: dict) -> dict:
    f = await db.business_files.find_one(
        {"file_id": file_id, "owner_id": user["user_id"], "is_deleted": False}, {"_id": 0})
    if not f:
        raise HTTPException(status_code=404, detail="File not found")
    return f


@router.delete("/{file_id}", summary="Remove a business file")
async def delete_file(file_id: str, user=Depends(get_current_user)):
    await _owned(file_id, user)
    await db.business_files.update_one({"file_id": file_id, "owner_id": user["user_id"]},
                                       {"$set": {"is_deleted": True, "deleted_at": now_iso()}})
    return {"ok": True, "file_id": file_id}


@router.get("/{file_id}/download", summary="Download a business file")
async def download_file(file_id: str, user=Depends(get_current_user)):
    f = await _owned(file_id, user)
    try:
        data = await get_object(f["storage_path"])
    except Exception as e:
        logger.error(f"Storage download failed: {e}")
        raise HTTPException(status_code=502, detail="Download failed. Please try again.")
    disposition = f"attachment; filename*=UTF-8''{quote(f['original_filename'])}"
    return Response(content=data, media_type=f["content_type"], headers={"Content-Disposition": disposition})
