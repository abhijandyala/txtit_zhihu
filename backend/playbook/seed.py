"""Country starter notes from Zhihu: what Chinese exporters say about doing business in a country.

seed_country(owner, "Japan"):
  1. Ask Zhihu Zhida (直答) for the main things to watch when selling to buyers there.
  2. Search Zhihu for exporters' posts on the same topic (these carry the links).
  3. The AI turns both into 3-5 country lessons in English, each keeping its Chinese line
     and the Zhihu posts that back it up.
  4. Each lesson is merged like any other: if a call already taught the same thing, that
     lesson is strengthened (Zhihu confirms it); otherwise it is added as a new country lesson.
Seeding the same country again does nothing unless force=True (Zhihu answers are also cached).
"""
import hashlib
import logging
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel

import ai
import zhihu
from playbook import store
from playbook.merge import _candidates, _judge, _record

logger = logging.getLogger("bridge.playbook")

# Chinese names give much better Zhihu results than English ones.
ZH_NAMES = {
    "japan": "日本", "spain": "西班牙", "united arab emirates": "阿联酋", "uae": "阿联酋", "brazil": "巴西",
    "united states": "美国", "usa": "美国", "germany": "德国", "france": "法国", "italy": "意大利",
    "united kingdom": "英国", "uk": "英国", "mexico": "墨西哥", "saudi arabia": "沙特", "india": "印度",
    "south korea": "韩国", "korea": "韩国", "vietnam": "越南", "thailand": "泰国", "indonesia": "印尼",
    "russia": "俄罗斯", "australia": "澳大利亚", "canada": "加拿大", "turkey": "土耳其", "malaysia": "马来西亚",
    "philippines": "菲律宾", "poland": "波兰", "netherlands": "荷兰", "nigeria": "尼日利亚", "south africa": "南非",
}


class _SeedLesson(BaseModel):
    type: Literal["rule", "win"]
    text: str  # English, one action-first sentence, usable with any contact in the country
    zh: str  # the same advice in Chinese, short
    why: str  # English: what the Zhihu sources say
    sources: list[int]  # numbers of the Zhihu posts that support it


class _SeedLessons(BaseModel):
    lessons: list[_SeedLesson]


SYSTEM = """You turn Chinese exporters' experience from Zhihu (知乎) into a sales playbook for a Chinese company.
You get Zhihu Zhida's answer and a numbered list of Zhihu posts about selling to buyers in one country.
Write 3 to 5 lessons about that country's business culture that would help on the FIRST call or email
with any buyer there.
- type: "rule" (a mistake to avoid / something to do differently) or "win" (something that works).
- text: one English sentence starting with the action ("Offer...", "Avoid...", "Send..."). Specific, not "be polite".
- zh: the same advice as one short Chinese sentence.
- why: one English sentence on what the Zhihu sources say.
- sources: the numbers of the posts that support the lesson (at least one; only posts actually relevant).
Use only what the sources say. Skip advice about finding leads or marketing channels; focus on how to talk,
negotiate, schedule and follow up."""


def zh_name(country: str) -> str:
    return ZH_NAMES.get(country.strip().lower(), country.strip())


async def seed_country(owner_id: str, country: str, force: bool = False) -> dict:
    people = await store.ensure_people(owner_id, country=country)
    node = people["country"]
    if (node["data"] or {}).get("zhihu_seeded_at") and not force:
        return {"country": node["title"], "skipped": True, "created": [], "strengthened": []}

    zh = zh_name(country)
    # Zhihu may be down or Zhida's 100-a-day quota used up: use whatever answers, fail only if nothing does
    try:
        answer = await zhihu.zhida(f"做外贸时，和{zh}客户沟通、谈判和跟进有哪些常见注意事项？请列出5点，尽量具体。")
    except zhihu.ZhihuError as e:
        logger.warning(f"seed {country}: Zhida unavailable ({e}); using Zhihu posts only")
        answer = ""
    posts, seen = [], set()
    for q in (f"{zh}客户 外贸 沟通 注意事项", f"{zh}客户 谈判 文化 禁忌"):
        try:
            found = await zhihu.search(q, count=8)
        except zhihu.ZhihuError as e:
            logger.warning(f"seed {country}: Zhihu search unavailable ({e})")
            found = []
        for p in found:
            if p["url"] not in seen:
                seen.add(p["url"])
                posts.append(p)
    posts = posts[:12]
    if not answer and not posts:
        raise zhihu.ZhihuError("Zhihu isn't answering right now, so no starter notes for this country yet. Try again later.")
    degraded = not answer or not posts
    listing = "\n".join(f"[{i}] {p['title']} (👍{p['votes']}): {p['snippet'][:300]}" for i, p in enumerate(posts))

    prompt = f"Country: {country} ({zh})\n\nZhida answer:\n{answer or '(unavailable)'}\n\nZhihu posts:\n{listing or '(unavailable)'}"
    # the same Zhihu material always gives the same lessons, so a forced re-seed confirms instead of adding near-copies
    from research import cache_get, cache_put
    key = hashlib.sha256(prompt.encode()).hexdigest()
    if (hit := await cache_get("seed_lessons", key)) is not None:
        result = _SeedLessons(**hit)
    else:
        result = await ai.ask_json(SYSTEM, prompt, _SeedLessons)
        await cache_put("seed_lessons", key, result.model_dump())
    lessons = result.lessons[:5]
    vectors = await ai.embed([l.text for l in lessons])

    created, strengthened = [], []
    for lesson, vec in zip(lessons, vectors):
        refs = [posts[i] for i in dict.fromkeys(lesson.sources) if 0 <= i < len(posts)] or posts[:1]
        links = [{"title": p["title"], "url": p["url"], "votes": p["votes"], "author": p["author"]} for p in refs[:3]]
        match, relation = await _judge(_as_lesson(lesson), await _candidates(owner_id, "country", node, vec))
        if relation == "same":
            current = await store.get_node(owner_id, match["id"])
            already = any(e.get("effect") == "zhihu" for e in (current["data"] or {}).get("evidence", []))
            # Zhihu confirms a lesson once; re-seeding the same sources must not keep raising it.
            updated = current if already else await _record(owner_id, match["id"], +1, None, lesson.why, "zhihu")
            data = dict(updated["data"])
            known = {l["url"] for l in data.get("links", [])}
            links = [l for l in links if l["url"] not in known]
            data["links"] = [*data.get("links", []), *links]
            data.setdefault("zh", lesson.zh)
            strengthened.append(await store.update_node(owner_id, match["id"], data=data))
            continue
        saved = await store.create_node(
            owner_id, "lesson", lesson.text, body=lesson.why, scope="country", lesson_type=lesson.type,
            embedding=vec,
            data={"source": "zhihu", "zh": lesson.zh, "why": lesson.why, "links": links, "zhida": True,
                  "evidence": [{"interaction": None, "why": lesson.why, "effect": "zhihu"}]},
        )
        await store.add_link(owner_id, saved["id"], node["id"], "applies_to")
        created.append(saved)

    data = dict(node["data"] or {})
    data.update({"zh": zh, "zhida_answer": answer})
    if not degraded:  # seeded from partial Zhihu data: leave it unmarked so the next seed fills it in
        data["zhihu_seeded_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    await store.update_node(owner_id, node["id"], data=data)
    return {"country": node["title"], "skipped": False, "created": created, "strengthened": strengthened,
            "posts": len(posts), **({"note": "Zhihu was partly unavailable; seeded from what answered"} if degraded else {})}


def _as_lesson(l: _SeedLesson):
    from playbook.learn import Lesson
    return Lesson(type=l.type, scope="country", text=l.text, why=l.why, mood="neutral")
