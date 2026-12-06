"""The Chinese founder's lens: what Chinese exporters say about selling this product in this country.

market_lens(country, product):
  - Zhihu search: exporters' own posts and answers (知乎搜索)
  - Zhihu web search: market reports and news (全网搜索)
  - Zhida (知乎直答): a short brief on selling this product there
  - the AI writes 3-5 English points, each with its Chinese line and the posts behind it
Cached per country + product (Zhida allows only 100 calls a day).
"""
import asyncio
import logging

from pydantic import BaseModel

import ai
import zhihu
from playbook.seed import zh_name
from research import cache_get, cache_put

logger = logging.getLogger("bridge.discover")


class _ProductZh(BaseModel):
    zh: str  # 2-6 Chinese characters, the trade term (e.g. LED照明, LED面板灯)


class _Point(BaseModel):
    text: str  # English, one sentence
    zh: str  # the same point in Chinese
    sources: list[int]


class _Lens(BaseModel):
    headline: str  # one English sentence: the big picture for this market
    points: list[_Point]


SYSTEM = """You brief a Chinese exporter about to approach buyers in a foreign market, using what
Chinese exporters and market reports on Zhihu (知乎) say. You get Zhida's answer and numbered sources.
Return:
- headline: one English sentence with the big picture (market size or trend, if the sources give one).
- points: 3 to 5 points that change how to approach buyers there (what distributors care about,
  certifications, pricing and payment terms, competition, timing, culture). Each point:
  text = one specific English sentence; zh = the same point as one short Chinese sentence;
  sources = numbers of the sources that support it (at least one).
Use only what the material says; prefer concrete numbers and names."""


async def product_in_chinese(product: str) -> str:
    key = product.strip().lower()
    if (hit := await cache_get("product_zh", key)) is not None:
        return hit["zh"]
    r = await ai.ask_json("Give the common Chinese trade term exporters use for this product on Zhihu. "
                          "Short: 2-6 characters, may include Latin letters like LED.", product, _ProductZh,
                          model=ai.FAST_MODEL)
    await cache_put("product_zh", key, {"zh": r.zh.strip()})
    return r.zh.strip()


async def market_lens(country: str, product: str) -> dict:
    key = f"{country.strip().lower()}|{product.strip().lower()}"
    if (hit := await cache_get("lens", key)) is not None:
        return hit

    c_zh = zh_name(country)
    p_zh = await product_in_chinese(product)
    # each Zhihu source may fail on its own (outage, Zhida's daily quota): use whatever answers
    posts, web = await asyncio.gather(
        zhihu.search(f"{c_zh} {p_zh} 出口 客户 经验", count=8),
        zhihu.global_search(f"{c_zh} {p_zh} 市场 经销商 进口", count=8),
        return_exceptions=True,
    )
    posts = [] if isinstance(posts, Exception) else posts
    web = [] if isinstance(web, Exception) else web
    try:
        answer = await zhihu.zhida(
            f"中国企业向{c_zh}出口{p_zh}，开发当地经销商和进口商客户时要注意什么？市场情况如何？请列出5点，尽量具体。")
    except zhihu.ZhihuError as e:
        logger.warning(f"lens {country}: Zhida unavailable ({e})")
        answer = ""
    if not posts and not web and not answer:
        raise zhihu.ZhihuError("Zhihu isn't answering right now")
    degraded = not posts or not answer

    sources = [{**p, "kind": "zhihu"} for p in posts] + [{**w, "kind": "web"} for w in web]
    seen, uniq = set(), []
    for s in sources:
        if s["url"] and s["url"] not in seen:
            seen.add(s["url"])
            uniq.append(s)
    sources = uniq[:14]
    listing = "\n".join(f"[{i}] ({s['kind']}) {s['title']}" + (f" 👍{s['votes']}" if s.get("votes") else "")
                        + f": {s['snippet'][:280]}" for i, s in enumerate(sources))

    lens = await ai.ask_json(SYSTEM, f"Market: {country} ({c_zh}); product: {product} ({p_zh})\n\n"
                                     f"Zhida (知乎直答) answer:\n{answer}\n\nSources:\n{listing}", _Lens)

    def link(s):
        return {"title": s["title"], "url": s["url"], "source": s["kind"], "votes": s.get("votes", 0)}

    points = []
    for p in lens.points[:5]:
        refs = [sources[i] for i in dict.fromkeys(p.sources) if 0 <= i < len(sources)]
        # every point keeps at least one Zhihu link when Zhihu had posts
        if not any(r["kind"] == "zhihu" for r in refs) and posts:
            refs.append(next(s for s in sources if s["kind"] == "zhihu"))
        points.append({"text": p.text, "zh": p.zh, "links": [link(r) for r in refs[:3]]})
    if not points:  # nothing usable came back: no lens (the page hides it) rather than an empty box
        raise zhihu.ZhihuError("Zhihu had nothing usable for this market right now")
    result = {
        "country": country, "country_zh": c_zh, "product": product, "product_zh": p_zh,
        "headline": lens.headline, "points": points, "zhida_answer": answer,
        "links": [link(s) for s in sources if s["kind"] == "zhihu"][:5],
    }
    logger.info(f"market_lens {country}/{product}: {len(points)} points from {len(posts)} posts + {len(web)} web")
    if not degraded:  # a partial lens isn't kept: the next search asks Zhihu again
        await cache_put("lens", key, result)
    return result
