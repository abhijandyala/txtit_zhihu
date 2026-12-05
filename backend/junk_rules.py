import re
from validation import normalize_phone

STRICT_THRESHOLD = 0.9
REAL_CONTACT_THRESHOLD = 0.97
MASH = re.compile(r"^(asdf|qwer|zxcv|jkl|sdf|fake|test|xxx|aaa|abc|none|noemail|n/?a)+\d*$")
EMAIL_RE = re.compile(r"^[^@\s]+@([^@\s]+)\.[a-z]{2,}$")


def placeholder_phone(phone: str) -> bool:
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    return (len(set(digits)) <= 1 or digits in ("1234567890", "0123456789", "9876543210")
            or digits.startswith("000") or digits[:6] == "555555")


def real_phone(phone: str) -> bool:
    return bool(phone) and normalize_phone(phone) is not None and not placeholder_phone(phone)


def real_email(email: str) -> bool:
    m = EMAIL_RE.match((email or "").lower())
    if not m:
        return False
    local, domain = email.lower().split("@", 1)[0], m.group(1).split(".")[0]
    return not (local == domain or MASH.match(local) or MASH.match(domain))


def is_junk(c: dict, score: float) -> bool:
    """Rows with a real-looking phone or email need near-certainty; everything else needs > 0.9."""
    if real_phone(c["phone"]) or real_email(c["email"]):
        return score >= REAL_CONTACT_THRESHOLD
    return score > STRICT_THRESHOLD
