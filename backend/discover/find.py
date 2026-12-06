"""Candidate finder: a goal in plain words -> real companies with websites.

find_candidates(goal, profile):
  1. The AI turns the goal + the owner's profile into 2-3 web search questions (local-language
     product words, buyer types, the country).
  2. The searches run in parallel (each takes ~20-30 s).
  3. The AI pulls the companies out of the answers; we drop directories and marketplaces,
     merge duplicates by website domain, and check each homepage actually loads.
"""
import asyncio
import logging
from typing import Literal, Optional

from pydantic import BaseModel

import ai
from company_profile import Profile
from research import cache_get, cache_put, clean_url, domain, fetch_page, page_ok, web_search

logger = logging.getLogger("bridge.discover")

MIN_CANDIDATES = 8
MAX_CANDIDATES = 12
PAGE_CONCURRENCY = 6

# Listings, marketplaces, social networks and company registries are sources, never candidates.
NOT_COMPANIES = (
    "tradekey.", "alibaba.", "aliexpress.", "made-in-china.", "globalsources.", "europages.", "kompass.",
    "indiamart.", "tradeindia.", "exporthub.", "go4worldbusiness.", "ec21.", "dhgate.", "amazon.", "ebay.",
    "etsy.", "facebook.", "instagram.", "linkedin.", "twitter.", "x.com", "youtube.", "tiktok.", "pinterest.",
    "wikipedia.", "yelp.", "tripadvisor.", "google.", "bing.", "yellowpages.", "paginasamarillas.",
    "infoempresa.", "einforma.", "axesor.", "empresia.", "infocif.", "dnb.", "opencorporates.", "bloomberg.",
    "crunchbase.", "zoominfo.", "thomasnet.", "volza.", "importyeti.", "panjiva.", "zhihu.", "baidu.", "sohu.",
    "media.s-bol.", "issuu.", "scribd.", "slideshare.", "medium.", "reddit.", "quora.",
)


class SearchPlan(BaseModel):
    country: str
    buyer_types: list[str]
    queries: list[str]
    problem: str = ""     # set when the goal can't become a buyer search (nonsense, a place with no market)
    problem_zh: str = ""


class GoalProblem(ValueError):
    """The goal can't become a search (nonsense, a place with no market): fail fast with this message."""
    def __init__(self, message: str, message_zh: str = ""):
        super().__init__(message)
        self.message_zh = message_zh


class FoundCompany(BaseModel):
    name: str
    website: str
    country: str
    city: str
    kind: Literal["distributor", "wholesaler", "importer", "retailer", "installer", "manufacturer", "other"]
    note: str  # one line on what they do, from the search results
    evidence_urls: list[str]


class FoundCompanies(BaseModel):
    companies: list[FoundCompany]


PLAN = """You plan web searches that find real B2B buyers for a Chinese exporter.
Given the owner's profile and their goal, return:
- country: the target country (English name).
- buyer_types: the kinds of companies to find (e.g. lighting distributors, electrical wholesalers).
- queries: 3 different web search requests. Each asks for a list of 6-10 real companies based in that
  country, WITH their official websites and cities. Vary them: one in English, one using product and
  trade words in the country's main language, and one aimed at a niche from the goal (e.g. contract or
  hotel lighting DISTRIBUTORS and installers). Always ask for companies that resell or install products
  (distributors, wholesalers, importers, installers), not brands or manufacturers.
  Ask for companies' own websites, not directories or marketplaces.
- problem: "" normally. If the goal is not understandable as a request for buyers (random letters, unrelated
  text), or names a place where no businesses could buy (e.g. Antarctica, the Moon), write one short sentence
  saying so and suggesting how to phrase it, leave queries empty, and give problem_zh in Simplified Chinese.
  NEVER replace a country the goal names with a different one. If the goal names no country at all, use the
  owner's first target country and say which in buyer_types' first item ("(country from your profile)")."""

EXTRACT = """From these web search answers, list every real company that could BUY from the owner
(distributors, wholesalers, importers, retailers, installers, contractors). For each:
- name, website (the company's OWN homepage, not a directory, marketplace, PDF or social page),
- country, city ("" if unknown), a one-line note on what they do (from the answers),
- kind: "manufacturer" for any brand or maker of its own lighting (they are competitors, not buyers),
  even if it also sells to hotels; otherwise distributor / wholesaler / importer / retailer / installer / other,
- evidence_urls: the source URLs that mention them.
Skip directories, marketplaces, media, government bodies and the owner's competitors that only manufacture.
Never invent a company or a website that is not in the answers."""


def _is_directory(url: str) -> bool:
    d = domain(url)
    return any(d.startswith(x) or f".{x}" in f".{d}" for x in NOT_COMPANIES)


def _homepage(url: str) -> str:
    url = clean_url(url.strip())
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    return f"https://{domain(url)}/"


async def plan_searches(goal: str, profile: Profile) -> SearchPlan:
    # Cached per goal + profile, so running the same goal again reuses the same (cached) web searches.
    request = f"plan-v2\n{goal.strip().lower()}\n{profile.summary()}"  # v2: plans can now report a problem
    if (hit := await cache_get("search_plan", request)) is not None:
        return SearchPlan(**hit)
    plan = await ai.ask_json(PLAN, f"{profile.summary()}\n\nGoal: {goal}", SearchPlan)
    plan = plan.model_copy(update={"queries": [q for q in plan.queries if q.strip()][:3]})
    await cache_put("search_plan", request, plan.model_dump())
    return plan


async def find_candidates(goal: str, profile: Profile, on_progress=None) -> dict:
    """{plan, candidates: [...], searches: [...]} with 8-12 candidates when the web has them."""
    async def progress(text):
        if on_progress:
            await on_progress(text)

    await progress("Planning searches")
    plan = await plan_searches(goal, profile)
    if plan.problem or not plan.queries:
        raise GoalProblem(plan.problem or "This doesn't look like a search for buyers. Try e.g. "
                          "'LED distributors in Spain for small hotels'.", plan.problem_zh or "看起来不像是在找买家。可以试试："
                          "“西班牙面向小型酒店的 LED 经销商”。")
    await progress(f"Searching the web ({len(plan.queries)} searches)")
    results = await asyncio.gather(*(web_search(q) for q in plan.queries), return_exceptions=True)
    searches = [{"query": q, **r} for q, r in zip(plan.queries, results) if isinstance(r, dict)]
    for q, r in zip(plan.queries, results):
        if not isinstance(r, dict):
            logger.warning(f"web search failed: {q[:60]}: {r}")
    if not searches:
        raise ai.AIError("All web searches failed")

    await progress("Picking out companies")
    material = "\n\n".join(
        f"SEARCH: {s['query']}\nANSWER:\n{s['answer']}\nSOURCES:\n" + "\n".join(f"- {x['title']}: {x['url']}" for x in s["sources"])
        for s in searches)
    found = await ai.ask_json(EXTRACT, f"Owner:\n{profile.summary()}\n\nTarget country: {plan.country}\n\n{material}",
                              FoundCompanies)

    merged: dict[str, dict] = {}
    for c in found.companies:
        if not c.website or _is_directory(c.website) or c.kind == "manufacturer":
            continue
        home = _homepage(c.website)
        key = domain(home)
        evidence = [clean_url(u) for u in c.evidence_urls if u]
        if key in merged:
            merged[key]["evidence_urls"] = list(dict.fromkeys(merged[key]["evidence_urls"] + evidence))
            continue
        merged[key] = {"name": c.name.strip(), "website": home, "domain": key, "country": c.country or plan.country,
                       "city": c.city, "kind": c.kind, "note": c.note, "evidence_urls": evidence}

    await progress(f"Checking {len(merged)} websites")
    sem = asyncio.Semaphore(PAGE_CONCURRENCY)

    async def check(c):
        async with sem:
            page = await fetch_page(c["website"])
        c["website_ok"] = page_ok(page)
        c["website_title"] = page.get("title", "")
        if page.get("final_url"):
            c["website"] = page["final_url"]
        return c

    checked = await asyncio.gather(*(check(c) for c in merged.values()))
    working = [c for c in checked if c["website_ok"]]
    # Prefer working sites; fall back to unreadable ones only to reach the minimum.
    candidates = (working + [c for c in checked if not c["website_ok"]])[:MAX_CANDIDATES] \
        if len(working) < MIN_CANDIDATES else working[:MAX_CANDIDATES]
    logger.info(f"find_candidates '{goal[:60]}': {len(found.companies)} named, {len(merged)} unique, "
                f"{len(working)} working sites, returning {len(candidates)}")
    return {"plan": plan.model_dump(), "candidates": candidates,
            "searches": [{"query": s["query"], "sources": s["sources"]} for s in searches]}


async def find_for(goal: str, profile: Optional[Profile]) -> dict:
    if profile is None or not profile.company_name:
        raise ValueError("Fill in your company profile in Settings first")
    return await find_candidates(goal, profile)
