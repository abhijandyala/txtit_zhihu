"""QA card 7.22: time zones and invites. In-process against bridge_qa (fake email transport, nothing delivered).
  source scripts/qa_env.sh && cd backend && .venv/bin/python -m scripts.qa_timezones

Owner in Shanghai (09:00-21:00). Slot proposals for Madrid and New York on both sides of their DST changes, Los Angeles
(1 hour of overlap in winter, none in summer), Dubai (Sat-Sun weekend) and Riyadh (Fri-Sat), Tokyo, São Paulo,
Kolkata (+5:30) and Kathmandu (+5:45). Every slot is checked against hard-coded UTC offsets (not the app's own zone
code): inside both working days, or marked with whose hours it falls outside when the days don't meet; the English,
Chinese and local-language labels show the right day and time. Then the .ics: parsed with the icalendar library and
checked line by line (UID, UTC times, ORGANIZER, folding at 75 octets, CJK text and ; , escaped), and rendered by
macOS Quick Look (Calendar's own parser) to a PNG in docs/qa/out/. Last: a time the buyer proposed outside the
owner's hours is booked as proposed and flagged, never moved.
"""
import asyncio
import os
import re
import subprocess
import uuid
from datetime import date, datetime, timedelta, timezone

from icalendar import Calendar

from scripts.qa_common import OUT, add_cost, log_case, new_bug

from company_profile import DEMO_PROFILE, save_profile  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from outreach import schedule  # noqa: E402
from owner import today  # noqa: E402
from playbook import store  # noqa: E402

CARD = "7.22"
U = lambda *a: datetime(*a, tzinfo=timezone.utc)  # noqa: E731
H = lambda h, m=0: timedelta(hours=h, minutes=m)  # noqa: E731


def eu_dst(d: date, spring: date, autumn: date) -> timedelta:
    return H(2) if spring <= d < autumn else H(1)


def us_dst(d: date, spring: date, autumn: date, std: int) -> timedelta:
    return H(std + 1) if spring <= d < autumn else H(std)


# label, country, company city, now (UTC), expected offset(local date), weekend, zh city, local-language zone text,
# expected overlap: "full" (slots inside both days) | "short" (under 2h a day, still inside) | "none" (least-bad, marked)
CASES = [
    ("Madrid, spring DST (29 Mar)", "Spain", "", U(2026, 3, 25, 0), lambda d: eu_dst(d, date(2026, 3, 29), date(2026, 10, 25)),
     (5, 6), "马德里", "hora de Madrid", "full"),
    ("Madrid, autumn DST (25 Oct)", "Spain", "", U(2026, 10, 21, 0), lambda d: eu_dst(d, date(2026, 3, 29), date(2026, 10, 25)),
     (5, 6), "马德里", "hora de Madrid", "full"),
    ("New York, spring DST (8 Mar)", "United States", "New York", U(2026, 3, 4, 0),
     lambda d: us_dst(d, date(2026, 3, 8), date(2026, 11, 1), -5), (5, 6), "纽约", "New York time", "none"),
    ("New York, autumn DST (1 Nov)", "United States", "New York", U(2026, 10, 28, 0),
     lambda d: us_dst(d, date(2026, 3, 8), date(2026, 11, 1), -5), (5, 6), "纽约", "New York time", "none"),
    ("Los Angeles, winter (1h overlap)", "United States", "Los Angeles, CA", U(2026, 12, 7, 0),
     lambda d: us_dst(d, date(2026, 3, 8), date(2026, 11, 1), -8), (5, 6), "洛杉矶", "Los Angeles time", "short"),
    ("Los Angeles, summer (no overlap)", "United States", "Los Angeles, CA", U(2026, 6, 8, 0),
     lambda d: us_dst(d, date(2026, 3, 8), date(2026, 11, 1), -8), (5, 6), "洛杉矶", "Los Angeles time", "none"),
    ("Dubai (Sat-Sun weekend)", "United Arab Emirates", "Dubai", U(2026, 12, 9, 0), lambda d: H(4), (5, 6), "迪拜", "Dubai time", "full"),
    ("Riyadh (Fri-Sat weekend)", "Saudi Arabia", "Riyadh", U(2026, 12, 9, 0), lambda d: H(3), (4, 5), "利雅得", "", "full"),
    ("Tokyo", "Japan", "Nagoya", U(2026, 12, 7, 0), lambda d: H(9), (5, 6), "东京", "日本時間", "full"),
    ("São Paulo (no DST since 2019)", "Brazil", "São Paulo", U(2026, 12, 7, 0), lambda d: H(-3), (5, 6), "圣保罗",
     "horário de São Paulo", "short"),  # 11h apart: 09:00-10:00 there is 20:00-21:00 here
    ("Kolkata (+5:30)", "India", "Kolkata", U(2026, 12, 7, 0), lambda d: H(5, 30), (5, 6), "印度", "Kolkata time", "full"),
    ("Kathmandu (+5:45, Saturday weekend)", "Nepal", "Kathmandu", U(2026, 12, 7, 0), lambda d: H(5, 45), (5,), "加德满都",
     "Kathmandu time", "full"),
]
EN_DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
ZH_DAYS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]


def hm(t: datetime) -> str:
    return f"{t:%H:%M}"


def check_slot(s: dict, off, weekend, zh_city: str, local_zone: str, expect: str) -> list[str]:
    """Problems with one slot, from fixed offsets (not zoneinfo)."""
    p = []
    utc = datetime.fromisoformat(s["start_utc"])
    end = utc + timedelta(minutes=s["minutes"])
    # the local date decides the offset; offsets only change at night, so the UTC-shifted date is safe here
    their = (utc + off((utc + H(0)).date())).replace(tzinfo=None)
    their = (utc + off(their.date())).replace(tzinfo=None)
    their_end = their + timedelta(minutes=s["minutes"])
    ours = (utc + H(8)).replace(tzinfo=None)
    ours_end = (end + H(8)).replace(tzinfo=None)
    if their.weekday() in weekend:
        p.append(f"on their weekend ({EN_DAYS[their.weekday()]})")
    in_theirs = hm(their) >= "09:00" and hm(their_end) <= "18:00" and their.date() == their_end.date()
    in_ours = hm(ours) >= "09:00" and hm(ours_end) <= "21:00" and ours.date() == ours_end.date()
    flag = s.get("outside_for") or ""
    if not in_theirs and flag not in ("them", "both"):
        p.append(f"outside their hours unmarked ({hm(their)})")
    if not in_ours and flag not in ("you", "both"):
        p.append(f"outside our hours unmarked ({hm(ours)})")
    if flag and in_theirs and in_ours:
        p.append(f"marked '{flag}' but inside both")
    if expect != "none" and flag:
        p.append(f"marked '{flag}' though the days overlap")
    if expect == "none" and not ("07:00" <= hm(their) and hm(their_end) <= "20:00" and "07:00" <= hm(ours) <= "23:00"):
        p.append(f"least-bad time too far out ({hm(their)} theirs / {hm(ours)} ours)")
    # labels: English, Chinese, theirs, ours
    en = s["contact_local_en"]
    if not (en.startswith(f"{EN_DAYS[their.weekday()]} {their.day} ") and hm(their) in en):
        p.append(f"English label {en!r} ≠ {EN_DAYS[their.weekday()]} {their.day} {hm(their)}")
    zh = s["contact_local_zh"]
    if not (zh.startswith(f"{ZH_DAYS[their.weekday()]} {their.month}月{their.day}日 {hm(their)}") and zh_city in zh):
        p.append(f"Chinese label {zh!r}")
    if re.search(r"[A-Za-z]", zh):
        p.append(f"English letters in the Chinese label {zh!r}")
    oz = s["owner_local_zh"]
    if not (oz.startswith(f"{ZH_DAYS[ours.weekday()]} {ours.month}月{ours.day}日 {hm(ours)}") and "北京时间" in oz):
        p.append(f"owner label {oz!r}")
    if local_zone and local_zone not in s["contact_local"]:
        p.append(f"their-language label {s['contact_local']!r} lacks {local_zone!r}")
    return p


async def main() -> None:
    await init_db()
    o = "user_" + uuid.uuid4().hex[:12]
    await db().execute("INSERT INTO users (user_id, email, name) VALUES ($1, $2, 'QA time zones')", o, f"{o}@qa.example")
    await save_profile(o, DEMO_PROFILE)
    os.environ.update({"OUTREACH_TEST_MODE": "true", "OUTREACH_TEST_TO": "owner-inbox@qa.example",
                       "RESEND_INBOUND_DOMAIN": "reply.qa.example", "OUTREACH_DRY_RUN": "false"})
    assert (DEMO_PROFILE.timezone, DEMO_PROFILE.work_start, DEMO_PROFILE.work_end) == ("Asia/Shanghai", "09:00", "21:00")
    failed = []
    contacts = {}
    try:
        print("== slot proposals")
        for label, country, town, now, off, weekend, zh_city, local_zone, expect in CASES:
            key = (country, town)
            if key not in contacts:
                p = await store.ensure_people(o, country=country, company=f"{town or country} Lighting (QA)", contact=f"{town or country} buyer")
                await store.update_node(o, p["company"]["id"], data={"city": town})
                contacts[key] = p["contact"]["id"]
            r = await schedule.propose_slots(o, contacts[key], n=5, days=7, now=now)
            slots = r["slots"]
            problems = []
            for s in slots:
                problems += [f"{s['contact_local_en']}: {x}" for x in check_slot(s, off, weekend, zh_city, local_zone, expect)]
            if len(slots) < 3:
                problems.append(f"only {len(slots)} slots")
            if expect == "none" and not (r["overlap_minutes"] == 0 and r["note"] and r["note_zh"] and all(s["outside_for"] for s in slots)):
                problems.append(f"no-overlap not said (overlap {r['overlap_minutes']}, note {bool(r['note'])})")
            if expect == "short" and not (0 < r["overlap_minutes"] < 120 and r["note"]):
                problems.append(f"short overlap not said (overlap {r['overlap_minutes']})")
            if expect == "full" and r["note"]:
                problems.append(f"unexpected note {r['note']!r}")
            offsets = sorted({str(datetime.fromisoformat(s['start_utc']).astimezone(__import__('zoneinfo').ZoneInfo(r['contact_timezone'])).utcoffset())
                              for s in slots})
            shown = "; ".join(f"{s['contact_local_en']} = {s['owner_local']}" + (f" [{s['outside_for']}]" if s["outside_for"] else "")
                              for s in slots[:5])
            ok = not problems
            if not ok:
                failed.append(label)
            log_case(CARD, f"slots: {label}", f"{expect} overlap; right offsets, days and labels (en/zh/local)",
                     f"zone {r['contact_timezone']}, offsets {offsets}, overlap {r['overlap_minutes']} min"
                     + (f", note: {r['note'][:70]!r}" if r["note"] else "") + f"; {shown}"
                     + (f"; PROBLEMS: {problems[:4]}" if problems else ""), ok)
            if label.startswith("Dubai") or label.startswith("Riyadh") or label.startswith("Kathmandu"):
                days = sorted({datetime.fromisoformat(s["start_utc"]).astimezone(__import__('zoneinfo').ZoneInfo(r["contact_timezone"])).strftime("%a")
                               for s in slots})
                print(f"    weekdays offered: {days}")
            if label.startswith("Los Angeles, summer"):
                print("    zh:", r["note_zh"])

        print("== the .ics")
        p = await store.ensure_people(o, country="Japan", company="東海照明株式会社; 名古屋支店, 営業部", contact="山田 太郎, 部長")
        await store.update_node(o, p["contact"]["id"], data={"email": "yamada@tokai-shomei.example"})
        slot = (await schedule.propose_slots(o, p["contact"]["id"], now=U(2026, 12, 7, 0)))["slots"][0]
        m = await schedule.book(o, p["contact"]["id"], datetime.fromisoformat(slot["start_utc"]))

        async def recorder(payload):
            return "fake_" + uuid.uuid4().hex[:8]
        c = await schedule.confirm(o, m["id"], transport=recorder)
        text = c["ics"]
        path = OUT / "invite-tokyo.ics"
        path.write_bytes(text.encode())
        raw = text.encode().split(b"\r\n")
        too_long = [len(x) for x in raw if len(x) > 75]
        bare_lf = b"\n" in text.encode().replace(b"\r\n", b"")
        cal = Calendar.from_ical(text)
        ev = cal.walk("VEVENT")[0]
        dts, dte = ev.decoded("DTSTART"), ev.decoded("DTEND")
        org, att = ev.get("ORGANIZER"), ev.get("ATTENDEE")
        checks = {
            "UID": str(ev.get("UID")) == m["ics_uid"],
            "DTSTART/DTEND in UTC, the booked time": dts.tzinfo is not None and dts.utcoffset() == timedelta(0)
            and dts == m["start_utc"] and dte - dts == timedelta(minutes=30) and re.search(r"DTSTART:\d{8}T\d{6}Z", text) is not None,
            "ORGANIZER mailto + name": str(org).startswith("mailto:") and bool(org.params.get("CN")),
            "ATTENDEE name with a comma kept whole": att.params.get("CN") == "山田 太郎, 部長",
            "SUMMARY: CJK + ; and , round-trip": str(ev.get("SUMMARY")) == m["title"] and "東海照明株式会社; 名古屋支店, 営業部" in str(ev.get("SUMMARY")),
            "lines ≤ 75 octets, CRLF only": not too_long and not bare_lf,
            "folded lines present (long CJK summary)": b"\r\n " in text.encode(),
            "METHOD:REQUEST + alarm": "METHOD:REQUEST" in text and len(list(cal.walk("VALARM"))) == 1,
            "parser found no errors": not getattr(ev, "errors", []) and not getattr(cal, "errors", []),
        }
        bad = [k for k, v in checks.items() if not v]
        log_case(CARD, ".ics parsed (icalendar 7) and checked line by line", "every check passes",
                 f"{len(checks) - len(bad)}/{len(checks)}" + (f"; failed: {bad}" if bad else "") +
                 f"; DTSTART {dts.isoformat()}, SUMMARY {str(ev.get('SUMMARY'))!r}", not bad)
        if bad:
            failed.append(".ics")
        ql = OUT / "ics-quicklook"
        ql.mkdir(exist_ok=True)
        subprocess.run(["qlmanage", "-t", "-s", "900", "-o", str(ql), str(path)], capture_output=True, timeout=60)
        png = ql / "invite-tokyo.ics.png"
        log_case(CARD, ".ics rendered by macOS Quick Look (Calendar's parser; not imported into the real calendar)",
                 "a PNG of the event", f"{png.relative_to(OUT.parent.parent.parent)} ({png.stat().st_size if png.exists() else 0} bytes)",
                 png.exists())

        print("== a time the buyer proposed outside the owner's hours")
        ny = contacts[("United States", "New York")]
        proposed = U(2026, 12, 8, 15, 0)  # Tue 10:00 New York = Tue 23:00 Shanghai
        m2 = await schedule.book(o, ny, proposed)
        f = await today.facts(o, now=U(2026, 12, 7, 2))
        inv = next((x for x in f["needs_you"]["invites"] if x["id"] == m2["id"]), None)
        ok = m2["start_utc"] == proposed and m2["outside_hours"] and inv and inv["outside_hours"]
        log_case(CARD, "buyer proposes Tue 10:00 New York (23:00 Shanghai)", "booked exactly then, flagged outside your hours, on Today flagged",
                 f"start {m2['start_utc'].isoformat()} ({m2['contact_local']} = {m2['owner_local']}), outside {m2['outside_hours']}, "
                 f"Today invite outside {inv and inv['outside_hours']}", bool(ok))
        mad = contacts[("Spain", "")]
        m3 = await schedule.book(o, mad, U(2026, 12, 8, 9, 0))  # Tue 10:00 Madrid = 17:00 Shanghai
        log_case(CARD, "control: Tue 10:00 Madrid (17:00 Shanghai)", "not flagged", f"outside {m3['outside_hours']}", not m3["outside_hours"])
        if not ok or m3["outside_hours"]:
            failed.append("outside-hours booking")

        bug = None if not failed else new_bug("P1", "Time zone / invite problems", "qa_timezones.py", "every zone correct", ", ".join(failed), CARD)
        log_case(CARD, "time zones and invites overall", "every zone correct, .ics valid, out-of-hours flagged",
                 failed or "all correct", not failed, bug)
        add_cost(CARD, 0.02, "embeddings for slot lessons")
    finally:
        os.environ.update({"OUTREACH_TEST_TO": "", "RESEND_INBOUND_DOMAIN": "", "OUTREACH_DRY_RUN": "true"})
        await db().execute("DELETE FROM users WHERE user_id = $1", o)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
