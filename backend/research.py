"""Web research for discovery: search the web, read a page. Everything is cached in Postgres.

- web_search(question): OpenAI web search (Responses API). Returns the answer and the cited sources.
  Slow (about 20-30 seconds), so callers run several in parallel and the result is cached CACHE_DAYS.
- fetch_page(url): download one web page and turn it into readable text plus its links.
- clean_url(url): drop tracking parameters (utm_*, gclid, fbclid...) from a link we show or store.
"""
import asyncio
import hashlib
import ipaddress
import json
import logging
import re
import time
from html.parser import HTMLParser
from typing import Optional
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

import httpx

import ai
from core import db

logger = logging.getLogger("bridge.research")

CACHE_DAYS = 3
WEB_SEARCH_TIMEOUT_S = 150  # web search often takes 20-60 s; the default 60 s timeout plus retries cost minutes
PAGE_TIMEOUT_S = 15
PAGE_MAX_BYTES = 2_000_000
PAGE_MAX_TEXT = 20_000
PAGE_MAX_LINKS = 200
USER_AGENT = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/130.0 Safari/537.36")
TRACKING = re.compile(r"^(utm_.*|gclid|fbclid|msclkid|srsltid|mc_cid|mc_eid|_hs.*|ref_src)$", re.I)

SCHEMA = """
CREATE TABLE IF NOT EXISTS research_cache (
    key        TEXT PRIMARY KEY,
    kind       TEXT NOT NULL,
    request    TEXT NOT NULL,
    response   JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
"""


def clean_url(url: str) -> str:
    """The same link without tracking parameters (and without a trailing '?')."""
    try:
        parts = urlsplit(url.strip())
    except ValueError:
        return url
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if not TRACKING.match(k)]
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))


def domain(url: str) -> str:
    host = urlsplit(url).netloc.lower().split("@")[-1].split(":")[0]
    return host[4:] if host.startswith("www.") else host


# ---------- cache (also used by discovery for its search plans) ----------

def _key(kind: str, request: str) -> str:
    return f"{kind}:{hashlib.sha256(request.encode()).hexdigest()[:32]}"


async def cache_get(kind: str, request: str):
    return await db().fetchval(
        f"SELECT response FROM research_cache WHERE key = $1 AND created_at > now() - interval '{CACHE_DAYS} days'",
        _key(kind, request))


def _no_nul(value):
    """Postgres text/jsonb can't hold NUL characters (some web pages contain them): drop them."""
    if isinstance(value, str):
        return value.replace("\x00", "")
    if isinstance(value, dict):
        return {k: _no_nul(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_no_nul(v) for v in value]
    return value


async def cache_put(kind: str, request: str, response) -> None:
    """Caching is best-effort: a value that can't be stored never stops the search."""
    try:
        await db().execute(
            """INSERT INTO research_cache (key, kind, request, response) VALUES ($1, $2, $3, $4)
               ON CONFLICT (key) DO UPDATE SET response = EXCLUDED.response, created_at = now()""",
            _key(kind, request), kind, _no_nul(request), _no_nul(response))
    except Exception as e:
        logger.warning(f"cache_put {kind} failed: {type(e).__name__}: {str(e)[:120]}")


# ---------- web search ----------

WEB_SEARCHES_AT_ONCE = 4  # OpenAI's rate limit is per organisation: many searches at once get 429s
_web_slots = asyncio.Semaphore(WEB_SEARCHES_AT_ONCE)


async def web_search(question: str, model: str = ai.BRAIN_MODEL) -> dict:
    """{answer, sources: [{title, url}]} from OpenAI web search, cached."""
    request = json.dumps({"q": question.strip(), "m": model}, ensure_ascii=False)
    hit = await cache_get("web_search", request)
    if hit is not None:
        return hit
    started = time.monotonic()
    import guard
    await guard.before_ai()
    import openai
    async with _web_slots:
        for attempt in range(4):  # rate limited: wait and try again (5, 10, 20 s), then give up
            try:
                resp = await ai.client().with_options(timeout=WEB_SEARCH_TIMEOUT_S, max_retries=1).responses.create(
                    model=model, tools=[{"type": "web_search"}], input=question)
                break
            except openai.RateLimitError:
                if attempt == 3:
                    raise
                logger.info(f"web_search rate limited; retrying in {5 * 2 ** attempt} s")
                await asyncio.sleep(5 * 2 ** attempt)
    sources, seen = [], set()
    for item in resp.output:
        for part in getattr(item, "content", None) or []:
            for a in getattr(part, "annotations", None) or []:
                url = getattr(a, "url", None)
                if url and clean_url(url) not in seen:
                    seen.add(clean_url(url))
                    sources.append({"title": getattr(a, "title", "") or domain(url), "url": clean_url(url)})
    answer = re.sub(r"\?utm_source=openai", "", resp.output_text or "")
    usage = getattr(resp, "usage", None)
    await guard.note_spend(guard.WEB_SEARCH_USD + guard.token_cost(ai.BRAIN_MODEL, getattr(usage, "input_tokens", 0) or 0,
                                                                   getattr(usage, "output_tokens", 0) or 0))
    logger.info(f"web_search model={model} tokens_in={getattr(usage, 'input_tokens', 0)} tokens_out={getattr(usage, 'output_tokens', 0)} "
                f"{len(sources)} sources, tokens={getattr(usage, 'total_tokens', None)}, "
                f"{int((time.monotonic() - started) * 1000)}ms: {question[:80]}")
    result = {"answer": answer, "sources": sources}
    await cache_put("web_search", request, result)
    return result


# ---------- reading a page ----------

SKIP_TAGS = {"script", "style", "noscript", "svg", "template", "iframe", "head", "nav", "footer"}
BLOCK_TAGS = {"p", "div", "section", "article", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "br", "td", "address"}


class _Reader(HTMLParser):
    def __init__(self, base: str):
        super().__init__(convert_charrefs=True)
        self.base, self.title, self.text, self.links = base, "", [], []
        self._skip, self._in_title, self._href, self._anchor = 0, False, None, []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in SKIP_TAGS:
            # nav/footer still hold useful links (contact, legal notice), so only their text is skipped
            self._skip += 1
        if tag == "title":
            self._in_title = True
        if tag == "a" and a.get("href"):
            self._href, self._anchor = urljoin(self.base, a["href"]), []
        if tag in BLOCK_TAGS:
            self.text.append("\n")

    def handle_endtag(self, tag):
        if tag in SKIP_TAGS and self._skip:
            self._skip -= 1
        if tag in ("a", "span", "strong", "b", "em", "i", "label", "td", "th", "button", "small"):
            self.text.append(" ")  # "info@x.ae</a><span>Contact" must not read as "info@x.aeContact"
        if tag == "title":
            self._in_title = False
        if tag == "a" and self._href:
            if self._href.startswith(("http://", "https://", "mailto:", "tel:")):
                self.links.append({"url": self._href if self._href.startswith(("mailto:", "tel:")) else clean_url(self._href),
                                   "text": " ".join("".join(self._anchor).split())[:120]})
            self._href = None

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._href is not None:
            self._anchor.append(data)
        if not self._skip:
            self.text.append(data)


def _readable(html: str, base: str) -> dict:
    r = _Reader(base)
    try:
        r.feed(html)
    except Exception:  # broken HTML: keep what was read
        pass
    text = re.sub(r"[ \t\r\f\v]+", " ", "".join(r.text))
    text = re.sub(r"\n\s*\n+", "\n", text).strip()
    seen, links = set(), []
    for l in r.links:
        if l["url"] not in seen:
            seen.add(l["url"])
            links.append(l)
    return {"title": " ".join(r.title.split())[:200], "text": text[:PAGE_MAX_TEXT], "links": links[:PAGE_MAX_LINKS]}


async def public_address(url: str) -> bool:
    """http(s) to a public internet address only: never localhost, a private network or a cloud metadata address
    (a search result or a redirect pointing there would make the server read its own internals)."""
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return False
    try:
        addrs = [ipaddress.ip_address(parts.hostname)]
    except ValueError:
        try:
            infos = await asyncio.get_running_loop().getaddrinfo(parts.hostname, parts.port or None)
        except OSError:
            return True  # unknown name: the request will fail on its own
        addrs = [ipaddress.ip_address(i[4][0].split("%")[0]) for i in infos]
    return all(a.is_global for a in addrs)


async def _only_public(request: httpx.Request) -> None:
    if not await public_address(str(request.url)):
        raise httpx.RequestError("not a public web address", request=request)


async def fetch_page(url: str, use_cache: bool = True) -> dict:
    """{url, final_url, status, title, text, links} or {url, error}. Cached, including failures."""
    url = clean_url(url)
    if use_cache and (hit := await cache_get("page", url)) is not None:
        return hit
    started = time.monotonic()
    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=PAGE_TIMEOUT_S, event_hooks={"request": [_only_public]},
                                     headers={"User-Agent": USER_AGENT, "Accept-Language": "en,es;q=0.8,*;q=0.5"}) as c:
            async with c.stream("GET", url) as r:
                ctype = r.headers.get("content-type", "")
                if r.status_code >= 400:
                    result = {"url": url, "error": f"HTTP {r.status_code}"}
                elif "html" not in ctype and "text" not in ctype:
                    result = {"url": url, "error": f"not a web page ({ctype.split(';')[0] or 'unknown type'})"}
                else:
                    body = b""
                    async for chunk in r.aiter_bytes():
                        body += chunk
                        if len(body) > PAGE_MAX_BYTES:
                            break
                    html = body.decode(r.encoding or "utf-8", errors="replace")
                    result = {"url": url, "final_url": clean_url(str(r.url)), "status": r.status_code,
                              **_readable(html, str(r.url))}
    except (httpx.HTTPError, asyncio.TimeoutError) as e:
        result = {"url": url, "error": f"{type(e).__name__}: {str(e)[:120]}" if str(e) else type(e).__name__}
    logger.info(f"fetch_page {url} -> {result.get('error') or str(len(result['text'])) + ' chars'} "
                f"{int((time.monotonic() - started) * 1000)}ms")
    await cache_put("page", url, result)
    result = _no_nul(result)
    return result


def page_ok(page: Optional[dict]) -> bool:
    return bool(page) and not page.get("error") and len(page.get("text", "")) > 200
