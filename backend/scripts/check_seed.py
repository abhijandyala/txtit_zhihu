"""Dev check for Zhihu country notes: run from backend/ with `.venv/bin/python -m scripts.check_seed`.

Seeds Japan, Spain, UAE and Brazil for a throwaway owner (real Zhihu + OpenAI calls; Zhida answers are
cached for 7 days, so re-runs cost no Zhida quota), then checks lessons, links, caching and skipping.
"""
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx  # noqa: E402

from core import init_db, close_db, db  # noqa: E402
from playbook import store  # noqa: E402
from playbook.merge import learn_from  # noqa: E402
from playbook.learn import Interaction  # noqa: E402
from playbook.samples import JAPAN_HESITANT  # noqa: E402
from playbook.seed import seed_country  # noqa: E402

OWNER = "user_seedcheck"
COUNTRIES = ["Japan", "Spain", "United Arab Emirates", "Brazil"]


async def main() -> None:
    await init_db()
    try:
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await db().execute("INSERT INTO users (user_id, email) VALUES ($1, 'seedcheck@bridge.local')", OWNER)
        await learn_from(OWNER, Interaction(**JAPAN_HESITANT))  # a real call first, so Zhihu can confirm it

        started = time.monotonic()
        results = [await seed_country(OWNER, c) for c in COUNTRIES]  # one by one: Zhihu rate-limits bursts
        print(f"seeded {len(COUNTRIES)} countries in {time.monotonic() - started:.0f}s")

        all_links = []
        for r in results:
            print(f"\n== {r['country']}: {len(r['created'])} new, {len(r['strengthened'])} confirmed by Zhihu "
                  f"({r['posts']} Zhihu posts read)")
            for n in r["created"] + r["strengthened"]:
                d = n["data"]
                print(f"   [{n['lesson_type']} | strength {n['strength']}] {n['title']}\n      {d.get('zh', '')}")
                for link in d.get("links", [])[:2]:
                    print(f"      - {link['title'][:50]} (👍{link['votes']}) {link['url'][:60]}")
                assert d.get("links"), f"{n['title']}: no Zhihu link"
                all_links += [l["url"] for l in d["links"]]
            assert len(r["created"]) + len(r["strengthened"]) >= 3, f"{r['country']}: fewer than 3 lessons"

        assert all(u.startswith(("https://zhuanlan.zhihu.com/", "https://www.zhihu.com/")) for u in all_links)
        async with httpx.AsyncClient(follow_redirects=True, timeout=20,
                                     headers={"User-Agent": "Mozilla/5.0 (Macintosh) Bridge link check"}) as c:
            statuses = [(await c.get(u)).status_code for u in all_links[:4]]
        print("\nfirst 4 links open with HTTP", statuses)

        again = await seed_country(OWNER, "Japan")
        assert again["skipped"], "seeding a country twice should be skipped"
        cache_rows = await db().fetchval("SELECT count(*) FROM zhihu_cache")
        started = time.monotonic()
        forced = await seed_country(OWNER, "Japan", force=True)
        before = {n["id"]: n["strength"] for r in results[:1] for n in r["created"] + r["strengthened"]}
        after = {n["id"]: n["strength"] for n in await store.list_nodes(OWNER, "lesson") if n["id"] in before}
        assert after == before, "re-seeding from the same Zhihu sources must not raise strength"
        assert await db().fetchval("SELECT count(*) FROM zhihu_cache") == cache_rows, "forced re-seed must hit the cache"
        print(f"re-seed skipped; forced re-seed used the cache ({time.monotonic() - started:.0f}s, "
              f"{len(forced['strengthened'])} confirmed, {len(forced['created'])} new)")
        print("All Zhihu seeding checks passed")
    finally:
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
