"""Dev check for public contact details: run from backend/ with `.venv/bin/python -m scripts.check_contacts`.

Runs on the (cached) Spain candidates; at least half must get a public email or phone, each with its source page.
"""
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from company_profile import DEMO_PROFILE  # noqa: E402
from core import close_db, init_db  # noqa: E402
from discover.contacts import add_contacts, normalize_phone, _emails  # noqa: E402
from discover.find import find_candidates  # noqa: E402

GOAL = "LED distributors in Spain for small hotels"


async def main() -> None:
    assert normalize_phone("91 805 67 67", "Spain") == "+34918056767"
    assert normalize_phone("tel:+34 654 777 000", "Spain") == "+34654777000"
    assert normalize_phone("0034 654777000", "Spain") == "+34654777000"
    assert normalize_phone("03-1234-5678", "Japan") == "+81312345678"
    assert normalize_phone("2024", "Spain") is None
    page = {"text": "Escríbenos a ventas@acme.es o logo@2x.png", "links": [{"url": "mailto:info@acme.es?subject=hi", "text": ""}]}
    assert _emails(page) == {"ventas@acme.es", "info@acme.es"}
    print("phone + email parsing OK")

    await init_db()
    try:
        found = await find_candidates(GOAL, DEMO_PROFILE)
        t = time.monotonic()
        withc = await add_contacts(found["candidates"])
        print(f"contacts for {len(withc)} companies in {time.monotonic() - t:.0f}s\n")
        reached = 0
        for c in withc:
            k = c["contacts"]
            has = bool(k["emails"] or k["phones"])
            reached += has
            print(f"{'✓' if has else '·'} {c['name'][:40]:40} pages read: {len(k['pages_read'])}")
            for e in k["emails"][:3]:
                print(f"     {e['kind']:12} {e['value']:38} <- {e['source'][:60]}")
            for p in k["phones"][:2]:
                print(f"     {'phone':12} {p['value']:38} <- {p['source'][:60]}")
            if k["contact_page"]:
                print(f"     {'contact page':12} {k['contact_page'][:80]}")
            for p in k["people"]:
                print(f"     {'person':12} {p['name']} ({p['role']}) <- {p['source'][:50]}")
        print(f"\n{reached}/{len(withc)} have a public email or phone")
        assert reached >= len(withc) / 2, "at least half should have a public email or phone"
        for c in withc:
            for item in c["contacts"]["emails"] + c["contacts"]["phones"] + c["contacts"]["people"]:
                assert item["source"].startswith("http"), f"{c['name']}: a detail without its source page"
            assert all(p["value"].startswith("+") for p in c["contacts"]["phones"]), "phones need a country code"

        t2 = time.monotonic()
        await add_contacts(found["candidates"])
        print(f"again from cache: {time.monotonic() - t2:.2f}s")
        print("All contact checks passed")
    finally:
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
