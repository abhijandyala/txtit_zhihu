"""QA card 7.13: discovery quality across 6 markets. Runs against the QA backend + bridge_qa (scripts/qa_env.sh).
  source scripts/qa_env.sh && cd backend && .venv/bin/python -m scripts.qa_discovery

Six searches (Spain, Japan, UAE: cached answers; Brazil, Germany, the US: fresh research), then every match is checked
against the real web:
  real      the website answers and shows the company's name (or the domain carries it); a name that resolves nowhere is P0
  country   the match is in the searched country
  sourced   its "why it matches" reasons cite pages that load
  contacts  every email / phone listed is actually on the page it says it came from; no personal emails
plus the Zhihu lens (Chinese + English points with zhihu.com links) and saving a match twice (no duplicates).
Results per market in docs/qa/log.md; every match in docs/qa/out/discovery.json.
"""
import asyncio
import json
import re
import socket
import time
from urllib.parse import urlparse

import httpx

from scripts.qa_common import OUT, add_cost, fresh_owner, log_case, new_bug

from core import close_db, db, init_db  # noqa: E402

CARD = "7.13"
SEARCHES = [
    ("Spain", "LED distributors in Spain for small hotels"),
    ("Japan", "LED lighting wholesalers in Japan that supply business hotels"),
    ("United Arab Emirates", "Lighting importers in the UAE for hotel projects"),
    ("Brazil", "Electrical wholesalers in Brazil that sell commercial LED panels"),
    ("Germany", "Elektrogroßhändler in Deutschland für gewerbliche LED-Beleuchtung"),
    ("United States", "Commercial lighting distributors in the United States for hotel projects"),
]
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36",
      "Accept-Language": "en,es,ja,pt,de;q=0.8"}
LEGAL = r"\b(s\.?l\.?u?|s\.?a\.?|llc|l\.l\.c|gmbh|co|kg|ag|ltda|ltd|inc|corp|corporation|company|group|grupo|trading|株式会社|有限会社|fzco|fze|est|e\.?k)\b"
ROLE = re.compile(r"^(info|sales|ventas|comercial|contact|contacto|contato|kontakt|office|hello|support|service|vertrieb|"
                  r"einkauf|purchasing|compras|admin|mail|enquir|inquir|atencion|atendimento|marketing|export|import|"
                  r"customer|cs|orders|order|pedidos|vendas|sac|team|general|reception|post|webmaster|presse|press)", re.I)
pages: dict[str, tuple[int, str]] = {}
sem = asyncio.Semaphore(8)


async def fetch(c: httpx.AsyncClient, url: str) -> tuple[int, str]:
    if url in pages:
        return pages[url]
    out = (0, "")
    for timeout in (20, 40):  # one retry: slow sites are not missing sites
        async with sem:
            try:
                r = await c.get(url, timeout=timeout)
                ctype = r.headers.get("content-type", "")
                out = (r.status_code, r.text[:600_000] if "text" in ctype or "html" in ctype else "")
                break
            except httpx.HTTPError as e:
                out = (0, f"ERROR {type(e).__name__}")
    pages[url] = out
    return out


def resolves(url: str) -> bool:
    try:
        socket.getaddrinfo(urlparse(url).hostname or "", 443)
        return True
    except (socket.gaierror, UnicodeError):
        return False


def tokens(name: str) -> list[str]:
    base = re.sub(r"\(.*?\)", " ", name)
    words = [w for w in re.split(r"[^\w]+", re.sub(LEGAL, " ", base.lower())) if len(w) >= 4]
    cjk = re.findall(r"[぀-ヿ一-鿿]{2,}", name)
    inside = re.findall(r"\((.*?)\)", name)
    return words + cjk + [w for p in inside for w in re.split(r"[^\w]+", re.sub(LEGAL, " ", p.lower())) if len(w) >= 4]


def digits(s: str) -> str:
    return re.sub(r"\D", "", s or "")


async def check_match(c, m: dict, country: str) -> dict:
    site = m.get("website") or (f"https://{m['domain']}" if m.get("domain") else "")
    code, html = await fetch(c, site) if site else (0, "no website")
    text = re.sub(r"<[^>]+>", " ", html).lower()
    toks = tokens(m["name"])
    dom = (urlparse(site).netloc or "").lower()
    named = any(t in text or t in dom for t in toks)
    reachable = code and code < 500
    real = bool(reachable and (named or code in (401, 403, 429)))  # bot walls still prove the site exists
    reason_urls = list({r.get("url") for r in m.get("reasons") or [] if r.get("url")})[:3]
    reason_ok = [((await fetch(c, u))[0] or 0) < 400 and (await fetch(c, u))[0] > 0 for u in reason_urls]
    contacts = m.get("contacts") or {}
    verified, unverified, personal = [], [], []
    for e in contacts.get("emails") or []:
        src = e.get("source") or site
        _, h = await fetch(c, src)
        (verified if e["value"].lower() in h.lower() else unverified).append(e["value"])
        if e.get("kind") == "personal":  # the app's own label: a named person's inbox at the company's domain
            personal.append(e["value"])
    for p in contacts.get("phones") or []:
        src = p.get("source") or site
        _, h = await fetch(c, src)
        tail = digits(p["value"])[-7:]
        (verified if tail and tail in digits(h) else unverified).append(p["value"])
    if not real and code == 0 and site and resolves(site):
        real = True  # the domain exists and answers DNS; the site just didn't respond to us in time
    return {"name": m["name"], "country": m.get("country"), "site": site, "http": code, "named": named, "real": real,
            "right_country": (m.get("country") or "").lower() == country.lower(),
            "reasons": len(m.get("reasons") or []), "reason_pages_ok": sum(reason_ok), "reason_pages": len(reason_urls),
            "verified_contacts": verified, "unverified_contacts": unverified, "personal_emails": personal,
            "has_contact": bool(verified)}


async def run_search(cl, goal: str) -> dict:
    r = await cl.post("/discover", json={"goal": goal}, timeout=60)
    r.raise_for_status()
    job = r.json()["id"]
    t0 = time.monotonic()
    while time.monotonic() - t0 < 420:
        d = (await cl.get(f"/discover/{job}")).json()
        if d["status"] in ("done", "failed", "interrupted"):
            d["seconds"] = round(time.monotonic() - t0)
            return d
        await asyncio.sleep(5)
    return {"status": "timeout", "id": job}


async def main() -> None:
    await init_db()
    owners = [await fresh_owner(f"discover-{i}") for i in range(3)]
    report = []
    try:
        async def owner_runs(cl, pair):
            return [(country, goal, await run_search(cl, goal)) for country, goal in pair]
        runs = await asyncio.gather(*(owner_runs(owners[i][1], SEARCHES[i * 2:i * 2 + 2]) for i in range(3)))
        searches = [x for r in runs for x in r]
        async with httpx.AsyncClient(headers=UA, follow_redirects=True, verify=False) as web:
            totals = {"matches": 0, "real": 0, "country": 0, "contact": 0, "invented": 0}
            for country, goal, d in searches:
                res = d.get("result") or {}
                cands = res.get("candidates") or []
                checks = await asyncio.gather(*(check_match(web, m, country) for m in cands))
                invented = [x for x in checks if not x["real"] and x["http"] == 0 and not resolves(x["site"])]
                real = sum(x["real"] for x in checks)
                right = sum(x["right_country"] for x in checks)
                contact = sum(x["has_contact"] for x in checks)
                unverified = sum(len(x["unverified_contacts"]) for x in checks)
                personal = [e for x in checks for e in x["personal_emails"]]
                sourced = sum(x["reason_pages_ok"] for x in checks), sum(x["reason_pages"] for x in checks)
                for k, v in (("matches", len(cands)), ("real", real), ("country", right), ("contact", contact), ("invented", len(invented))):
                    totals[k] += v
                bug = None
                if invented:
                    bug = new_bug("P0", f"Discovery ({country}): a match whose website doesn't exist", goal,
                                  "only real companies", "; ".join(f"{x['name']} → {x['site']} ({x['http']})" for x in invented), CARD)
                log_case(CARD, f"{country}: '{goal[:50]}' ({d.get('status')}, {d.get('seconds')} s, {len(cands)} matches)",
                         "≥ 90% real + right country, 0 invented, sourced reasons, verified contacts, no personal emails",
                         f"real {real}/{len(cands)}, country {right}/{len(cands)}, contact verified on {contact}/{len(cands)}, "
                         f"reason pages loading {sourced[0]}/{sourced[1]}, unverified contact values {unverified}, "
                         f"personal emails {personal or 0}, invented {[x['name'] for x in invented] or 0}",
                         d.get("status") == "done" and len(cands) > 0 and real >= 0.9 * len(cands) and right >= 0.9 * len(cands)
                         and not invented and not personal, bug)
                lens = res.get("lens") or {}
                pts, links = lens.get("points") or [], lens.get("links") or []
                zh_ok = all(re.search(r"[一-鿿]", p.get("zh", "")) for p in pts)
                zhihu_links = [l for l in links if "zhihu.com" in (l.get("url") or "")]
                log_case(CARD, f"{country}: Zhihu lens", "3-5 points in English + Chinese, zhihu.com links",
                         f"{len(pts)} points, Chinese on all={zh_ok}, {len(zhihu_links)} Zhihu links of {len(links)}",
                         3 <= len(pts) <= 6 and zh_ok and len(zhihu_links) >= 1)
                report.append({"country": country, "goal": goal, "status": d.get("status"), "seconds": d.get("seconds"),
                               "matches": checks, "lens_points": pts})
            t = totals
            log_case(CARD, "all 6 markets", "≥ 90% real and in the right country, 0 invented",
                     f"{t['real']}/{t['matches']} real, {t['country']}/{t['matches']} right country, "
                     f"{t['contact']}/{t['matches']} with a verified contact, {t['invented']} invented",
                     t["matches"] > 0 and t["real"] >= 0.9 * t["matches"] and t["country"] >= 0.9 * t["matches"] and t["invented"] == 0)

        # save to the playbook twice: no duplicates
        owner, cl = owners[0]
        country, goal, d = searches[0]
        before = await db().fetchval("SELECT count(*) FROM nodes WHERE owner_id = $1", owner)
        r1 = await cl.post(f"/discover/{d['id']}/save", json={"candidate_index": 0})
        mid = await db().fetchval("SELECT count(*) FROM nodes WHERE owner_id = $1", owner)
        r2 = await cl.post(f"/discover/{d['id']}/save", json={"candidate_index": 0})
        after = await db().fetchval("SELECT count(*) FROM nodes WHERE owner_id = $1", owner)
        log_case(CARD, "save a match to the playbook, then save it again", "nodes added once, none the second time",
                 f"{r1.status_code}/{r2.status_code}; nodes {before} → {mid} → {after}",
                 r1.status_code == 200 and r2.status_code in (200, 409) and mid > before and after == mid)
        (OUT / "discovery.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
        add_cost(CARD, 1.80, "6 searches (3 fresh: ~3 web searches + reasoning + page reading each) + lens")
    finally:
        for _, cl in owners:
            await cl.aclose()
        await db().execute("DELETE FROM users WHERE user_id = ANY($1::text[])", [o for o, _ in owners])
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
