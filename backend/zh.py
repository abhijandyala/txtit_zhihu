"""Chinese for AI-written English shown in 中文 mode (a lesson's reason, a conversation summary, things to confirm,
a person's job title...). Translated once with the fast model, cached forever per text, added beside the original as
*_zh fields when the API serves it. Text that already has Chinese is left alone; nothing is ever lost if translation
fails (the page then shows the original)."""
import logging
import re

from pydantic import BaseModel

import ai
from research import cache_get, cache_put

logger = logging.getLogger("bridge.zh")
CJK = re.compile(r"[一-鿿]")
KIND = "zh_text_v1"


class _Out(BaseModel):
    zh: list[str]


SYSTEM = """Translate each numbered English text into natural, concise Simplified Chinese for a Chinese exporter using a
sales app. Keep company names, people's names, product codes, numbers and units as they are. Return zh: one
translation per text, in the same order and the same count."""


def wants_zh(request) -> bool:
    """The page is in 中文 (it sends X-UI-Lang on every request)."""
    return (request.headers.get("x-ui-lang") or "").lower().startswith("zh")


async def zh_many(texts: list[str]) -> dict[str, str]:
    """{english: chinese} for every text given (missing ones translated in one call and cached)."""
    # mostly-English text (a little Chinese inside, e.g. a name in brackets, still counts)
    want = [t for t in dict.fromkeys(x.strip() for x in texts if x and x.strip())
            if len(re.findall(r"[A-Za-z]", t)) > 2 * len(CJK.findall(t))]
    out, missing = {}, []
    for t in want:
        hit = await cache_get(KIND, t)
        if hit:
            out[t] = hit if isinstance(hit, str) else str(hit)
        else:
            missing.append(t)
    for i in range(0, len(missing), 40):
        chunk = missing[i:i + 40]
        try:
            r = await ai.ask_json(SYSTEM, "\n".join(f"{n}. {t}" for n, t in enumerate(chunk)), _Out, model=ai.FAST_MODEL)
        except Exception:  # noqa: BLE001
            logger.exception("translating to Chinese failed")
            continue
        if len(r.zh) != len(chunk):
            continue
        for t, z in zip(chunk, r.zh):
            z = re.sub(r"^\s*\d+\.\s*", "", z).strip()
            if z:
                out[t] = z
                await cache_put(KIND, t, z)
    return out


async def zh_one(text: str) -> str:
    return (await zh_many([text])).get((text or "").strip(), "")


class _En(BaseModel):
    en: str


async def en_one(text: str) -> str:
    """English for Chinese source text shown in English mode (e.g. Zhida's answer on a country), cached."""
    text = (text or "").strip()
    if not text or not CJK.search(text):
        return ""
    hit = await cache_get("en_text_v1", text)
    if hit:
        return hit
    try:
        r = await ai.ask_json("Translate this Chinese text into clear, natural English. Keep the structure (numbered points, "
                              "line breaks), names and numbers.", text, _En, model=ai.FAST_MODEL)
    except Exception:  # noqa: BLE001
        logger.exception("translating to English failed")
        return ""
    await cache_put("en_text_v1", text, r.en.strip())
    return r.en.strip()
