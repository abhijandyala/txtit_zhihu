"""QA card 7.8: the call rules matrix. In-process against bridge_qa (no backend, no AI calls):
  source scripts/qa_env.sh && cd backend && .venv/bin/python -m scripts.qa_call_rules

Every case calls calls.rules.may_call with a fixed "now" and checks allowed / the rule code / the next good time:
channel × guest/owner × test mode × CALL_TEST_TO × consent kind × do-not-contact × the contact's local time (09:00/18:00
edges, weekends incl. the UAE's Sat-Sun and Saudi Arabia's Fri-Sat, India's +5:30, the Madrid and New York DST weeks,
a country Bridge doesn't know). Then: every refusal has a text in both languages whose {placeholders} are all filled,
and POST /api/calls puts the rule in the X-Call-Rule header.
"""
import asyncio
import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from scripts.qa_common import ROOT, log_case, new_bug

from company_profile import DEMO_PROFILE, save_profile  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from calls.rules import may_call, phone_key  # noqa: E402
from outreach.send import block  # noqa: E402
from playbook import store  # noqa: E402

CARD = "7.8"
U = lambda *a: datetime(*a, tzinfo=timezone.utc)  # noqa: E731


def env(test: bool, test_to: str = "") -> None:
    os.environ["OUTREACH_TEST_MODE"] = "true" if test else "false"
    os.environ["CALL_TEST_TO"] = test_to


async def user(guest: bool = False) -> str:
    uid = ("user_guest_" if guest else "user_") + uuid.uuid4().hex[:12]
    await db().execute("INSERT INTO users (user_id, email, name) VALUES ($1, $2, 'QA rules')", uid, f"{uid}@qa.example")
    await save_profile(uid, DEMO_PROFILE)
    return uid


async def contact(owner: str, country: str, name: str, phone: str = "+34911000111", email: str = "") -> str:
    p = await store.ensure_people(owner, country=country, company=f"{name} Co (QA)", contact=name)
    await store.update_node(owner, p["contact"]["id"], data={"phone": phone, "email": email or f"{name.lower().replace(' ', '.')}@qa.example"})
    return p["contact"]["id"]


async def consent(owner: str, cid: str, kind: str) -> None:
    if kind in ("pending", "invited"):
        await db().execute("""INSERT INTO meetings (id, owner_id, contact_id, start_utc, end_utc, status, title, contact_tz, owner_tz, ics_uid)
                              VALUES ($1, $2, $3, now() + interval '3 days', now() + interval '3 days 30 minutes', $4, 'QA',
                                      'Europe/Madrid', 'Asia/Shanghai', $1)""", f"mt_{uuid.uuid4().hex[:10]}", owner, cid, kind)
    else:  # a reply with this intent
        await db().execute("""INSERT INTO messages (id, owner_id, contact_id, direction, status, kind, body, classification, from_email)
                              VALUES ($1, $2, $3, 'in', 'received', 'email', 'QA reply', $4, 'buyer@qa.example')""",
                           f"m_{uuid.uuid4().hex[:12]}", owner, cid, {"intent": kind})


results = []


async def case(label: str, owner: str, cid: str, channel: str, now, want_allowed: bool, want_code: str,
               want_next_utc: str | None = None) -> None:
    d = await may_call(owner, cid, channel, now=now)
    ok = d.allowed == want_allowed and d.code == want_code
    if want_next_utc:
        ok = ok and (d.next_ok_utc or "").startswith(want_next_utc)
    results.append((label, ok, d))
    actual = f"allowed={d.allowed} code={d.code}" + (f" next={d.next_ok_utc[:16]}" if d.next_ok_utc else "")
    expected = f"allowed={want_allowed} code={want_code}" + (f" next={want_next_utc}" if want_next_utc else "")
    log_case(CARD, label, expected, actual, ok)


async def main() -> None:
    await init_db()
    owners = []
    try:
        o, g = await user(), await user(guest=True)
        owners += [o, g]
        es = await contact(o, "Spain", "Lucia Martin", "+34911000111")
        tue = U(2026, 12, 8, 10, 0)  # Tue 11:00 Madrid

        print("== channels, guests, test mode")
        env(test=True, test_to="")
        gc = await contact(g, "Spain", "Guest Contact")
        for ch in ("browser", "rehearsal"):
            await case(f"{ch}: always allowed (owner)", o, es, ch, tue, True, f"always_{ch}")
            await case(f"{ch}: always allowed (guest)", g, gc, ch, tue, True, f"always_{ch}")
        await case("phone: a demo guest", g, gc, "phone", tue, False, "guest_phone")
        await case("phone, test mode, CALL_TEST_TO empty", o, es, "phone", tue, False, "test_no_phone")
        env(test=True, test_to="+1 415")
        await case("phone, test mode, CALL_TEST_TO not E.164", o, es, "phone", tue, False, "test_no_phone")
        env(test=True, test_to="+14155550123")
        await case("phone, test mode, own phone set, no consent, Saturday 03:00: rings you", o, es, "phone",
                   U(2026, 12, 12, 2, 0), True, "test_ok")
        await case("unknown channel", o, es, "fax", tue, False, "bad_channel")
        await case("not a contact id", o, "n_doesnotexist", "phone", tue, False, "no_contact")

        print("\n== do-not-contact (blocked in test mode too)")
        b1 = await contact(o, "Spain", "Blocked Email", "+34911000222", "Blocked@QA.example")
        await block(o, "blocked@qa.example", "QA")
        await case("blocked by email (case-insensitive), test mode", o, b1, "phone", tue, False, "blocked")
        b2 = await contact(o, "Spain", "Blocked Phone", "+34 911 000 333")
        await block(o, phone_key("+34911000333"), "QA")
        await case("blocked by phone number (spaces differ), test mode", o, b2, "phone", tue, False, "blocked")
        b3 = await contact(o, "Spain", "Stop From Other", "+34911000444")
        await db().execute("""INSERT INTO messages (id, owner_id, contact_id, direction, status, kind, body, classification, from_email)
                              VALUES ($1, $2, $3, 'in', 'received', 'email', 'no gracias', '{"intent":"stop"}', 'colleague@qa.example')""",
                           f"m_{uuid.uuid4().hex[:12]}", o, b3)
        await block(o, "colleague@qa.example", "QA: replied stop")
        await case("a colleague at the contact replied 'stop' from another address", o, b3, "phone", tue, False, "blocked")

        print("\n== live calls (test mode off): consent")
        env(test=False)
        for kind, allowed in (("wants_call", True), ("proposes_time", True), ("interested", False), ("question", False),
                              ("pending", True), ("invited", True)):
            cid = await contact(o, "Spain", f"Consent {kind}", "+34911000555")
            await consent(o, cid, kind)
            await case(f"consent: {kind}", o, cid, "phone", tue, allowed, "allowed" if allowed else "no_consent")
        cold = await contact(o, "Spain", "Cold Contact", "+34911000666")
        await case("consent: none (cold contact)", o, cold, "phone", tue, False, "no_consent")
        for num, label in (("", "no number"), ("12345", "not a phone number")):
            cid = await contact(o, "Spain", f"Number {label}", num)
            await consent(o, cid, "invited")
            await case(f"number: {label}", o, cid, "phone", tue, False, "no_number")

        print("\n== live calls: their working hours (consent = invited meeting)")
        async def hours(country: str, name: str, phone: str):
            cid = await contact(o, country, name, phone)
            await consent(o, cid, "invited")
            return cid
        mad = await hours("Spain", "Hours Madrid", "+34911000777")
        await case("Madrid Tue 08:59 (CET)", o, mad, "phone", U(2026, 12, 8, 7, 59), False, "outside_hours", "2026-12-08T08:00")
        await case("Madrid Tue 09:00", o, mad, "phone", U(2026, 12, 8, 8, 0), True, "allowed")
        await case("Madrid Tue 17:59", o, mad, "phone", U(2026, 12, 8, 16, 59), True, "allowed")
        await case("Madrid Tue 18:00 → Wed 09:00", o, mad, "phone", U(2026, 12, 8, 17, 0), False, "outside_hours", "2026-12-09T08:00")
        await case("Madrid Sat 11:00 → Mon 09:00", o, mad, "phone", U(2026, 12, 12, 10, 0), False, "outside_hours", "2026-12-14T08:00")
        await case("Madrid Sun 15:00 → Mon 09:00", o, mad, "phone", U(2026, 12, 13, 14, 0), False, "outside_hours", "2026-12-14T08:00")
        await case("Madrid DST week: Fri 27 Mar 09:30 CET", o, mad, "phone", U(2026, 3, 27, 8, 30), True, "allowed")
        await case("Madrid DST week: Sat 28 Mar → Mon 30 Mar 09:00 CEST (07:00 UTC)", o, mad, "phone", U(2026, 3, 28, 10, 0),
                   False, "outside_hours", "2026-03-30T07:00")
        await case("Madrid DST week: Mon 30 Mar 08:30 CEST", o, mad, "phone", U(2026, 3, 30, 6, 30), False, "outside_hours", "2026-03-30T07:00")
        await case("Madrid DST end: Mon 26 Oct 09:30 CET (08:30 UTC)", o, mad, "phone", U(2026, 10, 26, 8, 30), True, "allowed")
        ny = await hours("United States", "Hours New York", "+12125550100")
        # the US spans zones: working hours in New York AND Los Angeles = 12:00-18:00 New York time
        await case("US DST week: Mon 9 Mar 08:30 EDT → 12:00 EDT (09:00 PDT, 16:00 UTC)", o, ny, "phone", U(2026, 3, 9, 12, 30),
                   False, "outside_hours", "2026-03-09T16:00")
        await case("US DST week: Mon 9 Mar 09:30 EDT = 06:30 PDT → refused", o, ny, "phone", U(2026, 3, 9, 13, 30), False,
                   "outside_hours", "2026-03-09T16:00")
        await case("US Mon 9 Mar 12:30 EDT = 09:30 PDT", o, ny, "phone", U(2026, 3, 9, 16, 30), True, "allowed")
        await case("US Fri 6 Mar 16:30 EST = 13:30 PST", o, ny, "phone", U(2026, 3, 6, 21, 30), True, "allowed")
        await case("US Fri 6 Mar 18:30 EST → Mon 9 Mar 12:00 EDT (after the DST change)", o, ny, "phone", U(2026, 3, 6, 23, 30),
                   False, "outside_hours", "2026-03-09T16:00")
        uae = await hours("United Arab Emirates", "Hours Dubai", "+97145550100")
        await case("Dubai Fri 10:00 (UAE weekend is Sat-Sun since 2022)", o, uae, "phone", U(2026, 12, 11, 6, 0), True, "allowed")
        await case("Dubai Sat 10:00 → Mon 09:00", o, uae, "phone", U(2026, 12, 12, 6, 0), False, "outside_hours", "2026-12-14T05:00")
        ksa = await hours("Saudi Arabia", "Hours Riyadh", "+966115550100")
        await case("Riyadh Fri 10:00 (Fri-Sat weekend) → Sun 09:00", o, ksa, "phone", U(2026, 12, 11, 7, 0), False, "outside_hours", "2026-12-13T06:00")
        await case("Riyadh Sun 10:00", o, ksa, "phone", U(2026, 12, 13, 7, 0), True, "allowed")
        ind = await hours("India", "Hours Kolkata", "+912225550100")
        await case("India 08:59 IST (+5:30) → 09:00 IST", o, ind, "phone", U(2026, 12, 8, 3, 29), False, "outside_hours", "2026-12-08T03:30")
        await case("India 09:00 IST", o, ind, "phone", U(2026, 12, 8, 3, 30), True, "allowed")
        unk = await hours("Bhutan", "Hours Thimphu", "+97525550100")  # (Nepal joined Bridge's list in card 7.22)
        await case("Bhutan (+6, not in Bridge's list): live call refused, never guessed", o, unk, "phone",
                   U(2026, 12, 8, 4, 0), False, "unknown_zone")
        env(test=True, test_to="+14155550123")
        await case("Bhutan in test mode (rings your own phone): allowed", o, unk, "phone", U(2026, 12, 8, 4, 0), True, "test_ok")

        env(test=False)
        la = await hours("United States", "Buyer In Los Angeles", "+13105550100")
        await case("US buyer in Los Angeles: Tue 09:00 New York = 06:00 LA → refused until 12:00 New York",
                   o, la, "phone", U(2026, 12, 8, 14, 0), False, "outside_hours", "2026-12-08T17:00")

        print("\n== texts in both languages")
        text = (ROOT / "frontend/src/i18n/locales/calls.js").read_text(encoding="utf-8")
        half = text.index('"calls.rule.no_contact"', text.index('"calls.rule.no_contact"') + 10)
        en_part, zh_part = text[:half], text[half:]
        problems = []
        seen = {d.code: d for _, _, d in results if not d.allowed}
        for code, d in seen.items():
            for lang, part in (("en", en_part), ("zh", zh_part)):
                m = re.search(rf'"calls\.rule\.{re.escape(code)}": "([^"]*)"', part)
                if not m:
                    problems.append(f"{code}: no {lang} text")
                    continue
                need = set(re.findall(r"\{(\w+)\}", m.group(1)))
                have = {k[:-3] if k.endswith("_zh") else k for k in d.params}
                if need - have:
                    problems.append(f"{code} ({lang}): {need - have} not provided")
        log_case(CARD, f"every refusal code has en + zh text with all values ({len(seen)} codes)", "all present",
                 problems or sorted(seen), not problems)
        oh = next(d for label, _, d in results if d.code == "outside_hours")
        log_case(CARD, "outside-hours text values in Chinese", "now/next/next_ours in Chinese format",
                 f"{oh.params.get('now_zh')} → {oh.params.get('next_zh')} / {oh.params.get('next_ours_zh')}",
                 bool(re.search(r"[周月日]", oh.params.get("next_zh", ""))))

        print("\n== the API puts the rule in X-Call-Rule")
        os.environ["PUBLIC_BASE_URL"] = "https://qa.example"
        env(test=False)
        import calls_routes
        from fastapi import HTTPException
        try:
            await calls_routes.start_call(calls_routes.CallIn(contact_id=cold, channel="phone"), user={"user_id": o})
            log_case(CARD, "POST /api/calls for a cold contact", "409 + X-Call-Rule", "accepted?!", False)
        except HTTPException as e:
            rule = json.loads((e.headers or {}).get("X-Call-Rule", "null") or "null")
            log_case(CARD, "POST /api/calls for a cold contact", "409 + X-Call-Rule {code: no_consent}",
                     f"{e.status_code} {rule}", e.status_code == 409 and rule and rule["code"] == "no_consent")
        passed = sum(ok for _, ok, _ in results)
        log_case(CARD, f"matrix summary ({len(results)} may_call cases)", "all pass", f"{passed}/{len(results)}", passed == len(results))
    finally:
        env(test=True)
        if owners:
            await db().execute("DELETE FROM users WHERE user_id = ANY($1::text[])", owners)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
