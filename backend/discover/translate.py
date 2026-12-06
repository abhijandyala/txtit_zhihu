"""Chinese for a finished search, so the owner can read the matches in 中文.

Discovery writes in English. add_chinese(owner, job) translates once (fast model, a few candidates per request,
in parallel) and saves the Chinese next to the English in the job's result:
  candidates[i].summary_zh, .note_zh, .talking_point_zh, .concerns_zh[], .reasons[j].zh
  lens.headline_zh
Names, websites and contacts are left alone.
"""
import asyncio
import logging

from pydantic import BaseModel

import ai
from core import db

logger = logging.getLogger("bridge.discover")
PER_REQUEST = 4


class _Reason(BaseModel):
    i: int
    zh: str


class _Cand(BaseModel):
    n: int
    summary_zh: str
    note_zh: str
    talking_point_zh: str
    concerns_zh: list[str]
    reasons_zh: list[_Reason]


class _Batch(BaseModel):
    items: list[_Cand]


class _Head(BaseModel):
    zh: str


SYSTEM = """Translate these buyer research notes for a Chinese exporter into natural, concise Simplified Chinese.
Keep company names, product names, certifications (PSE, CE, RoHS…) and numbers as they are. Translate every field;
keep the same number of concerns and reasons, in order (reason i = its index). Empty fields stay empty."""


def done(result: dict) -> bool:
    return all("summary_zh" in c for c in result.get("candidates", [])) and \
        (not result.get("lens") or "headline_zh" in result["lens"])


async def _batch(cands: list[tuple[int, dict]]) -> dict[int, _Cand]:
    payload = [{"n": n, "summary": c.get("summary", ""), "note": c.get("note", ""), "talking_point": c.get("talking_point", ""),
                "concerns": c.get("concerns", []), "reasons": [{"i": i, "text": r.get("text", "")} for i, r in enumerate(c.get("reasons", []))]}
               for n, c in cands]
    import json
    out = await ai.ask_json(SYSTEM, json.dumps(payload, ensure_ascii=False), _Batch, model=ai.FAST_MODEL)
    return {x.n: x for x in out.items}


async def add_chinese(owner_id: str, job: dict) -> dict:
    result = job.get("result") or {}
    if job.get("status") != "done" or not result or done(result):
        return result
    cands = list(enumerate(result.get("candidates", [])))
    todo = [cands[i:i + PER_REQUEST] for i in range(0, len(cands), PER_REQUEST)]
    lens = result.get("lens") or {}
    tasks = [_batch(chunk) for chunk in todo]
    if lens.get("headline") and "headline_zh" not in lens:
        tasks.append(ai.ask_json(SYSTEM, lens["headline"], _Head, model=ai.FAST_MODEL))
    try:
        outs = await asyncio.gather(*tasks)
    except Exception:
        logger.exception("translating a search failed")
        return result
    if lens.get("headline") and "headline_zh" not in lens:
        lens["headline_zh"] = outs.pop().zh.strip()
    got: dict[int, _Cand] = {}
    for o in outs:
        got.update(o)
    for n, c in cands:
        t = got.get(n)
        if not t:
            continue
        c["summary_zh"], c["note_zh"], c["talking_point_zh"] = t.summary_zh, t.note_zh, t.talking_point_zh
        c["concerns_zh"] = t.concerns_zh
        by_i = {r.i: r.zh for r in t.reasons_zh}
        for i, r in enumerate(c.get("reasons", [])):
            if i in by_i:
                r["zh"] = by_i[i]
    await db().execute("UPDATE discoveries SET result = $3 WHERE owner_id = $1 AND id = $2", owner_id, job["id"], result)
    return result
