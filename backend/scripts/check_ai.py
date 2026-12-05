"""Dev check for ai.py: run from backend/ with `.venv/bin/python -m scripts.check_ai`.

Makes one real call of each kind (costs a fraction of a cent).
"""
import asyncio
import logging
import math
import sys
from pathlib import Path
from typing import Literal

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pydantic import BaseModel  # noqa: E402

import ai  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(name)s: %(message)s")


class Tone(BaseModel):
    language: str
    mood: Literal["warm", "rushed", "hesitant", "skeptical", "excited", "formal"]
    one_line_summary: str


def cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


async def main() -> None:
    tone = await ai.ask_json(
        "You read short business call snippets and describe them.",
        "Buyer: Hmm, the price looks fine, but I need to discuss with my team before we decide. "
        "Can you send the specs in Japanese?",
        Tone,
    )
    print("ask_json ->", tone.model_dump())
    assert isinstance(tone, Tone) and tone.mood in {"hesitant", "formal"}

    a, b, c = await ai.embed([
        "Japanese buyers decide as a team; offer a follow-up with their team.",
        "In Japan, decisions are made by the group, so suggest a second call with colleagues.",
        "Brazilian retailers like a casual tone and quick samples.",
    ])
    print(f"embed -> {len(a)} dims; similar pair {cosine(a, b):.2f}, unrelated pair {cosine(a, c):.2f}")
    assert len(a) == ai.EMBED_DIM and cosine(a, b) > cosine(a, c)

    yes = await ai.quick_yes_no("Do these two lessons say the same thing?",
                                "A: Japanese buyers decide as a team, so offer a follow-up call with their team.\n"
                                "B: In Japan the group makes the decision; suggest a second call that includes their colleagues.")
    no = await ai.quick_yes_no("Do these two lessons say the same thing?",
                               "A: Call Spanish buyers after 4pm.\nB: Always send prices in US dollars.")
    print(f"quick_yes_no -> same={yes}, different={no}")
    assert yes is True and no is False
    print("All AI checks passed")


if __name__ == "__main__":
    asyncio.run(main())
