"""English and Chinese for transcript lines, so the owner can read any call (fast model, one request per call)."""
import logging

from pydantic import BaseModel

import ai

logger = logging.getLogger("bridge.calls")


class _Line(BaseModel):
    n: int
    en: str
    zh: str


class _Lines(BaseModel):
    lines: list[_Line]


SYSTEM = """Translate each numbered line of a business phone call into English (en) and Simplified Chinese (zh).
Keep the meaning and tone; don't add or drop anything. Return one item per line with the same number."""


async def translate_lines(lines: list[dict], language: str = "") -> list[dict]:
    """Returns the lines with en and zh added (unchanged if translation fails)."""
    if not lines:
        return lines
    numbered = "\n".join(f"{i}. [{'caller' if l['who'] == 'agent' else 'buyer'}] {l['text']}" for i, l in enumerate(lines))
    try:
        r = await ai.ask_json(SYSTEM, f"Call language: {language or 'unknown'}\n\n{numbered}", _Lines, model=ai.FAST_MODEL)
    except Exception:
        logger.exception("transcript translation failed")
        return lines
    by_n = {x.n: x for x in r.lines}
    out = []
    for i, l in enumerate(lines):
        t = by_n.get(i)
        out.append({**l, "en": t.en.strip() if t else "", "zh": t.zh.strip() if t else ""})
    return out
