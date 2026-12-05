"""Dev check for the candidate finder: run from backend/ with `.venv/bin/python -m scripts.check_find ["goal"]`.

Real web searches (about 30-60 s the first time, then cached).
"""
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from company_profile import DEMO_PROFILE  # noqa: E402
from core import close_db, init_db  # noqa: E402
from discover.find import _is_directory, find_candidates  # noqa: E402

GOAL = sys.argv[1] if len(sys.argv) > 1 else "LED distributors in Spain for small hotels"


async def main() -> None:
    assert _is_directory("https://www.europages.es/x") and _is_directory("https://es.linkedin.com/company/y")
    assert not _is_directory("https://www.factorled.com/es")
    await init_db()
    try:
        t = time.monotonic()
        steps = []

        async def on_progress(text):
            steps.append(text)
            print(f"  … {text}")

        r = await find_candidates(GOAL, DEMO_PROFILE, on_progress)
        print(f"\n'{GOAL}': {len(r['candidates'])} candidates in {time.monotonic() - t:.0f}s")
        print("searches:", *[f"\n  - {s['query'][:110]}" for s in r["searches"]])
        for i, c in enumerate(r["candidates"], 1):
            ok = "ok " if c["website_ok"] else "DOWN"
            print(f"{i:2}. [{ok}] {c['name'][:38]:38} {c['city'][:16]:16} {c['kind']:12} {c['website']}")
            print(f"       {c['note'][:110]}  ({len(c['evidence_urls'])} sources)")
        cands = r["candidates"]
        assert len(cands) >= 8, "need 8+ candidates"
        assert all(c["website_ok"] for c in cands), "every returned website should load"
        assert not any(_is_directory(c["website"]) for c in cands), "no directories or marketplaces"
        assert len({c["domain"] for c in cands}) == len(cands), "no duplicate websites"
        assert all(c["evidence_urls"] for c in cands), "every candidate needs evidence"
        assert sum(c["country"].lower() in ("spain", "españa") for c in cands) >= len(cands) - 1 or "Spain" not in GOAL

        t2 = time.monotonic()
        await find_candidates(GOAL, DEMO_PROFILE)
        again = time.monotonic() - t2
        print(f"\nsame goal again: {again:.1f}s (search plan, web searches and pages cached)")
        assert again < 45, "a rerun should reuse the cached searches"
        print("All candidate-finder checks passed")
    finally:
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
