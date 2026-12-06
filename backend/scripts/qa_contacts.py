"""QA card 7.15: contacts, emails and phone numbers. Phones and emails are checked in-process; the draft "to" edit
and the Contacts list go through the QA backend (scripts/qa_env.sh).
  source scripts/qa_env.sh && cd backend && .venv/bin/python -m scripts.qa_contacts
"""
import asyncio

from scripts.qa_common import fresh_guest, log_case, new_bug

from core import close_db, init_db  # noqa: E402
from discover.contacts import _emails, clean_emails, email_kind, normalize_phone  # noqa: E402

CARD = "7.15"
# (country, as written on a website, expected E.164 or None)
PHONES = [
    ("Spain", "+34 911 23 45 67", "+34911234567"), ("Spain", "91 123 45 67", "+34911234567"),
    ("Spain", "(+34) 600 12 34 56", "+34600123456"), ("Spain", "Tel. 900 115 511 / Fax 948 189 018", "+34900115511"),
    ("Japan", "03-1234-5678", "+81312345678"), ("Japan", "+81 (0)90-1234-5678", "+819012345678"),
    ("Japan", "0120-123-456", "+81120123456"),
    ("United Arab Emirates", "+971 4 123 4567", "+97141234567"), ("United Arab Emirates", "050 123 4567", "+971501234567"),
    ("United Arab Emirates", "+971 2 055 1064 732", "+97120551064"), ("United Arab Emirates", "800 4321", "+9718004321"),
    ("Brazil", "(11) 91234-5678", "+5511912345678"), ("Brazil", "+55 21 2345-6789", "+552123456789"),
    ("Brazil", "0800 123 4567", "+558001234567"),
    ("Germany", "030 1234567", "+49301234567"), ("Germany", "+49 (0)89 123 456 78", "+498912345678"),
    ("Germany", "0049 40 1234 5678", "+494012345678"),
    ("United States", "(212) 555-0100", "+12125550100"), ("United States", "+1 212 555 0100 ext. 22", "+12125550100"),
    ("United States", "1-800-555-0100", "+18005550100"), ("United States", "212.555.0100", "+12125550100"),
    ("United Kingdom", "020 7946 0018", "+442079460018"), ("United Kingdom", "+44 (0)20 7946 0018", "+442079460018"),
    ("France", "01 23 45 67 89", "+33123456789"), ("France", "+33 6 12 34 56 78", "+33612345678"),
    ("Italy", "+39 02 1234 5678", "+390212345678"), ("Italy", "06 1234 5678", "+390612345678"),
    ("Italy", "+39 333 123 4567", "+393331234567"),
    ("Mexico", "55 1234 5678", "+525512345678"), ("Mexico", "+52 (33) 1234-5678", "+523312345678"),
    ("Saudi Arabia", "011 234 5678", "+966112345678"), ("Saudi Arabia", "+966 50 123 4567", "+966501234567"),
    ("Portugal", "+351 21 123 4567", "+351211234567"),
    ("India", "+91 98765 43210", "+919876543210"), ("India", "098765 43210", "+919876543210"),
    ("Australia", "(02) 9876 5432", "+61298765432"),
    ("South Korea", "02-1234-5678", "+82212345678"),
    ("Nigeria", "+234 803 123 4567", "+2348031234567"),
    ("Spain", "12345", None), ("Germany", "Telefon", None),
]
assert len(PHONES) == 40 and len({c for c, _, _ in PHONES}) >= 15

EMAIL_PAGES = [
    ("mailto link", {"links": [{"url": "mailto:Ventas@Iluminacion.es?subject=Hola"}], "text": ""}, "iluminacion.es",
     {"ventas@iluminacion.es"}),
    ("plain text", {"links": [], "text": "Escríbanos a info@iluminacion.es para más información."}, "iluminacion.es",
     {"info@iluminacion.es"}),
    ("obfuscated [at] [dot]", {"links": [], "text": "Kontakt: vertrieb [at] licht-weber [dot] de"}, "licht-weber.de",
     {"vertrieb@licht-weber.de"}),
    ("obfuscated (at)", {"links": [], "text": "E-Mail: info(at)licht-weber.de"}, "licht-weber.de", {"info@licht-weber.de"}),
    ("full-width ＠ (Japanese sites)", {"links": [], "text": "お問い合わせ：info＠shomei.co.jp"}, "shomei.co.jp",
     {"info@shomei.co.jp"}),
    ("junk: example, wixpress, image names", {"links": [], "text": "you@example.com 1a2b3c@sentry.wixpress.com logo@2x.png "
                                               "sales@realco.com"}, "realco.com", {"sales@realco.com"}),
    ("glued to the next word", {"links": [{"url": "mailto:info@energex.ae"}], "text": "info@energex.aefastest delivery"},
     "energex.ae", {"info@energex.ae"}),
]
KINDS = [("ventas@x.es", "role"), ("comercial@x.es", "role"), ("info@x.es", "role"), ("ana.garcia@x.es", "personal"),
         ("lopd@x.es", "privacy"), ("x.es.sales@gmail.com", "other-domain")]


async def main() -> None:
    print("== phones")
    wrong = []
    for country, raw, want in PHONES:
        got = normalize_phone(raw, country)
        if got != want:
            wrong.append(f"{country}: {raw!r} → {got} (want {want})")
    ok = len(PHONES) - len(wrong)
    bug = None if ok >= 38 else new_bug("P1", "Phone numbers normalised wrongly", "normalize_phone on 40 real-world formats",
                                        "≥ 95% right", "; ".join(wrong), CARD)
    log_case(CARD, f"normalize_phone on {len(PHONES)} formats from {len({c for c, _, _ in PHONES})} countries", "≥ 95% (38/40) right",
             f"{ok}/40" + (f"; wrong: {wrong}" if wrong else ""), ok >= 38, bug)

    print("== emails")
    for label, page, site, want in EMAIL_PAGES:
        mailto = {l["url"][7:].split("?")[0].lower() for l in page["links"] if l["url"].startswith("mailto:")}
        got = clean_emails(_emails(page), mailto, site)
        log_case(CARD, f"email extraction: {label}", sorted(want), sorted(got), got == want)
    bad = [(e, email_kind(e, "x.es"), k) for e, k in KINDS if email_kind(e, "x.es") != k]
    log_case(CARD, "email kinds: role / personal / privacy / other-domain", "all as expected", bad or "all as expected", not bad)

    print("== draft 'to' edit + contacts list")
    await init_db()
    g, c = await fresh_guest()
    try:
        thread_drafts = []
        nodes = (await c.get("/playbook/graph")).json()["nodes"]
        contacts = [n for n in nodes if n["kind"] == "contact"]
        for n in contacts:
            msgs = (await c.get(f"/outreach/threads/{n['id']}")).json()["messages"]
            thread_drafts += [m for m in msgs if m["status"] == "draft"]
        d = thread_drafts[0]
        bad_edit = await c.put(f"/outreach/messages/{d['id']}", json={"to_email": "not an email"})
        good_edit = await c.put(f"/outreach/messages/{d['id']}", json={"to_email": "compras@cliente.es"})
        log_case(CARD, "edit a draft's address: invalid / valid", "refused with a message / saved",
                 f"{bad_edit.status_code} {bad_edit.json().get('detail')!r} / {good_edit.status_code} {good_edit.json().get('real_to_email')}",
                 400 <= bad_edit.status_code < 500 and good_edit.status_code == 200 and good_edit.json().get("real_to_email") == "compras@cliente.es")
        companies = {n["id"]: n for n in nodes if n["kind"] == "company"}
        fits = sorted(((companies.get(x) or {}).get("data") or {}).get("fit_score") or 0
                      for x in [((n.get("data") or {}).get("company_id")) for n in contacts]) if contacts else []
        summary = (await c.get("/outreach/summary")).json()
        states = {("meeting " + v["meeting"]) if v.get("meeting") else ("needs reply" if v.get("needs_reply") else
                  f"last {v['last']['status']}") for v in summary["contacts"].values()}
        log_case(CARD, "Contacts: data behind the list (fit scores, per-contact state, blocked list)",
                 "fit on the companies; several states; the opted-out address blocked",
                 f"company fit scores {sorted(((n.get('data') or {}).get('fit_score') or 0) for n in companies.values())}; "
                 f"states {sorted(states)}; blocked {summary['blocked']}",
                 all(((n.get("data") or {}).get("fit_score") or 0) > 0 for n in companies.values()) and len(states) >= 2
                 and len(summary["blocked"]) >= 1)
    finally:
        await c.aclose()
        from core import db
        await db().execute("DELETE FROM users WHERE user_id = $1", g)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
