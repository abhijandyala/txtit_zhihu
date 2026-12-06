"""Dev check for the discovery API: run from backend/ with the server up:
`.venv/bin/python -m scripts.check_discover_api [base_url] [goal]`
"""
import asyncio
import sys
import time

import httpx

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8010").rstrip("/") + "/api"
GOAL = sys.argv[2] if len(sys.argv) > 2 else "LED distributors in Spain for small hotels"


async def main() -> None:
    async with httpx.AsyncClient(base_url=BASE, timeout=60) as c:
        assert (await c.post("/discover", json={"goal": GOAL})).status_code == 401
        await c.post("/auth/demo", params={"shared": 1})
        assert (await c.post("/discover", json={"goal": "hi"})).status_code == 422

        r = await c.post("/discover", json={"goal": GOAL})
        assert r.status_code == 200, r.text
        job = r.json()["id"]
        second = await c.post("/discover", json={"goal": GOAL})
        print("second search while one runs ->", second.status_code, second.json()["detail"])
        assert second.status_code == 409

        t, last = time.monotonic(), None
        while True:
            d = (await c.get(f"/discover/{job}")).json()
            text = f"{d['progress'].get('step')}/{d['progress'].get('total')} {d['progress'].get('text')}"
            if text != last:
                print(f"  {time.monotonic() - t:5.0f}s  {d['status']:8} {text}")
                last = text
            if d["status"] != "running":
                break
            await asyncio.sleep(2)
        assert d["status"] == "done", d.get("error")
        res = d["result"]
        lens = res["lens"]
        print(f"\ndone in {time.monotonic() - t:.0f}s: {len(res['candidates'])} matches in {res['country']}; "
              f"lens: {len(lens['points']) if lens else 0} points")
        for i, m in enumerate(res["candidates"][:5]):
            k = m["contacts"]
            print(f"  {i}. {m['fit_score']:3} {m['name'][:36]:36} emails={len(k['emails'])} phones={len(k['phones'])} "
                  f"reasons={len(m['reasons'])}")

        s = (await c.post(f"/discover/{job}/save", json={"candidate_index": 0})).json()
        print("\nsaved top match ->", s)
        node = (await c.get(f"/playbook/nodes/{s['contact_id']}")).json()
        company = next(n for n in node["neighbours"] if n["kind"] == "company")
        print(f"  contact '{node['node']['title']}' ({node['node']['data'].get('role')}, {node['node']['data'].get('email')}) "
              f"works at '{company['title']}' fit {company['data'].get('fit_score')}")
        graph = (await c.get("/playbook/graph")).json()
        assert any(n["id"] == s["company_id"] for n in graph["nodes"]), "saved company should be in the web"
        again = (await c.post(f"/discover/{job}/save", json={"candidate_index": 0})).json()
        assert again["company_id"] == s["company_id"], "saving twice must not duplicate"
        d = (await c.get(f"/discover/{job}")).json()
        assert d["result"]["candidates"][0].get("saved", {}).get("contact_id") == s["contact_id"]
        b = (await c.get("/playbook/briefing", params={"contact_id": s["contact_id"]})).json()
        print(f"  briefing for the saved contact: {len(b['lessons'])} lessons ({b['country']})")
        lst = (await c.get("/discover")).json()["discoveries"]
        print(f"  past discoveries listed: {len(lst)} (latest: {lst[0]['goal']!r}, {lst[0]['matches']} matches)")
        assert (await c.get("/discover/d_nope")).status_code == 404
        assert (await c.post(f"/discover/{job}/save", json={"candidate_index": 49})).status_code == 404
        print("All discovery API checks passed")


if __name__ == "__main__":
    asyncio.run(main())
