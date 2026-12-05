import os
import asyncio
from functools import lru_cache
from typesafe_sdk import AsyncTypeSafeClient, RetryPolicy, TypeSafeAPIError, Choice, Noul
from core import logger

BATCH_SIZE = 25
MAX_PARALLEL = 5
TOTAL_TIMEOUT_S = 8
# Labelled reference rows sent with every batch so small uploads aren't judged without context.
ANCHOR_EXAMPLES = {
    "real_customer_examples": [
        {"name": "Sarah Lopez", "phone": "(408) 555-0101", "email": "sarah.lopez@example.com", "notes": "Water heater flush"},
        {"name": "D. Whitfield", "phone": "4085550102", "email": "", "notes": ""},
        {"name": "Ray", "phone": "", "email": "ray.d@example.com", "notes": ""},
    ],
    "junk_examples": [
        {"name": "test test", "phone": "555-555-5555", "email": "", "notes": ""},
        {"name": "asdf", "phone": "", "email": "asdf@asdf.com", "notes": ""},
    ],
}

TYPE_QUESTION = ("For row {r} in rows only: is this a past customer of a plumbing shop (a job was already done) "
                 "or an open quote / lead (got an estimate or asked for one, has not booked yet)?")
TYPE_CRITERIA = {"past_customer": "A job was already done for them", "open_quote": "Quoted or asked for an estimate, not booked yet"}
JUNK_QUESTION = "For row {r} in rows only: is it a junk, test, fake, spam or placeholder entry rather than a real customer?"


class JevUnavailable(Exception):
    pass


@lru_cache(maxsize=1)
def get_jev_client() -> AsyncTypeSafeClient:
    proxy = (os.getenv("INTEGRATION_PROXY_URL") or os.getenv("integration_proxy_url")
             or "https://integrations.emergentagent.com").rstrip("/")
    return AsyncTypeSafeClient(api_key=os.environ["EMERGENT_LLM_KEY"], base_url=f"{proxy}/llm/typesafe",
                               retry=RetryPolicy(max_retries=2, respect_retry_after=False))


def jev_error_code(exc: TypeSafeAPIError) -> str:
    body = getattr(exc, "body", None)
    if isinstance(body, dict):
        err = body.get("error")
        code = (err.get("type") if isinstance(err, dict) else None) or body.get("code") or body.get("error_type") or str(err or "")
    else:
        code = str(body or exc).strip()
    known = {"CAPACITY_LIMIT", "USER_CONCURRENCY_LIMIT", "CONCURRENCY_REQUEST_LIMIT", "budget_exceeded"}
    return "RATE_LIMITED" if exc.status == 429 and code not in known else code


def _row_state(c: dict) -> dict:
    return {"name": c["name"], "phone": c["phone"], "email": c["email"], "type": c.get("type_raw", ""), "notes": c["notes"][:300]}


async def sort_rows(rows: list, force_fail: bool = False) -> list:
    """Per row: {"type": guess or None, "junk": probability}. Type is only asked for rows whose type is None."""
    if force_fail or os.environ.get("JEV_FORCE_FAIL", "").lower() == "true":
        raise JevUnavailable("forced failure")
    sem = asyncio.Semaphore(MAX_PARALLEL)

    async def batch(start: int):
        chunk = rows[start:start + BATCH_SIZE]
        state = {"rows": {f"r{i}": _row_state(c) for i, c in enumerate(chunk)}, "reference_examples": ANCHOR_EXAMPLES}
        questions = {}
        for i, c in enumerate(chunk):
            if c["type"] is None:
                questions[f"r{i}_type"] = Choice(instructions=TYPE_QUESTION.format(r=f"r{i}"), criteria=TYPE_CRITERIA)
            questions[f"r{i}_junk"] = Noul(instructions=JUNK_QUESTION.format(r=f"r{i}"))
        async with sem:
            resp = await get_jev_client().system_one(model="jev-latest", state=state, questions=questions)
        out = []
        for i in range(len(chunk)):
            t = resp.choices[f"r{i}_type"].choice if f"r{i}_type" in questions else None
            out.append({"type": t if t in TYPE_CRITERIA else None, "junk": resp.nouls[f"r{i}_junk"].noul})
        return out

    try:
        parts = await asyncio.wait_for(asyncio.gather(*[batch(s) for s in range(0, len(rows), BATCH_SIZE)]),
                                       timeout=TOTAL_TIMEOUT_S)
    except TypeSafeAPIError as e:
        logger.error(f"Jev failed: {e.status} {jev_error_code(e)}")
        raise JevUnavailable(jev_error_code(e))
    except Exception as e:
        logger.error(f"Jev unavailable: {type(e).__name__}: {e}")
        raise JevUnavailable(type(e).__name__)
    return [r for part in parts for r in part]
