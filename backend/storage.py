import os
import asyncio
import requests
from core import logger

STORAGE_BASE = (os.environ.get("INTEGRATION_PROXY_URL") or "").strip() or "https://integrations.emergentagent.com"
STORAGE_URL = STORAGE_BASE.rstrip("/") + "/objstore/api/v1/storage"
EMERGENT_KEY = os.environ["EMERGENT_LLM_KEY"]
APP_NAME = "booked"
_storage_key = None


def init_storage(force: bool = False) -> str:
    global _storage_key
    if _storage_key and not force:
        return _storage_key
    resp = requests.post(f"{STORAGE_URL}/init", json={"emergent_key": EMERGENT_KEY}, timeout=30)
    resp.raise_for_status()
    _storage_key = resp.json()["storage_key"]
    return _storage_key


def _request(method: str, path: str, **kwargs):
    for attempt in (0, 1):
        key = init_storage(force=attempt == 1)
        headers = {"X-Storage-Key": key, **kwargs.pop("headers", {})}
        resp = requests.request(method, f"{STORAGE_URL}/objects/{path}", headers=headers, **kwargs)
        if resp.status_code == 404 and attempt == 0 and method == "PUT":
            logger.warning("Storage key rejected, re-initialising")
            kwargs["headers"] = {k: v for k, v in headers.items() if k != "X-Storage-Key"}
            continue
        resp.raise_for_status()
        return resp


async def put_object(path: str, data: bytes, content_type: str) -> dict:
    resp = await asyncio.to_thread(_request, "PUT", path, headers={"Content-Type": content_type}, data=data, timeout=120)
    return resp.json()


async def get_object(path: str) -> bytes:
    resp = await asyncio.to_thread(_request, "GET", path, timeout=60)
    return resp.content
