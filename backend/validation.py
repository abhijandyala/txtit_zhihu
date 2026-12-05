import re
from typing import Optional
from urllib.parse import urlsplit

_LABEL = re.compile(r"^(?!-)[a-z0-9-]{1,63}(?<!-)$")
_SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*://")
_NAME = re.compile(r"^[A-Za-z][A-Za-z '\-.]{0,29}$")


def _nanp_ok(ten: str) -> bool:
    return len(ten) == 10 and ten[0] in "23456789" and ten[3] in "23456789"


def normalize_phone(raw: str) -> Optional[str]:
    s = (raw or "").strip()
    if not s or not re.fullmatch(r"[\d\s()+.\-]+", s) or s.count("+") > 1 or ("+" in s and not s.startswith("+")):
        return None
    digits = re.sub(r"\D", "", s)
    if s.startswith("+"):
        if digits.startswith("1"):
            return "+" + digits if _nanp_ok(digits[1:]) and len(digits) == 11 else None
        return "+" + digits if 8 <= len(digits) <= 15 and not digits.startswith("0") else None
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    return "+1" + digits if _nanp_ok(digits) else None


def format_phone(e164: str) -> str:
    if e164.startswith("+1") and len(e164) == 12:
        d = e164[2:]
        return f"({d[:3]}) {d[3:6]}-{d[6:]}"
    return e164


def normalize_website(raw: str) -> Optional[str]:
    s = (raw or "").strip()
    if not s or re.search(r"\s", s):
        return None
    if _SCHEME.match(s):
        if not re.match(r"^https?://", s, re.I):
            return None
        s = re.sub(r"^https?://", "", s, flags=re.I)
    try:
        parts = urlsplit("https://" + s)
        port = parts.port
    except ValueError:
        return None
    host = parts.hostname or ""
    if parts.username or parts.password or port:
        return None
    labels = host.split(".")
    if len(labels) < 2 or not all(_LABEL.match(lb) for lb in labels) or not re.fullmatch(r"[a-z]{2,63}", labels[-1]):
        return None
    url = f"https://{host}{parts.path.rstrip('/')}"
    return url + (f"?{parts.query}" if parts.query else "")


def valid_assistant_name(name: str) -> bool:
    return bool(_NAME.match((name or "").strip()))
