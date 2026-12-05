"""Dev check for fit scoring: run from backend/ with `.venv/bin/python -m scripts.check_fit`.

Takes the (cached) Spain candidates, adds two decoys that should NOT fit (a supermarket and a
lighting manufacturer), scores everything and checks the ranking and the sources.
"""
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from company_profile import DEMO_PROFILE  # noqa: E402
from core import close_db, init_db  # noqa: E402
from discover.find import find_candidates  # noqa: E402
from discover.fit import pick_pages, score_all  # noqa: E402
from research import fetch_page  # noqa: E402

GOAL = "LED distributors in Spain for small hotels"
DECOYS = [
    {"name": "Mercadona", "website": "https://www.mercadona.es/", "domain": "mercadona.es", "country": "Spain",
     "city": "Valencia", "kind": "retailer", "note": "Supermarket chain.", "evidence_urls": ["https://www.mercadona.es/"]},
    {"name": "Marset", "website": "https://www.marset.com/", "domain": "marset.com", "country": "Spain",
     "city": "Terrassa", "kind": "other", "note": "Designs and makes its own decorative lamps.",
     "evidence_urls": ["https://www.marset.com/"]},
]


async def main() -> None:
    await init_db()
    try:
        found = await find_candidates(GOAL, DEMO_PROFILE)
        home = await fetch_page(found["candidates"][0]["website"])
        print("pages picked for", found["candidates"][0]["domain"], "->", pick_pages(home))

        t = time.monotonic()
        steps = []

        async def on_progress(text):
            steps.append(text)

        ranked = await score_all(found["candidates"] + DECOYS, DEMO_PROFILE, on_progress)
        print(f"scored {len(ranked)} in {time.monotonic() - t:.0f}s ({steps[-1]})\n")
        for i, c in enumerate(ranked, 1):
            print(f"{i:2}. {c['fit_score']:3}  {c['name'][:40]:40} {c['domain']}")
            for r in c["reasons"]:
                print(f"        + {r['text'][:95]}\n          {r['url'][:90]}")
            for x in c["concerns"]:
                print(f"        - {x[:100]}")
            print(f"        > {c['talking_point'][:120]}")

        names = [c["name"] for c in ranked]
        decoy_ranks = [names.index(d["name"]) + 1 for d in DECOYS]
        real = [c for c in ranked if c["name"] not in {d["name"] for d in DECOYS}]
        print(f"\ndecoys ranked {decoy_ranks} of {len(ranked)}")
        assert all(r > len(ranked) - 4 for r in decoy_ranks), "decoys should rank near the bottom"
        assert ranked[0]["fit_score"] >= 70, "the best match should clearly fit"
        assert sum(c["fit_score"] >= 60 for c in real) >= len(real) // 2, "most real distributors should fit"
        assert all(r["url"].startswith("http") for c in ranked for r in c["reasons"]), "every reason needs a source link"
        assert all(c["reasons"] for c in real if c["fit_score"] >= 50), "a good match needs reasons"

        t2 = time.monotonic()
        await score_all(found["candidates"], DEMO_PROFILE)
        print(f"rescore from cache: {time.monotonic() - t2:.1f}s")
        print("All fit checks passed")
    finally:
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
