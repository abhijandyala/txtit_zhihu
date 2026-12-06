"""One-off: give every lesson that has no Chinese version one (data.zh), so 中文 mode shows lessons in Chinese.
Lessons learned from now on carry it already (Card 5.3). Run from backend/: .venv/bin/python -m scripts.backfill_zh
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pydantic import BaseModel  # noqa: E402

import ai  # noqa: E402
from core import close_db, db, init_db  # noqa: E402

BATCH = 25


class _Item(BaseModel):
    n: int
    zh: str


class _Out(BaseModel):
    items: list[_Item]


SYSTEM = """Translate each numbered sales lesson into one short, natural sentence in Simplified Chinese for a Chinese
exporter. Keep the meaning exactly; keep company names as written. Return one item per number."""


async def main() -> None:
    await init_db()
    rows = await db().fetch("SELECT id, title FROM nodes WHERE kind = 'lesson' AND coalesce(data->>'zh', '') = '' ORDER BY id")
    print(f"{len(rows)} lessons without Chinese")
    done = 0
    for i in range(0, len(rows), BATCH):
        chunk = rows[i:i + BATCH]
        out = await ai.ask_json(SYSTEM, "\n".join(f"{j}. {r['title']}" for j, r in enumerate(chunk)), _Out, model=ai.FAST_MODEL)
        by_n = {x.n: x.zh.strip() for x in out.items if x.zh.strip()}
        for j, r in enumerate(chunk):
            if j in by_n:
                await db().execute("UPDATE nodes SET data = data || jsonb_build_object('zh', $2::text) WHERE id = $1", r["id"], by_n[j])
                done += 1
    print(f"added Chinese to {done} lessons")
    await close_db()


if __name__ == "__main__":
    asyncio.run(main())
