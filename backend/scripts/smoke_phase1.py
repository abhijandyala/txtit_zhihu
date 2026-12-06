"""Phase 1 smoke test over the real HTTP API, as the demo user.

Run from backend/ with the server up:  .venv/bin/python -m scripts.smoke_phase1 [http://localhost:8010]
It CLEARS the demo user's playbook first, then:
  1. seeds Japan, Spain, UAE and Brazil from Zhihu
  2. adds a Japan call where the buyer was hesitant (Tanaka)
  3. briefs a second, new Japanese contact: the briefing must include what the Tanaka call taught or confirmed
  4. adds a similar Japan call (Sato): the lesson must strengthen, not duplicate
  5. exports the Obsidian vault and checks it
"""
import asyncio
import io
import json
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx  # noqa: E402

from core import close_db, db, init_db  # noqa: E402
from playbook.samples import JAPAN_HESITANT  # noqa: E402

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8010").rstrip("/") + "/api"
SATO = {
    "contact": "Hiroshi Sato", "company": "Kyoto Light Works", "country": "Japan", "channel": "call",
    "outcome": "No order yet. Wants a meeting with his team and samples first.",
    "text": ("AI: Good afternoon, Mr. Sato. This is Bridge, an AI assistant calling for Shenzhen Brightway Lighting.\n"
             "AI: If the price works, could we confirm a first order of 1,000 units this week?\n"
             "Sato: Ah... this week is difficult. In our company, decisions are made together. "
             "My manager and the engineering team must agree first.\n"
             "Sato: Samples, please, and the test reports. Then we can have a meeting with the whole team.\n"
             "AI: I'll send samples and suggest a call with your team in two weeks.\nSato: Thank you for your patience."),
}


def step(n, text):
    print(f"\n[{n}] {text}")


async def main() -> None:
    await init_db()
    await db().execute("DELETE FROM nodes WHERE owner_id = 'user_demo'")  # a clean demo user
    await close_db()

    async with httpx.AsyncClient(base_url=BASE, timeout=600) as c:
        r = await c.post("/auth/demo", params={"shared": 1})
        assert r.status_code == 200, r.text
        start = (await c.get("/playbook/graph")).json()["nodes"]
        assert [n["kind"] for n in start] in ([], ["you"]), "demo playbook should start empty (only the 'Your company' hub)"

        step(1, "Seed 4 countries from Zhihu")
        r = (await c.post("/playbook/seed-countries",
                          json={"countries": ["Japan", "Spain", "United Arab Emirates", "Brazil"]})).json()
        for res in r["results"]:
            assert "error" not in res, res
            print(f"    {res['country']}: {len(res['created'])} lessons")
            assert len(res["created"]) >= 3

        step(2, "Add a Japan call where the buyer was hesitant (Tanaka)")
        tanaka = (await c.post("/playbook/interactions", json=JAPAN_HESITANT)).json()
        print(f"    mood {tanaka['mood']}; new {len(tanaka['created'])}, strengthened {len(tanaka['strengthened'])}")
        taught = [l for l in tanaka["created"] + tanaka["strengthened"] if l["scope"] == "country"]
        assert taught, "the Tanaka call should teach or confirm a Japan country lesson"

        step(3, "Brief a second, new Japanese contact")
        b = (await c.get("/playbook/briefing", params={
            "contact": "Emi Watanabe", "company": "Fukuoka Lighting", "country": "Japan",
            "goal": "First call to introduce LED panels"})).json()
        used = [l for l in b["lessons"] if l["id"] in {t["id"] for t in taught}]
        print(f"    {len(b['lessons'])} lessons; from the Tanaka call: {[u['text'][:60] for u in used]}")
        assert used, "the briefing must include what the Tanaka call taught"

        step(4, "Add a similar Japan call (Sato): it should strengthen, not duplicate")
        before = {n["id"]: n for n in (await c.get("/playbook/graph")).json()["nodes"] if n["kind"] == "lesson"}
        sato = (await c.post("/playbook/interactions", json=SATO)).json()
        after = {n["id"]: n for n in (await c.get("/playbook/graph")).json()["nodes"] if n["kind"] == "lesson"}
        stronger = [i for i in before if after[i]["strength"] > before[i]["strength"]]
        print(f"    new {len(sato['created'])}, strengthened {len(sato['strengthened'])}: "
              f"{[(after[i]['title'][:55], after[i]['strength']) for i in stronger]}")
        assert sato["strengthened"] and stronger, "a repeated lesson must strengthen"
        assert len(after) - len(before) == len(sato["created"]), "only genuinely new lessons are added"

        step(5, "Export the Obsidian vault")
        r = await c.get("/playbook/export")
        assert r.status_code == 200 and r.headers["content-type"] == "application/zip"
        graph = (await c.get("/playbook/graph")).json()
        with tempfile.TemporaryDirectory() as tmp:
            zipfile.ZipFile(io.BytesIO(r.content)).extractall(tmp)
            Path(tmp, "graph.json").write_text(json.dumps(graph))
            proc = await asyncio.create_subprocess_exec(
                sys.executable, "-m", "scripts.check_vault", str(Path(tmp, "Bridge Playbook")), str(Path(tmp, "graph.json")),
                cwd=str(Path(__file__).resolve().parent.parent), stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
            out = (await proc.communicate())[0].decode()
            print("    " + out.strip().replace("\n", "\n    "))
            assert proc.returncode == 0, "vault check failed"

        kinds = {}
        for n in graph["nodes"]:
            kinds[n["kind"]] = kinds.get(n["kind"], 0) + 1
        print(f"\nFinal demo playbook: {kinds}, {len(graph['links'])} links")
        print("PHASE 1 SMOKE TEST PASSED")


if __name__ == "__main__":
    asyncio.run(main())
