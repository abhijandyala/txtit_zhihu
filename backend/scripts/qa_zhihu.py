"""QA card 7.16: Zhihu seeding, cache, lens and outages. In-process against bridge_qa (real Zhihu API, cached).
  source scripts/qa_env.sh && cd backend && .venv/bin/python -m scripts.qa_zhihu

  1. seed 6 countries: every lesson has a Chinese line, a country scope and at least one zhihu.com link
  2. seeding again does nothing; a forced re-seed makes 0 Zhihu requests (all cached) and adds no duplicates
  3. outages (Zhihu's answers faked in-process): Zhida down, Zhida's daily quota used up, search down, everything down:
     seeding and the Discover lens degrade with a clear result, never crash
  4. a lesson a call already taught gets "Zhihu confirmed it" (stronger, zhihu evidence) when its country is seeded
"""
import asyncio
import re
import uuid

import httpx

from scripts.qa_common import add_cost, log_case

import ai  # noqa: E402
import zhihu  # noqa: E402
from company_profile import DEMO_PROFILE, save_profile  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from discover.lens import market_lens  # noqa: E402
from playbook import seed, store  # noqa: E402
from research import cache_get  # noqa: E402

CARD = "7.16"
COUNTRIES = ["Japan", "Spain", "United Arab Emirates", "Brazil", "Germany", "Vietnam"]
calls = {"n": 0}
real_send = zhihu._send


async def counting_send(method, path, **kw):
    calls["n"] += 1
    return await real_send(method, path, **kw)


def fake(status: int, body: dict):
    async def send(method, path, **kw):
        calls["n"] += 1
        return httpx.Response(status, json=body, request=httpx.Request(method, f"{zhihu.BASE}{path}"))
    return send


async def owner() -> str:
    uid = "user_" + uuid.uuid4().hex[:12]
    await db().execute("INSERT INTO users (user_id, email, name) VALUES ($1, $2, 'QA zhihu')", uid, f"{uid}@qa.example")
    await save_profile(uid, DEMO_PROFILE)
    return uid


async def country_lessons(o: str, country: str) -> list[dict]:
    c = await store.find_by_title(o, "country", country)
    rows = await db().fetch("""SELECT n.id, n.title, n.scope, n.strength, n.data FROM nodes n JOIN links l ON l.src = n.id
                               WHERE n.owner_id = $1 AND n.kind = 'lesson' AND l.dst = $2""", o, c["id"])
    return [dict(r) for r in rows]


async def main() -> None:
    await init_db()
    zhihu._send = counting_send
    o, o2, o3 = await owner(), await owner(), await owner()
    try:
        print("== 1 seed 6 countries")
        totals, bad = 0, []
        for country in COUNTRIES:
            r = await seed.seed_country(o, country)
            lessons = await country_lessons(o, country)
            for l in lessons:
                d = l["data"] or {}
                links = [x for x in d.get("links") or [] if "zhihu.com" in (x.get("url") if isinstance(x, dict) else str(x))]
                if not re.search(r"[一-鿿]", d.get("zh", "")) or l["scope"] != "country" or not links:
                    bad.append(f"{country}: {l['title'][:60]} (zh={bool(d.get('zh'))}, scope={l['scope']}, zhihu links={len(links)})")
            totals += len(lessons)
            log_case(CARD, f"seed {country}", "3-5 country lessons, each with Chinese + a zhihu.com link",
                     f"{len(r.get('created') or [])} new, {len(r.get('strengthened') or [])} confirmed; {len(lessons)} lessons now",
                     3 <= len(lessons) <= 6)
        log_case(CARD, f"all seeded lessons ({totals}): Chinese line, country scope, Zhihu link", "all", bad or "all", not bad)

        print("== 2 re-seed + cache")
        before = {c: len(await country_lessons(o, c)) for c in COUNTRIES}
        again = await seed.seed_country(o, "Japan")
        calls["n"] = 0
        forced = [await seed.seed_country(o, c, force=True) for c in COUNTRIES]
        after = {c: len(await country_lessons(o, c)) for c in COUNTRIES}
        log_case(CARD, "seed Japan again (no force)", "skipped", again, again.get("skipped") is True)
        log_case(CARD, "forced re-seed of all 6: Zhihu requests and duplicates", "0 requests (all cached), lesson counts unchanged",
                 f"{calls['n']} Zhihu requests; counts {before} → {after}; new lessons {sum(len(f.get('created') or []) for f in forced)}",
                 calls["n"] == 0 and before == after)

        print("== 3 outages (seeding a country not cached yet, so Zhihu is really asked)")
        cases = [
            ("Zhida down (HTTP 500)", "zhida", httpx.Response(500, json={"error": "server"})),
            ("Zhida daily quota used up", "zhida", httpx.Response(429, json={"Code": 30002, "Message": "daily quota exceeded"})),
            ("Zhihu search down", "search", httpx.Response(503, json={"error": "unavailable"})),
            ("all of Zhihu down", "all", httpx.Response(500, json={"error": "server"})),
        ]
        for i, (label, which, resp) in enumerate(cases):
            async def send(method, path, _resp=resp, _which=which, **kw):
                calls["n"] += 1
                hit = _which == "all" or (_which == "zhida" and "chat/completions" in path) or (_which == "search" and "chat" not in path)
                if hit:
                    return httpx.Response(_resp.status_code, json=_resp.json(), request=httpx.Request(method, f"{zhihu.BASE}{path}"))
                return await real_send(method, path, **kw)
            zhihu._send = send
            zhihu.RETRY_WAITS, saved = (0, 0, 0), zhihu.RETRY_WAITS
            country = ["Thailand", "Indonesia", "Malaysia", "Philippines"][i]
            try:
                r = await seed.seed_country(o2, country)
                outcome = f"seeded: {len(r.get('created') or [])} lessons" + (f" ({r.get('note')})" if r.get("note") else "")
                ok = True
            except zhihu.ZhihuError as e:  # the intended answer when nothing at all answers: a clear message
                outcome = f"clear error: {str(e)[:90]}"
                ok = which == "all"
            except Exception as e:  # noqa: BLE001
                outcome = f"crashed {type(e).__name__}: {str(e)[:90]}"
                ok = False
            try:
                lens = await market_lens(f"{country}", "LED panel lights QA-" + uuid.uuid4().hex[:4])
                lens_out = f"lens: {len((lens or {}).get('points') or [])} points, {len((lens or {}).get('links') or [])} links"
                lens_ok = True
            except zhihu.ZhihuError as e:  # discovery catches this and shows the matches without the lens
                lens_out = f"no lens ({str(e)[:50]}); discovery continues without it"
                lens_ok = True
            except Exception as e:  # noqa: BLE001
                lens_out = f"lens crashed {type(e).__name__}"
                lens_ok = False
            finally:
                zhihu._send, zhihu.RETRY_WAITS = counting_send, saved
            log_case(CARD, f"outage: {label}", "no crash: seeding and the lens finish with what's available (or say Zhihu is unavailable)",
                     f"{outcome}; {lens_out}", ok and lens_ok)

        print("== 4 Zhihu confirms a lesson a call taught")
        jp = await country_lessons(o, "Japan")
        target = jp[0]
        p = await store.ensure_people(o3, country="Japan")
        vec = (await ai.embed([target["title"]]))[0]  # seeding finds the lesson by meaning
        mine = await store.create_node(o3, "lesson", target["title"], scope="country", lesson_type="rule", embedding=vec,
                                       data={"source": "conversation", "zh": (target["data"] or {}).get("zh", "")})
        await store.add_link(o3, mine["id"], p["country"]["id"], "applies_to")
        r = await seed.seed_country(o3, "Japan")
        node = await store.get_node(o3, mine["id"])
        ev = [e.get("effect") for e in (node["data"] or {}).get("evidence", [])]
        log_case(CARD, "a call-taught Japan lesson, then Japan is seeded", "the lesson gets stronger with zhihu evidence (no duplicate)",
                 f"strength {mine['strength']} → {node['strength']}, evidence {ev}, new lessons {len(r.get('created') or [])}",
                 node["strength"] > mine["strength"] and "zhihu" in ev)
        add_cost(CARD, 0.60, "seed lesson writing for 6 + 4 countries, 4 lens runs")
    finally:
        zhihu._send = real_send
        await db().execute("DELETE FROM users WHERE user_id = ANY($1::text[])", [o, o2, o3])
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
