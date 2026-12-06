"""Dev check for Card 5.4 on the demo user. Run from backend/: .venv/bin/python -m scripts.check_graph_polish [--keep]

Adds a UAE team contact saved the old way (long legal name, run-together phone +97120551064732) and a Japan lesson
written as a to-do, then checks:
  1. the "Your company" hub exists and links to every country (one connected web)
  2. the one-time fix gives the team contact a short name and the UAE phone becomes +97120551064
  3. new saves use short names (and fall back to the full name when another company has the short one)
  4. the to-do lesson is flagged; a normal country lesson is not
  5. Rewrite as advice: the suggestion drops the company name; accepting it keeps the evidence and the old wording
--keep leaves the test data for a look in the browser (run again without it to clean up).
"""
import asyncio
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import ai  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from discover.naming import team_contact_name  # noqa: E402
from playbook import store  # noqa: E402
from playbook.hub import ensure_hub  # noqa: E402
from playbook.todo import apply_rewrite, names, suggest_rewrite, todo_reason  # noqa: E402

OWNER = "user_demo"
UAE_CO = "Al Masaood Lighting Trading Co. L.L.C. (Masaood Lights)"
TODO = "Send Ishigaki Denzai a catalogue, specifications and test reports, and state whether the panels carry the PSE mark."
KEEP = "--keep" in sys.argv


async def cleanup() -> None:
    ids = [r["id"] for r in await db().fetch(
        """SELECT id FROM nodes WHERE owner_id = $1 AND (title = ANY($2::text[]) OR data->>'check' = 'polish')""",
        OWNER, [UAE_CO, f"{UAE_CO} team", "Masaood Lights team", "United Arab Emirates", TODO])]
    if ids:
        await db().execute("DELETE FROM nodes WHERE id = ANY($1::text[])", ids)


async def main() -> None:
    await init_db()
    try:
        await cleanup()
        # --- data saved the old way ---
        p = await store.ensure_people(OWNER, country="United Arab Emirates", company=UAE_CO, contact=f"{UAE_CO} team")
        await store.update_node(OWNER, p["contact"]["id"], data={"is_team": True, "phone": "+97120551064732", "check": "polish",
                                                                 "email": "info@masaood.example"})
        await store.update_node(OWNER, p["company"]["id"], data={"check": "polish"})
        japan = await store.find_by_title(OWNER, "country", "Japan") or \
            (await store.ensure_people(OWNER, country="Japan"))["country"]  # a fresh database has no Japan yet
        vec = (await ai.embed([TODO]))[0]
        todo = await store.create_node(OWNER, "lesson", TODO, body="Sato asked for documents for internal review.", scope="country",
                                       lesson_type="rule", embedding=vec, data={"check": "polish", "source": "practice",
                                                                                "evidence": [{"interaction": "x", "effect": "taught", "why": "asked"}]})
        await store.add_link(OWNER, todo["id"], japan["id"], "applies_to")

        print("[1] Your company hub")
        hub = await ensure_hub(OWNER)
        countries = {r["id"] for r in await db().fetch("SELECT id FROM nodes WHERE owner_id = $1 AND kind = 'country'", OWNER)}
        linked = {r["dst"] for r in await db().fetch("SELECT dst FROM links WHERE src = $1 AND kind = 'sells_to'", hub["id"])}
        print(f"    {hub['title']!r} links to {len(linked)}/{len(countries)} countries")
        assert countries and linked == countries
        # every node is now reachable from the hub (one connected web)
        g = await store.graph(OWNER)
        adj: dict[str, set] = {}
        for l in g["links"]:
            adj.setdefault(l["src"], set()).add(l["dst"])
            adj.setdefault(l["dst"], set()).add(l["src"])
        seen, todo_ids = {hub["id"]}, [hub["id"]]
        while todo_ids:
            for nb in adj.get(todo_ids.pop(), ()):
                if nb not in seen:
                    seen.add(nb)
                    todo_ids.append(nb)
        alone = [n["title"] for n in g["nodes"] if n["id"] not in seen]
        print(f"    reachable from the hub: {len(seen)}/{len(g['nodes'])} nodes" + (f"; not linked: {alone[:5]}" if alone else ""))
        assert len(seen) / len(g["nodes"]) > 0.9, "almost everything hangs off the hub"

        print("\n[2] the one-time contact fix")
        out = subprocess.run([sys.executable, "-m", "scripts.fix_contacts"], capture_output=True, text=True,
                             cwd=Path(__file__).resolve().parent.parent)
        print("    " + "\n    ".join(l for l in out.stdout.splitlines() if "Masaood" in l or "renamed" in l))
        c = await store.get_node(OWNER, p["contact"]["id"])
        print(f"    contact now {c['title']!r}, phone {c['data']['phone']}")
        assert c["title"] == "Masaood Lights team" and c["data"]["phone"] == "+97120551064"

        print("\n[3] new saves")
        n1 = await team_contact_name(OWNER, UAE_CO)
        n2 = await team_contact_name(OWNER, "Masaood Lights Electrical Supplies FZE")
        print(f"    same company -> {n1!r}; a different company with the same short name -> {n2!r}")
        assert n1 == "Masaood Lights team" and n2 == "Masaood Lights Electrical Supplies team"

        print("\n[4] to-do lessons")
        await store.ensure_people(OWNER, country="Japan", company="Ishigaki Denzai", contact="Sato")  # the company the to-do names
        known = await names(OWNER)
        flagged = todo_reason(await store.get_node(OWNER, todo["id"]), known)
        normal = await db().fetchrow("SELECT * FROM nodes WHERE owner_id = $1 AND kind = 'lesson' AND scope = 'country' AND id <> $2 "
                                     "AND data->>'source' = 'zhihu' LIMIT 1", OWNER, todo["id"])
        if normal is None:  # a fresh database has no seeded country yet: make one ordinary country lesson to compare
            made = await store.create_node(OWNER, "lesson", "Send the catalogue and specifications before asking for a meeting.",
                                           scope="country", lesson_type="rule", data={"source": "zhihu", "zh": "先发目录和规格书，再约会面。"})
            normal = await db().fetchrow("SELECT * FROM nodes WHERE id = $1", made["id"])
        print(f"    to-do lesson: {flagged!r}; a Zhihu country lesson: {todo_reason(dict(normal), known)!r}")
        assert flagged and "Ishigaki" in flagged and todo_reason(dict(normal), known) is None

        print("\n[5] Rewrite as advice")
        s = await suggest_rewrite(OWNER, await store.get_node(OWNER, todo["id"]))
        print(f"    suggestion: {s['text']}\n    中文: {s['zh']}\n    why: {s['why']}")
        assert "ishigaki" not in s["text"].lower() and s["zh"]
        if not KEEP:
            saved = await apply_rewrite(OWNER, await store.get_node(OWNER, todo["id"]), s["text"], s["zh"])
            print(f"    saved: title={saved['title'][:60]!r}… rewritten_from kept={saved['data']['rewritten_from'] == TODO} "
                  f"evidence kept={len(saved['data']['evidence'])} flagged now={todo_reason(saved, known)!r}")
            assert saved["data"]["rewritten_from"] == TODO and saved["data"]["evidence"] and todo_reason(saved, known) is None
        print("\nCARD 5.4 CHECK PASSED" + (" (test data kept for the browser)" if KEEP else ""))
    finally:
        if not KEEP:
            await cleanup()
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
