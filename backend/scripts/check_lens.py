"""Dev check for the market lens: run from backend/ with `.venv/bin/python -m scripts.check_lens`."""
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import close_db, db, init_db  # noqa: E402
from discover.lens import market_lens  # noqa: E402


async def main() -> None:
    await init_db()
    try:
        await db().execute("DELETE FROM research_cache WHERE kind = 'lens'")
        t = time.monotonic()
        lens = await market_lens("Spain", "Commercial LED panel lights")
        print(f"lens in {time.monotonic() - t:.0f}s: {lens['country_zh']} / {lens['product_zh']}\n")
        print(lens["headline"], "\n")
        for p in lens["points"]:
            print(f"• {p['text']}\n  {p['zh']}")
            for l in p["links"]:
                print(f"    - [{l['source']}] {l['title'][:55]} {'👍' + str(l['votes']) if l['votes'] else ''}\n      {l['url'][:95]}")
        assert 3 <= len(lens["points"]) <= 5, "3-5 points"
        assert all(p["zh"] and p["text"] for p in lens["points"])
        assert all(any(l["source"] == "zhihu" for l in p["links"]) for p in lens["points"]), "each point needs a Zhihu link"
        zhihu_urls = [l["url"] for p in lens["points"] for l in p["links"] if l["source"] == "zhihu"]
        assert all(u.startswith(("https://www.zhihu.com/", "https://zhuanlan.zhihu.com/")) for u in zhihu_urls)
        t2 = time.monotonic()
        await market_lens("Spain", "Commercial LED panel lights")
        print(f"\nagain from cache: {time.monotonic() - t2:.2f}s")
        print("All lens checks passed")
    finally:
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
