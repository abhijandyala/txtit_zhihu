"""One-time fix for contacts saved before Card 5.4 (safe to run again):
  - team contacts get short names ("efectoLED team"), unless another company's team already has that name
  - phone numbers are re-checked with the per-country rules (run-together numbers keep the first valid one;
    numbers that can't be valid are dropped)
Run from backend/: .venv/bin/python -m scripts.fix_contacts [--dry]
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import close_db, db, init_db  # noqa: E402
from discover.contacts import normalize_phone  # noqa: E402
from discover.naming import team_name  # noqa: E402
from playbook import store  # noqa: E402

DRY = "--dry" in sys.argv


async def country_of(owner_id: str, contact_id: str) -> str:
    return await db().fetchval(
        """SELECT coalesce(
             (SELECT k.title FROM links l JOIN nodes k ON k.id = l.dst WHERE l.src = $1 AND l.kind = 'in_country' LIMIT 1),
             (SELECT c.title FROM links l1 JOIN links l2 ON l2.src = l1.dst AND l2.kind = 'in_country' JOIN nodes c ON c.id = l2.dst
              WHERE l1.src = $1 AND l1.kind = 'works_at' LIMIT 1), '')""", contact_id) or ""


async def main() -> None:
    await init_db()
    renamed = phones = dropped = 0
    rows = await db().fetch("SELECT id, owner_id, title, data FROM nodes WHERE kind = 'contact' ORDER BY owner_id, created_at")
    for r in rows:
        d = dict(r["data"] or {})
        owner, cid = r["owner_id"], r["id"]
        changes = {}
        # short team names
        if d.get("is_team") and r["title"].endswith(" team"):
            works = await store.neighbours(owner, cid, link_kind="works_at", node_kind="company")
            company = works[0]["title"] if works else d.get("company") or r["title"][:-5]
            short = team_name(company)
            if short != r["title"]:
                clash = await store.find_by_title(owner, "contact", short)
                if not clash:
                    changes["title"] = short
                    print(f"  name: {r['title']!r} -> {short!r}")
                    renamed += 1
        # phones
        if d.get("phone"):
            fixed = normalize_phone(d["phone"], await country_of(owner, cid)) or ""
            if fixed != d["phone"]:
                print(f"  phone ({r['title']}): {d['phone']} -> {fixed or '(dropped: not a valid number)'}")
                d["phone"] = fixed
                changes["data"] = d
                phones += bool(fixed)
                dropped += not fixed
        if changes and not DRY:
            await store.update_node(owner, cid, **changes)
    # the phone lists kept on companies (from discovery)
    for r in await db().fetch("SELECT id, owner_id, title, data FROM nodes WHERE kind = 'company' AND data ? 'contacts'"):
        d = dict(r["data"])
        k = dict(d.get("contacts") or {})
        country = await db().fetchval("SELECT c.title FROM links l JOIN nodes c ON c.id = l.dst WHERE l.src = $1 AND l.kind = 'in_country' LIMIT 1", r["id"]) or ""
        new, seen = [], set()
        for p in k.get("phones") or []:
            v = normalize_phone(p.get("value", ""), country)
            if v and v not in seen:
                seen.add(v)
                new.append({**p, "value": v})
        if new != (k.get("phones") or []):
            print(f"  company phones ({r['title']}): {[p.get('value') for p in k.get('phones') or []]} -> {[p['value'] for p in new]}")
            k["phones"] = new
            d["contacts"] = k
            if not DRY:
                await store.update_node(r["owner_id"], r["id"], data=d)
    print(f"{'(dry run) ' if DRY else ''}renamed {renamed} team contacts, fixed {phones} phones, dropped {dropped} invalid phones")
    await close_db()


if __name__ == "__main__":
    asyncio.run(main())
