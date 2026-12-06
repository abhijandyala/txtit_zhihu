"""Dev check for research.py and zhihu.global_search: run from backend/ with `.venv/bin/python -m scripts.check_research`.

One real call of each (web search, a real distributor's website, Zhihu web search), then the same calls
again to prove they come from the cache. The question below is unique per run so the first call is real.
"""
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import zhihu  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from research import clean_url, fetch_page, page_ok, web_search  # noqa: E402


async def timed(coro):
    t = time.monotonic()
    out = await coro
    return out, time.monotonic() - t


async def main() -> None:
    assert clean_url("https://x.com/a?utm_source=openai&id=3&gclid=z#top") == "https://x.com/a?id=3#top"
    assert clean_url("https://x.com/b?utm_medium=x") == "https://x.com/b"
    print("clean_url OK")

    await init_db()
    try:
        await db().execute("DELETE FROM research_cache WHERE kind IN ('web_search', 'page', 'fit', 'contacts', 'search_plan', 'lens', 'product_zh')")  # fresh searches; other caches (the demo's warm-up) stay
        question = "Name 3 lighting distributors based in Valencia, Spain, with their websites."
        (ws, t1), = [await timed(web_search(question))]
        print(f"\nweb_search: {t1:.1f}s, {len(ws['sources'])} sources")
        print("  " + ws["answer"][:300].replace("\n", "\n  "))
        for s in ws["sources"][:4]:
            print(f"  - {s['title'][:50]} | {s['url']}")
        assert ws["sources"] and not any("utm_" in s["url"] for s in ws["sources"])
        _, t2 = await timed(web_search(question))
        print(f"  again: {t2 * 1000:.0f} ms (cache)")
        assert t2 < 1

        page, t3 = await timed(fetch_page("https://www.factorled.com/es"))
        print(f"\nfetch_page: {t3:.1f}s -> {page.get('error') or page['title']!r}, {len(page.get('text', ''))} chars, "
              f"{len(page.get('links', []))} links")
        assert page_ok(page), page.get("error")
        contactish = [l for l in page["links"] if any(w in (l["url"] + l["text"]).lower()
                                                      for w in ("contact", "aviso", "legal", "about", "empresa", "mailto:", "tel:"))]
        print("  contact/legal links found:", [l["url"] for l in contactish[:5]])
        print("  text sample:", page["text"][:200].replace("\n", " | "))
        _, t4 = await timed(fetch_page("https://www.factorled.com/es"))
        print(f"  again: {t4 * 1000:.0f} ms (cache)")
        assert t4 < 1

        bad, _ = await timed(fetch_page("https://this-domain-does-not-exist-bridge.example/"))
        print(f"\nunreachable site -> {bad['error']}")
        assert bad.get("error")

        gs, t5 = await timed(zhihu.global_search("西班牙 LED 照明 经销商 市场", count=6))
        print(f"\nzhihu.global_search: {t5:.1f}s, {len(gs)} results")
        for g in gs[:4]:
            print(f"  - {g['title'][:50]} | {g['url'][:80]}")
        assert gs
        _, t6 = await timed(zhihu.global_search("西班牙 LED 照明 经销商 市场", count=6))
        print(f"  again: {t6 * 1000:.0f} ms (cache)")
        assert t6 < 1
        print("\nAll research checks passed")
    finally:
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
