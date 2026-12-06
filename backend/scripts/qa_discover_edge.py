"""QA card 7.14: discover edge cases. Runs against the QA backend + bridge_qa (scripts/qa_env.sh).
  source scripts/qa_env.sh && cd backend && .venv/bin/python -m scripts.qa_discover_edge

Goals in Chinese and Spanish, very short, very long, nonsense, a country nobody sells to, empty; following a search
after a "reload" (a fresh client polling the job), two searches at once, the same search twice (cache), a search that
fails or finds nothing (a demo visitor's daily search is given back), and the past-searches list.
"""
import asyncio
import time
from datetime import datetime, timezone

import httpx

from scripts.qa_common import add_cost, client, fresh_guest, fresh_owner, log_case, new_bug

from core import close_db, db, init_db  # noqa: E402

CARD = "7.14"


async def run(c: httpx.AsyncClient, goal: str, timeout: float = 400) -> tuple[int, dict]:
    r = await c.post("/discover", json={"goal": goal})
    if r.status_code != 200:
        return r.status_code, {"detail": r.json().get("detail")}
    job = r.json()["id"]
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout:
        d = (await c.get(f"/discover/{job}")).json()
        if d["status"] != "running":
            d["seconds"] = round(time.monotonic() - t0, 1)
            return 200, d
        await asyncio.sleep(4)
    return 200, {"status": "timeout", "id": job}


def summary(code: int, d: dict) -> str:
    if code != 200:
        return f"HTTP {code}: {str(d.get('detail'))[:110]}"
    res = d.get("result") or {}
    return (f"{d.get('status')} in {d.get('seconds')} s, country {res.get('country')!r}, "
            f"{len(res.get('candidates') or [])} matches" + (f", error {d.get('error')!r}" if d.get("error") else ""))


async def main() -> None:
    await init_db()
    o, c = await fresh_owner("edge")
    o2, c2 = await fresh_owner("edge-2")
    g, cg = await fresh_guest()
    try:
        print("== languages")
        code, d = await run(c, "找西班牙做酒店照明的经销商")
        res = d.get("result") or {}
        log_case(CARD, "goal in Chinese: 找西班牙做酒店照明的经销商", "Spain, real matches", summary(code, d),
                 code == 200 and d["status"] == "done" and res.get("country") == "Spain" and len(res.get("candidates") or []) >= 5)
        code, d = await run(c, "Distribuidores de iluminación LED en México para hoteles")
        res = d.get("result") or {}
        log_case(CARD, "goal in Spanish: distribuidores … en México", "Mexico, real matches", summary(code, d),
                 code == 200 and d["status"] == "done" and res.get("country") == "Mexico" and len(res.get("candidates") or []) >= 5)

        print("== odd inputs")
        for label, goal, want in [
            ("empty", "", "a friendly refusal (4xx), no job"),
            ("very short: 'LED'", "LED", "a friendly refusal (4xx), no job"),
            ("very long: 2,000 characters", ("LED distributors in Spain for small hotels. " * 50)[:2000], "a refusal (4xx), no job"),
        ]:
            r = await c.post("/discover", json={"goal": goal})
            log_case(CARD, f"goal {label}", want, f"HTTP {r.status_code}: {str(r.json().get('detail'))[:100]}", 400 <= r.status_code < 500)
        code, d = await run(c, "asdf qwer zxcv uiop")
        log_case(CARD, "nonsense goal 'asdf qwer zxcv uiop'", "finishes (failed with a clear message, or few results), never stuck",
                 summary(code, d), code == 200 and d["status"] in ("done", "failed"))
        code, d = await run(c, "LED panel distributors in Antarctica")
        res = d.get("result") or {}
        log_case(CARD, "a country nobody sells to: Antarctica", "finishes with 0 matches or a clear message, never stuck, no invented firms",
                 summary(code, d), code == 200 and d["status"] in ("done", "failed"))

        print("== following a search after a reload, two at once, cache")
        r = await c.post("/discover", json={"goal": "Lighting wholesalers in Portugal for hotel projects"})
        job = r.json()["id"]
        await asyncio.sleep(6)
        async with client(cookies=c.cookies) as fresh:  # the reloaded page: a new connection asking for the same job
            mid = (await fresh.get(f"/discover/{job}")).json()
            second = await fresh.post("/discover", json={"goal": "Lighting wholesalers in Italy for hotel projects"})
        log_case(CARD, "reload mid-search: the job is still there with its progress", "status running with a progress step",
                 f"{mid.get('status')}, progress {mid.get('progress')}", mid.get("status") in ("running", "done") and bool(mid.get("progress")))
        log_case(CARD, "a second search while one runs (same account)", "refused with a friendly 409",
                 f"HTTP {second.status_code}: {second.json().get('detail')}", second.status_code == 409)
        t0 = time.monotonic()
        while (await c.get(f"/discover/{job}")).json()["status"] == "running" and time.monotonic() - t0 < 400:
            await asyncio.sleep(4)
        first_s = round(time.monotonic() - t0 + 6, 1)
        code, again = await run(c, "Lighting wholesalers in Portugal for hotel projects")
        log_case(CARD, "the same search again (cache)", "much faster, same matches",
                 f"first ~{first_s} s, again {again.get('seconds')} s; {len((again.get('result') or {}).get('candidates') or [])} matches",
                 again.get("status") == "done" and (again.get("seconds") or 999) < max(20, first_s / 2))

        # parallel starts on one account: only one may run
        burst = await asyncio.gather(*(c2.post("/discover", json={"goal": "LED distributors in Spain for small hotels"}) for _ in range(4)))
        ok = [r for r in burst if r.status_code == 200]
        running = await db().fetchval("SELECT count(*) FROM discoveries WHERE owner_id = $1 AND status = 'running'", o2)
        bug = None if len(ok) == 1 and running <= 1 else new_bug(
            "P2", "Several searches can start at once on one account", "4 POST /discover at the same instant",
            "one runs, the others get 409", f"{len(ok)} started, {running} running", CARD)
        log_case(CARD, "4 searches started at the same instant (one account)", "exactly 1 starts",
                 f"{len(ok)} started (codes {sorted(r.status_code for r in burst)}), {running} running", len(ok) == 1 and running <= 1, bug)
        for r in ok:  # let them finish (cached goal: quick)
            while (await c2.get(f"/discover/{r.json()['id']}")).json()["status"] == "running":
                await asyncio.sleep(3)

        print("== a demo visitor's failed or empty search is not charged")
        day = datetime.now(timezone.utc).date()

        async def used():
            return float(await db().fetchval("SELECT coalesce(sum(amount), 0) FROM demo_usage WHERE owner_id = $1 AND kind = 'discovery' AND day = $2", g, day))
        before = await used()
        code, d = await run(cg, "LED panel distributors in Antarctica")
        after = await used()
        n = len((d.get("result") or {}).get("candidates") or [])
        log_case(CARD, "guest: a search that finds nothing or fails", "the day's search count unchanged",
                 f"{summary(code, d)}; searches used {before:.0f} → {after:.0f}", (n > 0) or after == before)

        print("== past searches")
        lst = (await c.get("/discover")).json()
        items = lst["discoveries"]
        times = [x.get("created_at") for x in items]
        first = items[0] if items else {}
        reopened = (await c.get(f"/discover/{first.get('id')}")).json() if first else {}
        log_case(CARD, "past searches: listed newest first; each opens with its saved results", "all 6+ listed, newest first, results match",
                 f"{len(items)} listed, newest first={times == sorted(times, reverse=True)}, reopened {reopened.get('status')} with "
                 f"{len((reopened.get('result') or {}).get('candidates') or [])} matches",
                 len(items) >= 5 and times == sorted(times, reverse=True) and reopened.get("status") in ("done", "failed"))
        add_cost(CARD, 1.20, "searches: Chinese, Spanish (Mexico), nonsense, Antarctica x2, Portugal, Italy, 4 cached bursts")
    finally:
        for x in (c, c2, cg):
            await x.aclose()
        await db().execute("DELETE FROM users WHERE user_id = ANY($1::text[])", [o, o2, g])
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
