import csv
import io
import re
from validation import normalize_phone

MAX_ROWS = 5000
ALIASES = {
    "name": {"name", "full name", "customer name", "customer", "contact name", "contact"},
    "first_name": {"first name", "firstname", "first"},
    "last_name": {"last name", "lastname", "last", "surname"},
    "phone": {"phone", "phone number", "mobile", "cell", "cell phone", "telephone", "tel"},
    "email": {"email", "e mail", "email address", "e mail address"},
    "type": {"type", "customer type", "status", "contact type"},
    "notes": {"notes", "note", "comments", "comment"},
}


def _key(h: str) -> str:
    return re.sub(r"[\s_\-]+", " ", (h or "").strip().lower())


EXPLICIT_TYPES = {
    "past_customer": {"past customer", "past", "customer", "past job", "completed", "done"},
    "open_quote": {"open quote", "quote", "quoted", "open", "lead", "estimate"},
}


def explicit_type(raw: str):
    k = _key(raw)
    return next((t for t, names in EXPLICIT_TYPES.items() if k in names), None)


def parse_contacts(text: str):
    """Returns (contacts, skipped) or None when the file can't be read."""
    try:
        rows = list(csv.reader(io.StringIO(text)))
    except csv.Error:
        return None
    if not rows:
        return None
    header = [_key(h) for h in rows[0]]
    col = {}
    for field, names in ALIASES.items():
        for i, h in enumerate(header):
            if h in names:
                col[field] = i
                break
    if not ("name" in col or "first_name" in col) or not ("phone" in col or "email" in col):
        return None

    contacts, skipped = [], 0
    for r in rows[1:]:
        if not any(c.strip() for c in r):
            continue
        if len(contacts) >= MAX_ROWS:
            skipped += 1
            continue

        def get(f):
            return r[col[f]].strip() if f in col and col[f] < len(r) else ""

        phone, email = get("phone")[:40], get("email")[:200].lower()
        if not phone and not email:
            skipped += 1
            continue
        name = get("name") or " ".join(x for x in (get("first_name"), get("last_name")) if x)
        contacts.append({
            "name": name[:120],
            "phone": phone,
            "phone_e164": normalize_phone(phone) if phone else None,
            "email": email,
            "type": explicit_type(get("type")),
            "type_raw": get("type")[:50],
            "notes": get("notes")[:1000],
            "row_index": len(contacts),
        })
    return contacts, skipped


SAMPLE_CSV = """name,phone,email,type,notes
Sarah Lopez,(408) 555-0101,sarah.lopez@example.com,past_customer,Water heater flush last spring
Dan Whitfield,(408) 555-0102,dan.w@example.com,,"Quoted $2,400 repipe, waiting on approval"
Priya Raman,(408) 555-0103,priya.r@example.com,,Fixed slow shower drain in 2024
test test,555-555-5555,,,
Tom Becker,(408) 555-0104,,open_quote,Wants estimate for tankless heater
Gloria Chen,,gloria.chen@example.com,,Sent quote for garbage disposal install. No reply yet
asdf,,asdf@asdf.com,,
Marcus Hill,(408) 555-0106,marcus.hill@example.com,open_quote,Bathroom remodel rough-in quote
Ellen Park,(408) 555-0107,ellen.park@example.com,past_customer,Annual sewer line check
Ray Dominguez,(408) 555-0108,ray.d@example.com,,Replaced leaky outdoor spigot last fall
"""
