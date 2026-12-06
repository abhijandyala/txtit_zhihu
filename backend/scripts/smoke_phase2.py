"""Phase 2 smoke test over the real HTTP API, as a clean demo user.

Run from backend/ with the server up:  .venv/bin/python -m scripts.smoke_phase2 [http://localhost:8010]
It CLEARS the demo user's playbook and searches, and the research cache (so the first search is fresh), then:
  1. seeds Spain's Zhihu country notes (so a saved Spanish contact has lessons to be briefed with)
  2. runs "LED distributors in Spain for small hotels": 8+ ranked matches with sourced reasons, the
     Zhihu lens, and public contact details on at least half
  3. saves the top match and briefs it: the briefing includes Spain's Zhihu lessons
  4. runs the same search again: much faster thanks to the cache
"""
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx  # noqa: E402

from core import close_db, db, init_db  # noqa: E402

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8010").rstrip("/") + "/api"
GOAL = "LED distributors in Spain for small hotels"


async def run_search(c: httpx.AsyncClient) -> tuple[dict, float]:
    job = (await c.post("/discover", json={"goal": GOAL})).json()["id"]
    t, last = time.monotonic(), None
    while True:
        d = (await c.get(f"/discover/{job}")).json()
        text = d["progress"].get("text")
        if text != last:
            print(f"    {time.monotonic() - t:5.0f}s  {text}")
            last = text
        if d["status"] != "running":
            break
        await asyncio.sleep(2)
    assert d["status"] == "done", d.get("error")
    return d, time.monotonic() - t


async def main() -> None:
    await init_db()
    await db().execute("DELETE FROM nodes WHERE owner_id = 'user_demo'")
    await db().execute("DELETE FROM discoveries WHERE owner_id = 'user_demo'")
    await db().execute("DELETE FROM research_cache WHERE kind IN ('web_search', 'page', 'fit', 'contacts', 'search_plan', 'lens', 'product_zh')")  # fresh searches; other caches (the demo's warm-up) stay
    await close_db()

    async with httpx.AsyncClient(base_url=BASE, timeout=120) as c:
        assert (await c.post("/auth/demo", params={"shared": 1})).status_code == 200
        profile = (await c.get("/profile")).json()
        print(f"demo profile: {profile['company_name']} ({profile['company_name_zh']}), sells {len(profile['products'])} products")

        print("\n[1] Seed Spain's Zhihu country notes")
        seed = (await c.post("/playbook/seed-countries", json={"countries": ["Spain"]})).json()["results"][0]
        spain_lessons = {l["id"] for l in seed["created"] + seed["strengthened"]}
        print(f"    {len(spain_lessons)} Spain lessons")
        assert spain_lessons

        print(f"\n[2] Fresh search: {GOAL!r}")
        d, fresh = await run_search(c)
        res = d["result"]
        cands = res["candidates"]
        with_contacts = [m for m in cands if any(e["kind"] != "privacy" for e in m["contacts"]["emails"]) or m["contacts"]["phones"]]
        print(f"    {len(cands)} matches in {fresh:.0f}s; lens: {len(res['lens']['points'])} points; "
              f"contacts on {len(with_contacts)}/{len(cands)}")
        for m in cands[:5]:
            print(f"      {m['fit_score']:3}  {m['name'][:40]:40} reasons={len(m['reasons'])}")
        assert len(cands) >= 8, "8+ matches"
        assert [m["fit_score"] for m in cands] == sorted((m["fit_score"] for m in cands), reverse=True), "ranked"
        assert all(r["url"].startswith("http") for m in cands for r in m["reasons"]), "sourced reasons"
        assert sum(bool(m["reasons"]) for m in cands) >= len(cands) - 1
        assert 3 <= len(res["lens"]["points"]) <= 5, "the Zhihu lens"
        assert len(with_contacts) >= len(cands) / 2, "contact details on at least half"

        print("\n[3] Save the top match and brief it")
        s = (await c.post(f"/discover/{d['id']}/save", json={"candidate_index": 0})).json()
        b = (await c.get("/playbook/briefing", params={"contact_id": s["contact_id"], "goal": GOAL})).json()
        from_spain = [l for l in b["lessons"] if l["id"] in spain_lessons]
        print(f"    saved {cands[0]['name']} as '{s['contact_name']}'; briefing: {len(b['lessons'])} lessons, "
              f"{len(from_spain)} from Spain's Zhihu notes")
        for l in from_spain[:3]:
            print(f"      - {l['text'][:100]}")
        assert from_spain, "the briefing must include Spain's Zhihu lessons"

        print("\n[4] Same search again (cache)")
        _, cached = await run_search(c)
        print(f"    {cached:.0f}s vs {fresh:.0f}s fresh ({fresh / max(cached, 0.1):.1f}x faster)")
        assert cached < fresh / 2, "a repeat search should be much faster"
        print("\nPHASE 2 SMOKE TEST PASSED")


if __name__ == "__main__":
    asyncio.run(main())
