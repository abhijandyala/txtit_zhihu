"""Short, human names for companies, used for team contacts ("efectoLED team", not
"Prismica, S.L. (efectoLED) team"). The company node keeps the full legal name.

  "Prismica, S.L. (efectoLED)"                          -> "efectoLED"
  "Saltoki Suministros Eléctricos, S.L. (Grupo Saltoki)" -> "Grupo Saltoki"
  "Ishigaki Denzai (石垣電材株式会社)"                    -> "Ishigaki Denzai"
  "株式会社ライト"                                         -> "ライト"
  "Koei Ltd"                                             -> "Koei"
"""
import re

CJK = re.compile(r"[぀-ヿ㐀-鿿]")
LEGAL = re.compile(
    r"(,?\s*\b(s\.?\s?l\.?\s?u\.?|s\.?\s?l\.?|s\.?\s?a\.?\s?u?\.?|s\.?\s?a\.?\s?s\.?|ltda\.?|ltd\.?|limited|llc|l\.l\.c\.|inc\.?|"
    r"incorporated|corp\.?|corporation|co\.,?\s*ltd\.?|co\.?|gmbh|ag|bv|b\.v\.|nv|n\.v\.|plc|pty\.?\s*ltd\.?|k\.k\.|"
    r"kabushiki kaisha|fze|fzco|fz-llc|l\.?l\.?c\.?|est\.?|sarl|s\.r\.l\.|srl|spa|s\.p\.a\.|oy|ab|as|a/s|me|eireli)\b\.?)+\s*$",
    re.I)
JP_LEGAL = re.compile(r"^(株式会社|有限会社|合同会社)|(株式会社|有限会社|合同会社)$")
MAX = 48


def short_name(name: str) -> str:
    full = (name or "").strip()
    if not full:
        return full
    outer, inner = full, ""
    m = re.match(r"^(.*?)\s*[(（]([^()（）]+)[)）]\s*$", full)
    if m:
        outer, inner = m.group(1).strip(), m.group(2).strip()
    # a brand in brackets after a legal name wins; a CJK legal name in brackets is dropped
    if inner and not CJK.search(inner) and (LEGAL.search(outer) or "," in outer):
        base = inner
    else:
        base = outer or inner
    base = LEGAL.sub("", base).strip(" ,.-")
    base = JP_LEGAL.sub("", base).strip(" ・")
    if not base:
        base = outer or full
    return base if len(base) <= MAX else base[:MAX].rsplit(" ", 1)[0]


def team_name(company: str) -> str:
    return f"{short_name(company)} team"


async def team_contact_name(owner_id: str, company: str) -> str:
    """The short team name, unless another company's team already uses it (then the full name)."""
    from playbook import store
    short = team_name(company)
    existing = await store.find_by_title(owner_id, "contact", short)
    if existing:
        works = await store.neighbours(owner_id, existing["id"], link_kind="works_at", node_kind="company")
        if works and works[0]["title"] != company:
            return f"{company} team"
    return short
