"""Client for the Zhihu Open Platform (developer.zhihu.com).

- search(query):  Zhihu posts and answers (title, snippet, link, likes). Daily quota 5,000.
- zhida(question): Zhihu's own answer engine (直答). Daily quota only 100, so every answer is cached.

Every call needs the Access Secret as a Bearer token and the current Unix time in seconds.
Results are cached in Postgres (table zhihu_cache) for CACHE_DAYS: the data is public, so the
cache is shared by all owners.
"""
import asyncio
import hashlib
import json
import logging
import re
import time
from typing import Optional

import httpx

from core import db
from settings import settings

logger = logging.getLogger("bridge.zhihu")

BASE = "https://developer.zhihu.com"
CACHE_DAYS = 7
ZHIDA_MODEL = "zhida-fast-1p5"
TIMEOUT_S = 90
RETRY_WAITS = (2, 5, 10)  # seconds to wait after a "rate limit exceeded" before trying again

# Zhihu rate-limits bursts (Zhida rejected 4 parallel calls), so calls go one at a time.
_one_at_a_time = asyncio.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS zhihu_cache (
    key        TEXT PRIMARY KEY,
    kind       TEXT NOT NULL,
    request    TEXT NOT NULL,
    response   JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
"""


class ZhihuError(RuntimeError):
    pass


async def _send(method: str, path: str, **kwargs) -> httpx.Response:
    """One Zhihu request, serialized, retried on rate limits (HTTP 429 or code 30001)."""
    async with _one_at_a_time:
        for attempt, wait in enumerate((0, *RETRY_WAITS)):
            if wait:
                logger.info(f"zhihu rate limited; retry {attempt} in {wait}s")
                await asyncio.sleep(wait)
            async with httpx.AsyncClient(timeout=TIMEOUT_S) as c:
                r = await c.request(method, f"{BASE}{path}", headers=_headers(), **kwargs)
            limited = r.status_code == 429 or (
                r.headers.get("content-type", "").startswith("application/json") and r.json().get("Code") == 30001)
            if not limited:
                return r
        return r


def _headers() -> dict:
    settings.require("ZHIHU_ACCESS_SECRET")
    return {
        "Authorization": f"Bearer {settings.zhihu_access_secret}",
        "X-Request-Timestamp": str(int(time.time())),
        "Content-Type": "application/json",
    }


def _key(kind: str, request: str) -> str:
    return f"{kind}:{hashlib.sha256(request.encode()).hexdigest()[:32]}"


async def _cached(kind: str, request: str):
    return await db().fetchval(
        f"SELECT response FROM zhihu_cache WHERE key = $1 AND created_at > now() - interval '{CACHE_DAYS} days'",
        _key(kind, request))


async def _store(kind: str, request: str, response) -> None:
    await db().execute(
        """INSERT INTO zhihu_cache (key, kind, request, response) VALUES ($1, $2, $3, $4)
           ON CONFLICT (key) DO UPDATE SET response = EXCLUDED.response, created_at = now()""",
        _key(kind, request), kind, request, response)


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"</?em>", "", text or "")).strip()


async def search(query: str, count: int = 8) -> list[dict]:
    """Zhihu posts for a query: [{title, snippet, url, votes, comments, author, type}]."""
    return await _content_search("search", "/api/v1/content/zhihu_search", query, count, max_count=10)


async def global_search(query: str, count: int = 10) -> list[dict]:
    """The whole web through Zhihu's search (news, market reports, company sites), same shape as search()."""
    return await _content_search("global_search", "/api/v1/content/global_search", query, count, max_count=20)


async def _content_search(kind: str, path: str, query: str, count: int, max_count: int) -> list[dict]:
    count = max(1, min(count, max_count))
    request = json.dumps({"q": query, "n": count}, ensure_ascii=False)
    hit = await _cached(kind, request)
    if hit is not None:
        return hit
    started = time.monotonic()
    r = await _send("GET", path, params={"Query": query, "Count": count})
    body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if r.status_code != 200 or body.get("Code") != 0:
        raise ZhihuError(f"Zhihu {kind} failed ({r.status_code}, code {body.get('Code')}): {body.get('Message')}")
    items = [{
        "title": _clean(it.get("Title", "")).removesuffix(" - 知乎"),
        "snippet": _clean(it.get("ContentText", ""))[:600],
        "url": it.get("Url", ""),  # Zhihu's own utm parameters are kept on purpose: they attribute traffic to the open platform
        "votes": it.get("VoteUpCount", 0),
        "comments": it.get("CommentCount", 0),
        "author": it.get("AuthorName", ""),
        "type": it.get("ContentType", ""),
    } for it in body.get("Data", {}).get("Items", []) if it.get("Url")]
    logger.info(f"zhihu.{kind} '{query}' -> {len(items)} items, {int((time.monotonic() - started) * 1000)}ms")
    await _store(kind, request, items)
    return items


async def zhida(question: str, model: str = ZHIDA_MODEL) -> str:
    """Zhihu Zhida's answer to a question (Chinese text)."""
    request = json.dumps({"q": question, "m": model}, ensure_ascii=False)
    hit = await _cached("zhida", request)
    if hit is not None:
        return hit["answer"]
    started = time.monotonic()
    r = await _send("POST", "/v1/chat/completions",
                    json={"model": model, "messages": [{"role": "user", "content": question}], "stream": False})
    if r.status_code != 200:
        raise ZhihuError(f"Zhida failed ({r.status_code}): {r.text[:200]}")
    answer = r.json()["choices"][0]["message"].get("content", "").strip()
    logger.info(f"zhihu.zhida {len(answer)} chars, {int((time.monotonic() - started) * 1000)}ms")
    await _store("zhida", request, {"answer": answer})
    return answer


async def quota() -> Optional[list[dict]]:
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.get(f"{BASE}/api/v1/quota", headers=_headers())
    return r.json().get("Data") if r.status_code == 200 else None
