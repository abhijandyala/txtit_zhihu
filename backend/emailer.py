import os
import re
import ipaddress
from html import escape
from html.parser import HTMLParser
from urllib.parse import urlparse
import httpx
from core import logger

EMAIL_BASE_URL = "https://integrations.emergentagent.com"
EMAIL_KEY = os.environ["EMERGENT_EMAIL_KEY"]
EMAIL_FROM_NAME = os.environ["EMAIL_FROM_NAME"]
EMAIL_REPLY_TO = os.environ.get("EMAIL_REPLY_TO")

_SHORTENERS = ("bit.ly", "tinyurl.com", "t.co", "is.gd", "cutt.ly", "goo.gl", "rebrand.ly")
_CRED_ASK = ("reply with your password", "reply with the code", "send your password", "cvv",
             "send us your password", "enter your password below", "confirm your card number",
             "your full card number", "seed phrase", "recovery phrase", "verify your card",
             "social security number", "confirm your bank details")
_HOSTISH = re.compile(r"\b(?:https?://)?((?:[a-z0-9-]+\.)+[a-z]{2,})", re.I)


def _host_ok(host: str) -> bool:
    if not host or "xn--" in host:
        return False
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        pass
    return not any(host == s or host.endswith("." + s) for s in _SHORTENERS)


def _same_site(shown: str, real: str) -> bool:
    return shown == real or real.endswith("." + shown) or shown.endswith("." + real)


class _EmailScan(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.urls, self.anchors = set(), [], []
        self._href, self._text = None, []

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag.lower())
        self.urls += [v for k, v in attrs if k.lower() in ("href", "src") and v]
        if tag.lower() == "a":
            self._href = dict((k.lower(), v) for k, v in attrs).get("href")
            self._text = []

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "a" and self._href is not None:
            self.anchors.append((self._href, "".join(self._text)))
            self._href, self._text = None, []


def _assert_safe_email(subject: str, html: str) -> None:
    scan = _EmailScan()
    scan.feed(html)
    if scan.tags & {"form", "input", "textarea", "select"}:
        raise ValueError("No forms or input fields in email (G2)")
    body = f"{subject}\n{html}".lower()
    for p in _CRED_ASK:
        if p in body:
            raise ValueError(f"Email asks the recipient for credentials: {p!r} (G2)")
    for url in scan.urls:
        low = url.strip().lower()
        if low.startswith(("mailto:", "tel:", "cid:", "#")):
            continue
        if not low.startswith("https://"):
            raise ValueError(f"Email links/assets must be absolute https: {url!r} (G3)")
        host = urlparse(low).hostname or ""
        if not _host_ok(host) or urlparse(low).username is not None:
            raise ValueError(f"Shortened, numeric-host or credential-bearing URL: {url!r} (G3)")
    for href, text in scan.anchors:
        real = urlparse(href.strip().lower()).hostname or ""
        if not real:
            continue
        for m in _HOSTISH.finditer(text):
            if not _same_site(m.group(1).lower(), real):
                raise ValueError(f"Anchor text {m.group(1)!r} != real link host {real!r} (G3)")


class EmailError(Exception):
    pass


async def send_email(*, to: str, subject: str, html: str) -> str:
    _assert_safe_email(subject, html)
    payload = {"to": [to], "subject": subject, "html": html, "from_name": EMAIL_FROM_NAME}
    if EMAIL_REPLY_TO:
        payload["contact_email"] = EMAIL_REPLY_TO
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(f"{EMAIL_BASE_URL}/api/v1/email/send",
                                     headers={"X-Email-Key": EMAIL_KEY}, json=payload)
        resp.raise_for_status()
        return resp.json().get("id") or ""
    except httpx.HTTPStatusError as e:
        try:
            body = e.response.json()
        except ValueError:
            body = {}
        code = body.get("code", "")
        if code in ("insufficient_credits", "integration_disabled", "daily_limit_reached"):
            logger.warning(f"Email paused: {code} ({e.response.status_code}): {body.get('message', '')}")
            raise EmailError(f"Email paused: {code}")
        logger.error(f"Email send failed: {e.response.status_code} {e.response.text}")
        raise EmailError(f"Email send failed: {e.response.status_code}")
    except httpx.HTTPError as e:
        logger.error(f"Email send error: {e}")
        raise EmailError(f"Email send error: {e}")


def welcome_email(owner_name: str, business_name: str, assistant_name: str) -> tuple[str, str]:
    brand = escape(EMAIL_FROM_NAME)
    name = escape(owner_name or "there")
    biz = escape(business_name or "your business")
    ast = escape(assistant_name or "Ava")
    subject = f"Welcome to {EMAIL_FROM_NAME}, {owner_name or 'there'}"
    html = (
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#F8FAFC">'
        '<tr><td style="padding:32px 16px">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
        'style="max-width:560px;margin:0 auto;background:#ffffff;border:1px solid #E2E8F0;border-radius:16px">'
        '<tr><td style="padding:32px;font-family:Arial,Helvetica,sans-serif;color:#0F172A">'
        f'<p style="font-size:13px;font-weight:bold;letter-spacing:1px;color:#0D9488;margin:0 0 12px">{brand.upper()}</p>'
        f'<h1 style="font-size:24px;margin:0 0 16px">Welcome aboard, {name}.</h1>'
        f'<p style="font-size:15px;line-height:24px;color:#475569;margin:0 0 16px">'
        f'Thanks for setting up {biz}. Your assistant, {ast}, is ready for the next step.</p>'
        '<p style="font-size:15px;line-height:24px;color:#475569;margin:0 0 8px"><strong>What happens next</strong></p>'
        '<ol style="font-size:15px;line-height:24px;color:#475569;margin:0 0 16px;padding-left:20px">'
        f'<li>{ast} studies your website and the files you uploaded.</li>'
        f'<li>{ast} practices with pretend customers until it passes a driving test.</li>'
        '<li>Only then can you switch it on for real customers.</li></ol>'
        '<p style="font-size:15px;line-height:24px;color:#475569;margin:0">Sign back in any time to check on progress.</p>'
        '</td></tr><tr><td style="padding:16px 32px;border-top:1px solid #E2E8F0;font-family:Arial,Helvetica,sans-serif;'
        f'font-size:12px;color:#94A3B8">Sent by {brand}. We never ask for your password or card details by email.</td></tr>'
        '</table></td></tr></table>'
    )
    return subject, html
