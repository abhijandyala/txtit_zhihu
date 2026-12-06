"""Public contact details from a company's own website.

find_contacts(candidate):
  - reads the homepage, then up to MAX_PAGES same-site pages that look like contact / legal notice /
    impressum / about pages (in English, Spanish, Portuguese, German, French, Italian, Japanese romaji);
  - pulls out business emails (mailto: links and text), phone numbers (tel: links, international
    numbers, and numbers written next to "phone"/"teléfono"...), the contact page itself, and people
    the site lists with a role (only names that appear word for word on the page);
  - marks role addresses (sales@, info@, comercial@...) versus personal ones, and keeps the source URL
    of every detail (needed to tell people where we found them, Phase 3).
Only what the company publishes itself. Cached per site.
"""
import asyncio
import logging
import re
from typing import Optional

from pydantic import BaseModel

import ai
from research import cache_get, cache_put, domain, fetch_page, page_ok

logger = logging.getLogger("bridge.discover")

MAX_PAGES = 3
CONTACT_WORDS = [  # best first
    (r"\bcontact(?:o|ar|e|enos|anos|-?us|s)?\b|\bcontato\b|\bkontakt\b|\bcontatti\b|お問い合わせ|otoiawase", 5),
    (r"aviso-legal|aviso_legal|legal-notice|legal|impressum|imprint|mentions-legales|note-legali|nota-legal", 4),
    (r"about|quienes|quiénes|nosotros|empresa|sobre|company|über-uns|ueber-uns|chi-siamo|qui-sommes|equipo|team", 2),
]
ROLE_LOCALS = re.compile(
    r"^(info|sales|ventas|venta|comercial|commercial|contact|contacto|contato|hola|hello|admin|administracion|"
    r"pedidos|orders|order|export|exportacion|compras|purchasing|buying|procurement|marketing|atencion|"
    r"atencionalcliente|clientes|customers|customer|support|soporte|office|oficina|tienda|shop|proyectos|"
    r"projects|iluminacion|lighting|general|empresa|mail|correo|central|recepcion|reception|kontakt|vendas|"
    r"informacion|informacao|informaciones|consultas|enquiries|inquiries)\b", re.I)
PRIVACY_LOCALS = re.compile(r"^(lopd|rgpd|gdpr|privacy|privacidad|dpo|protecciondedatos|datos|legal|abuse)\b", re.I)
JUNK_EMAIL = re.compile(r"(example\.|sentry|wixpress|\.png|\.jpg|\.gif|\.webp|@2x|domain\.com|email\.com|"
                        r"yourcompany|tu-?email|noreply|no-reply)", re.I)
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_NEAR_WORD = re.compile(
    r"(?:tel[ée]?fono|tel\.?|telf\.?|phone|m[óo]vil|whatsapp|ll[áa]manos|call us|telefone|fon|電話)\s*[:.]?\s*"
    r"((?:\+|00)?\d[\d\s().-]{6,18}\d)", re.I)
PHONE_INTL = re.compile(r"(?<![\w/])((?:\+|00)\d{1,3}[\s.-]?\(?\d{1,4}\)?(?:[\s.-]?\d{2,4}){2,4})(?![\w/])")
CALLING_CODES = {"spain": "34", "españa": "34", "japan": "81", "united arab emirates": "971", "uae": "971",
                 "brazil": "55", "brasil": "55", "mexico": "52", "germany": "49", "france": "33", "italy": "39",
                 "portugal": "351", "united kingdom": "44", "uk": "44", "united states": "1", "usa": "1",
                 "saudi arabia": "966", "india": "91", "south korea": "82", "vietnam": "84", "thailand": "66",
                 "indonesia": "62", "australia": "61", "canada": "1", "turkey": "90", "netherlands": "31",
                 "poland": "48", "philippines": "63", "malaysia": "60", "south africa": "27", "nigeria": "234"}


class _Person(BaseModel):
    name: str
    role: str
    email: str  # "" if none listed next to them
    source: int


class _People(BaseModel):
    people: list[_Person]


PEOPLE = """List the people this company's own web pages name together with a job role
(e.g. "Ana García, Purchasing Manager", "Director comercial: Luis Pérez"). Copy names exactly as written.
Only real people with a role; skip authors of blog posts, customers, testimonials and generic team photos.
source = the number of the page where you saw them. Return an empty list if there are none."""


def contact_links(home: dict) -> list[str]:
    site = domain(home.get("final_url") or home["url"])
    scored, seen = [], set()
    for l in home.get("links", []):
        url = l["url"]
        if not url.startswith("http") or domain(url) != site:
            continue
        key = url.split("#")[0].rstrip("/")
        if key in seen or key == (home.get("final_url") or home["url"]).rstrip("/"):
            continue
        seen.add(key)
        hay = f"{url} {l['text']}".lower()
        score = max((w for pat, w in CONTACT_WORDS if re.search(pat, hay)), default=0)
        if score:
            scored.append((score - url.count("/") * 0.1, url))
    return [u for _, u in sorted(scored, reverse=True)[:MAX_PAGES]]


# National number lengths (digits after the country code) by calling code. A rule may depend on the first digits
# (mobile vs landline). Codes not listed fall back to the E.164 limit of 15 digits in all.
def _nsn_lengths(code: str, national: str) -> Optional[tuple[int, int]]:
    if code == "971":  # UAE: mobiles 5x 9 digits, landlines (2 Abu Dhabi, 4 Dubai...) 8, 800 numbers 5-8
        return (9, 9) if national.startswith("5") else (5, 8) if national.startswith("800") else (8, 8)
    if code == "81":  # Japan: 70/80/90/50 mobiles + 0120 freephone 10 or 9, landlines 9
        return (10, 10) if national[:2] in ("70", "80", "90", "50") else (9, 10)
    return {"34": (9, 9), "1": (10, 10), "44": (9, 10), "52": (10, 10), "55": (10, 11), "966": (8, 9),
            "33": (9, 9), "39": (6, 11), "49": (6, 13), "351": (9, 9), "61": (9, 9), "82": (8, 10), "84": (9, 10),
            "66": (8, 9), "62": (8, 12), "90": (10, 10), "31": (9, 9), "48": (9, 9), "63": (8, 10), "60": (8, 10),
            "27": (9, 9), "234": (8, 10), "91": (10, 10), "86": (10, 11)}.get(code)


def _split_code(digits: str) -> tuple[str, str]:
    for n in (3, 2, 1):  # longest known calling code first
        code = digits[:n]
        if code in {"971", "966", "351", "234"} or (n == 2 and code in {"34", "81", "44", "52", "55", "33", "39", "49", "61",
                                                                            "82", "84", "66", "62", "90", "31", "48", "63",
                                                                            "60", "27", "91", "86"}) or (n == 1 and code == "1"):
            return code, digits[n:]
    return "", digits


def _valid(digits: str) -> bool:
    code, national = _split_code(digits)
    if not code:
        return 8 <= len(digits) <= 15
    lo_hi = _nsn_lengths(code, national)
    return (lo_hi[0] <= len(national) <= lo_hi[1]) if lo_hi else 8 <= len(digits) <= 15


def _with_code(raw: str, country: str) -> Optional[str]:
    """Digits with the country code in front, or None."""
    raw = raw.strip()
    digits = re.sub(r"\D", "", raw)
    if re.match(r"^\D*\+", raw):  # "+34 …", "(+34) …"
        pass
    elif digits.startswith("00"):
        digits = digits[2:]
    else:
        code = CALLING_CODES.get((country or "").strip().lower())
        if not code:
            return None
        if code == "1" and len(digits) == 11 and digits.startswith("1"):
            pass  # "1-800-555-0100": the 1 is already the country code
        elif code in ("34", "39"):
            digits = code + digits  # Spain has no trunk 0; Italy keeps its 0 (+39 02 …)
        else:
            digits = code + digits.lstrip("0")
    code, national = _split_code(digits)
    if code and code != "39" and national.startswith("0"):  # "+971 (0)55 ..." style trunk zero (Italy keeps it)
        digits = code + national.lstrip("0")
    return digits


def normalize_phone(raw: str, country: str) -> Optional[str]:
    """One phone number as +<digits>, or None. When two numbers were run together (\"+971 2 055 1064 732\"),
    keep the first valid one: the longest run of whole groups from the start that has a valid length for the
    country; a single unbroken run is cut to the country's longest valid length."""
    raw = re.sub(r"^\s*tel:", "", raw or "", flags=re.I)
    # several numbers in one string: "…/…", "…, …", "… or …"
    for part in re.split(r"\s*(?:/|,|;|\||\bor\b|\bo\b|\bou\b|、)\s*", raw):
        if not re.search(r"\d", part):
            continue
        digits = _with_code(part, country)
        if not digits:
            continue
        if _valid(digits):
            return "+" + digits
        code, national = _split_code(digits)
        lo_hi = _nsn_lengths(code, national) if code else None
        if not lo_hi or len(national) < lo_hi[0]:
            continue
        # too long: try whole groups from the start (keeps "+971 2 055 1064" from "+971 2 055 1064 732")
        groups = re.findall(r"\+?\d+", part)
        for k in range(len(groups) - 1, 0, -1):
            cand = _with_code(" ".join(groups[:k]), country)
            if cand and _valid(cand):
                return "+" + cand
        if len(groups) == 1:  # one unbroken run: keep the first valid-length number
            cut = code + national[:lo_hi[1]]
            if _valid(cut):
                return "+" + cut
    return None


# common endings; a text-glued address ("info@x.aefastest", "info@x.comwrite") ends with one of these plus letters
TLDS = ("com", "net", "org", "info", "biz", "es", "jp", "ae", "br", "de", "us", "uk", "co", "fr", "it", "pt", "nl", "mx",
        "cn", "sa", "qa", "in", "kr", "vn", "th", "id", "my", "sg", "ph", "au", "za", "ng", "ru", "cl", "ar", "pl", "tr", "eg",
        "ca", "be", "ch", "at", "se", "dk", "no", "fi", "ie", "gr", "cz", "hu", "ro", "il", "tw", "hk", "nz")


def clean_emails(found: set[str], mailto: set[str], site: str) -> set[str]:
    """Undo text gluing: page text can run straight into an address ('70077-0info@x.de', 'info@x.deanfahrt')."""
    out = set()
    for e in found:
        local, _, host = e.partition("@")
        local = re.sub(r"^[\d-]+(?=[a-z])", "", local)  # phone digits stuck in front
        if site and host != site and host.startswith(site) and host[len(site):len(site) + 1].isalpha():
            host = site  # the company's own domain with a word stuck after it
        else:
            labels = host.split(".")
            last = labels[-1]
            if last not in TLDS and len(last) > 3:
                tld = next((t for t in sorted(TLDS, key=len, reverse=True) if last.startswith(t)), None)
                if tld:
                    labels[-1] = tld
                    host = ".".join(labels)
        e = f"{local}@{host}"
        if EMAIL.fullmatch(e):
            out.add(e)
    # an address that only differs from a mailto: link by extra letters in front is glued text ("enquiryinfo@")
    out = {e for e in out if e in mailto or not any(e != m and e.endswith(m) and e.split("@")[1] == m.split("@")[1] for m in mailto)}
    return out


def email_kind(e: str, site: str) -> str:
    """role (sales@, info@…) / personal (a named person at the company's domain) / other-domain / privacy."""
    local, _, host = e.partition("@")
    if PRIVACY_LOCALS.match(local):
        return "privacy"  # data-protection inboxes: never for sales outreach
    if ROLE_LOCALS.match(local):
        return "role"
    return "personal" if host.endswith(site) else "other-domain"


AT = re.compile(r"\s*[\[\(\{<]\s*(?:at|arroba|ät|chez)\s*[\]\)\}>]\s*", re.I)
DOT = re.compile(r"\s*[\[\(\{<]\s*(?:dot|punto|punkt|point|ponto)\s*[\]\)\}>]\s*", re.I)


def deobfuscate(text: str) -> str:
    """Anti-spam spellings back to plain addresses: 'info [at] x [dot] de', 'info(at)x.de', 'info＠x.co.jp'."""
    return DOT.sub(".", AT.sub("@", text.replace("＠", "@")))


def _emails(page: dict) -> set[str]:
    found = {l["url"][7:].split("?")[0] for l in page.get("links", []) if l["url"].lower().startswith("mailto:")}
    found |= set(EMAIL.findall(deobfuscate(page.get("text", ""))))
    return {e.strip(".").lower() for e in found if EMAIL.fullmatch(e.strip(".")) and not JUNK_EMAIL.search(e)}


def _phones(page: dict, country: str) -> set[str]:
    raw = [l["url"][4:] for l in page.get("links", []) if l["url"].lower().startswith("tel:")]
    text = page.get("text", "")
    raw += PHONE_NEAR_WORD.findall(text) + PHONE_INTL.findall(text)
    return {p for p in (normalize_phone(r, country) for r in raw) if p}


async def find_contacts(c: dict) -> dict:
    """{emails: [{value, kind, source}], phones: [{value, source}], contact_page, people: [...], pages_read}."""
    if (hit := await cache_get("contacts", c["domain"])) is not None:
        return hit
    home = await fetch_page(c["website"])
    if not page_ok(home):
        result = {"emails": [], "phones": [], "contact_page": None, "people": [], "pages_read": [],
                  "note": "Couldn't read their website"}
        await cache_put("contacts", c["domain"], result)
        return result
    extra_urls = contact_links(home)
    extra = [p for p in await asyncio.gather(*(fetch_page(u) for u in extra_urls)) if page_ok(p)]
    pages = [home] + extra
    site = c["domain"]

    emails, phones = {}, {}
    mailto = {l["url"][7:].split("?")[0].strip(".").lower() for p in pages for l in p.get("links", [])
              if l["url"].lower().startswith("mailto:")}
    for p in pages:
        src = p.get("final_url") or p["url"]
        for e in sorted(clean_emails(_emails(p), mailto, c["domain"])):
            emails.setdefault(e, src)
        for ph in sorted(_phones(p, c.get("country", ""))):
            phones.setdefault(ph, src)

    def kind(e: str) -> str:
        return email_kind(e, site)

    # personal addresses (a named employee's own inbox) are never kept: Bridge writes to business inboxes only
    email_list = sorted(({"value": e, "kind": kind(e), "source": s} for e, s in emails.items() if kind(e) != "personal"),
                        key=lambda x: ({"role": 0, "personal": 1, "other-domain": 2, "privacy": 3}[x["kind"]], x["value"]))
    contact_page = next(((p.get("final_url") or p["url"]).split("#")[0] for p in extra
                         if re.search(CONTACT_WORDS[0][0], (p.get("final_url") or p["url"]).lower())), None)

    people = []
    texts = [(p.get("final_url") or p["url"], p["text"][:4000]) for p in extra]
    if texts:
        listing = "\n\n".join(f"[{i}] {u}:\n{t}" for i, (u, t) in enumerate(texts))
        try:
            found = await ai.ask_json(PEOPLE, f"Company: {c['name']}\n\n{listing}", _People, model=ai.FAST_MODEL)
            for person in found.people[:5]:
                if 0 <= person.source < len(texts) and person.name.strip() and person.name in texts[person.source][1]:
                    people.append({"name": person.name.strip(), "role": person.role.strip(),
                                   "email": person.email.strip().lower() if EMAIL.fullmatch(person.email.strip()) else "",
                                   "source": texts[person.source][0]})
        except Exception as e:
            logger.warning(f"people extraction failed for {site}: {e}")

    result = {"emails": email_list[:6], "phones": [{"value": v, "source": s} for v, s in list(phones.items())[:4]],
              "contact_page": contact_page, "people": people,
              "pages_read": [p.get("final_url") or p["url"] for p in pages]}
    await cache_put("contacts", site, result)
    return result


async def add_contacts(candidates: list[dict], concurrency: int = 5) -> list[dict]:
    sem = asyncio.Semaphore(concurrency)

    async def one(c):
        async with sem:
            try:
                return {**c, "contacts": await find_contacts(c)}
            except Exception as e:
                logger.warning(f"contacts failed for {c.get('domain')}: {e}")
                return {**c, "contacts": {"emails": [], "phones": [], "contact_page": None, "people": [], "pages_read": []}}

    return list(await asyncio.gather(*(one(c) for c in candidates)))
