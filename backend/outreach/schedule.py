"""Scheduling calls across time zones, and the calendar invite.

propose_slots(owner, contact): the next times (30 minutes each) inside BOTH
  - the owner's call hours in their time zone (profile: e.g. 09:00-21:00 Asia/Shanghai), and
  - the contact's business hours (09:00-18:00 in their country's zone, their weekend skipped),
  narrowed by playbook lessons for that person / company / country (e.g. "avoid Friday calls",
  "offer 10:00-13:00"), which the AI turns into simple rules. One slot per day where possible.
Every slot is shown in both time zones.

Booking never sends by itself: book() records a pending meeting and an unsent invite email (with a
.ics file); the owner's approval (confirm) sends it through the same rules as every other email.
"""
import base64
import hashlib
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional
from zoneinfo import ZoneInfo

from pydantic import BaseModel

import ai
from company_profile import get_profile
from core import db
from outreach.countries import country_info
from playbook import store
from playbook.brief import briefing
from research import cache_get, cache_put
from settings import settings

logger = logging.getLogger("bridge.outreach")

BUSINESS_START, BUSINESS_END = "09:00", "18:00"
STEP_MIN = 30
LEAD = timedelta(hours=12)  # never propose something sooner than this

SCHEMA = """
CREATE TABLE IF NOT EXISTS meetings (
    id                TEXT PRIMARY KEY,
    owner_id          TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    contact_id        TEXT NOT NULL REFERENCES nodes(id) ON DELETE CASCADE,
    start_utc         TIMESTAMPTZ NOT NULL,
    end_utc           TIMESTAMPTZ NOT NULL,
    status            TEXT NOT NULL CHECK (status IN ('pending', 'invited', 'cancelled')),
    title             TEXT NOT NULL,
    contact_tz        TEXT NOT NULL,
    owner_tz          TEXT NOT NULL,
    outside_hours     BOOLEAN NOT NULL DEFAULT FALSE,
    ics_uid           TEXT NOT NULL,
    invite_message_id TEXT REFERENCES messages(id) ON DELETE SET NULL,
    from_message_id   TEXT REFERENCES messages(id) ON DELETE SET NULL,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS meetings_contact_idx ON meetings(owner_id, contact_id, start_utc);
"""

# Short weekday / month names for slot lines, by language code.
NAMES = {
    "en": (["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]),
    "es": (["lun", "mar", "mié", "jue", "vie", "sáb", "dom"], ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sept", "oct", "nov", "dic"]),
    "pt": (["seg", "ter", "qua", "qui", "sex", "sáb", "dom"], ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]),
    "fr": (["lun", "mar", "mer", "jeu", "ven", "sam", "dim"], ["janv", "févr", "mars", "avr", "mai", "juin", "juil", "août", "sept", "oct", "nov", "déc"]),
    "de": (["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"], ["Jan", "Feb", "März", "Apr", "Mai", "Juni", "Juli", "Aug", "Sep", "Okt", "Nov", "Dez"]),
    "it": (["lun", "mar", "mer", "gio", "ven", "sab", "dom"], ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"]),
}
ZH_DAYS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
JA_DAYS = ["月", "火", "水", "木", "金", "土", "日"]
# How Chinese speakers name the time in these zones (China is one zone: "Beijing time").
ZH_CITY = {"Asia/Shanghai": "北京", "Asia/Hong_Kong": "香港", "Asia/Taipei": "台北", "Asia/Singapore": "新加坡",
           "Asia/Tokyo": "东京", "Asia/Seoul": "首尔", "Asia/Dubai": "迪拜", "Asia/Riyadh": "利雅得",
           "Europe/Madrid": "马德里", "Europe/London": "伦敦", "Europe/Berlin": "柏林", "Europe/Paris": "巴黎",
           "Europe/Rome": "罗马", "America/Sao_Paulo": "圣保罗", "America/New_York": "纽约",
           "America/Los_Angeles": "洛杉矶", "America/Mexico_City": "墨西哥城", "Asia/Kolkata": "印度",
           "Asia/Bangkok": "曼谷", "Asia/Jakarta": "雅加达", "Asia/Ho_Chi_Minh": "胡志明市", "Australia/Sydney": "悉尼",
           "Asia/Kathmandu": "加德满都", "America/Chicago": "芝加哥", "America/Denver": "丹佛", "America/Phoenix": "凤凰城",
           "America/Toronto": "多伦多", "America/Vancouver": "温哥华", "Australia/Perth": "珀斯", "Asia/Qatar": "多哈",
           "Asia/Kuala_Lumpur": "吉隆坡", "Asia/Manila": "马尼拉", "Europe/Lisbon": "里斯本", "Europe/Amsterdam": "阿姆斯特丹"}
JA_CITY = {"Asia/Tokyo": "日本", "Asia/Shanghai": "中国", "Asia/Seoul": "韓国", "Asia/Taipei": "台湾"}
CITY_NAME = {"America/Sao_Paulo": "São Paulo"}  # zone keys drop accents
# Countries that span several zones: a company's city picks the right one (else the country's main zone).
CITY_ZONES = {
    "los angeles": "America/Los_Angeles", "san francisco": "America/Los_Angeles", "san diego": "America/Los_Angeles",
    "san jose": "America/Los_Angeles", "seattle": "America/Los_Angeles", "portland": "America/Los_Angeles",
    "las vegas": "America/Los_Angeles", "sacramento": "America/Los_Angeles", "phoenix": "America/Phoenix",
    "denver": "America/Denver", "salt lake city": "America/Denver", "chicago": "America/Chicago",
    "houston": "America/Chicago", "dallas": "America/Chicago", "austin": "America/Chicago", "minneapolis": "America/Chicago",
    "vancouver": "America/Vancouver", "calgary": "America/Edmonton", "edmonton": "America/Edmonton",
    "winnipeg": "America/Winnipeg", "perth": "Australia/Perth", "adelaide": "Australia/Adelaide",
    "brisbane": "Australia/Brisbane", "manaus": "America/Manaus", "tijuana": "America/Tijuana",
    "monterrey": "America/Monterrey", "jayapura": "Asia/Jayapura", "makassar": "Asia/Makassar",
}
ZONE_LABEL = {"en": "{city} time", "es": "hora de {city}", "pt": "horário de {city}", "fr": "heure de {city}",
              "de": "Uhrzeit {city}", "it": "ora di {city}"}


class Rules(BaseModel):
    avoid_weekdays: list[int]  # 0 = Monday ... 6 = Sunday
    earliest: str  # "HH:MM" in the contact's local time, or ""
    latest: str  # "HH:MM" (end of the window), or ""
    prefer: Literal["morning", "afternoon", "any"]


RULES = """Turn these sales-playbook lessons into scheduling rules for calls in the contact's LOCAL time.
avoid_weekdays: weekday numbers to avoid (0=Monday ... 6=Sunday), only if a lesson says so.
earliest / latest: the local window a lesson recommends ("10:00" / "13:00"), or "" if none.
prefer: morning / afternoon if a lesson prefers one, else any. Ignore lessons that are not about timing."""


def _hm(s: str) -> tuple[int, int]:
    h, m = s.split(":")
    return int(h), int(m)


def city(tz: str) -> str:
    return CITY_NAME.get(tz) or tz.split("/")[-1].replace("_", " ")


def contact_zone(people: dict, info) -> str:
    """The contact's time zone: one set on the contact or company, else their city's (multi-zone countries), else the
    country's main zone."""
    from zoneinfo import available_timezones
    for node in (people.get("contact"), people.get("company")):
        tz = ((node or {}).get("data") or {}).get("timezone")
        if tz and tz in available_timezones():
            return tz
    for node in (people.get("contact"), people.get("company")):
        town = (((node or {}).get("data") or {}).get("city") or "").strip().lower()
        if town:
            for name, tz in CITY_ZONES.items():
                if name in town:
                    return tz
    return info.timezone


def fmt(dt: datetime, lang: str = "en", with_zone: bool = True) -> str:
    """'mar 8 dic, 10:00 (hora de Madrid)' / 'Tue 8 Dec, 10:00 (Madrid time)' / '周二 12月8日 10:00'."""
    tz = dt.tzinfo.key if hasattr(dt.tzinfo, "key") else "UTC"
    if lang == "zh":
        return f"{ZH_DAYS[dt.weekday()]} {dt.month}月{dt.day}日 {dt:%H:%M}" + (f"（{ZH_CITY.get(tz, city(tz))}时间）" if with_zone else "")
    if lang == "ja":
        return f"{dt.month}月{dt.day}日（{JA_DAYS[dt.weekday()]}）{dt:%H:%M}" + (f"（{JA_CITY.get(tz, city(tz))}時間）" if with_zone else "")
    days, months = NAMES.get(lang, NAMES["en"])
    zone = ZONE_LABEL.get(lang, ZONE_LABEL["en"]).format(city=city(tz))
    return f"{days[dt.weekday()]} {dt.day} {months[dt.month - 1]}, {dt:%H:%M}" + (f" ({zone})" if with_zone else "")


async def _rules(owner_id: str, contact_id: str) -> tuple[Rules, list[str]]:
    lessons = (await briefing(owner_id, contact_id, goal="When to schedule a call"))["lessons"]
    timing = [l for l in lessons if any(w in l["text"].lower() for w in
              ("friday", "monday", "weekend", "morning", "afternoon", "a.m", "p.m", ":00", "hour", "time", "slot",
               "evening", "lunch", "day"))]
    if not timing:
        return Rules(avoid_weekdays=[], earliest="", latest="", prefer="any"), []
    text = "\n".join(f"- {l['text']}" for l in timing)
    key = hashlib.sha256(text.encode()).hexdigest()[:24]
    if (hit := await cache_get("slot_rules", key)) is None:
        hit = (await ai.ask_json(RULES, text, Rules, model=ai.FAST_MODEL)).model_dump()
        await cache_put("slot_rules", key, hit)
    return Rules(**hit), [l["id"] for l in timing]


async def _people(owner_id: str, contact_id: str) -> dict:
    contact = await store.get_node(owner_id, contact_id)
    if not contact:
        raise LookupError("Contact not found")
    company = (await store.neighbours(owner_id, contact_id, link_kind="works_at", node_kind="company") or [None])[0]
    countries = await store.neighbours(owner_id, contact_id, link_kind="in_country", node_kind="country")
    return {"contact": contact, "company": company, "country": countries[0] if countries else None}


def _slot(start: datetime, minutes: int, ctz: ZoneInfo, otz: ZoneInfo, lang: str, outside_for: str = "") -> dict:
    s_c, s_o = start.astimezone(ctz), start.astimezone(otz)
    return {"start_utc": start.astimezone(timezone.utc).isoformat(), "minutes": minutes,
            "contact_local": fmt(s_c, lang), "contact_local_en": fmt(s_c, "en"), "contact_local_zh": fmt(s_c, "zh"),
            "owner_local": fmt(s_o, "en"), "owner_local_zh": fmt(s_o, "zh"),
            "outside_hours": bool(outside_for), "outside_for": outside_for}  # "" | "them" | "you" | "both"


def _minutes_outside(s: datetime, e: datetime, tz: ZoneInfo, start_hm: tuple, end_hm: tuple) -> float:
    """How many minutes of [s, e) fall outside that zone's working window on the slot's local day."""
    ls = s.astimezone(tz)
    w0 = ls.replace(hour=start_hm[0], minute=start_hm[1], second=0, microsecond=0)
    w1 = ls.replace(hour=end_hm[0], minute=end_hm[1], second=0, microsecond=0)
    if w1 <= w0:
        w1 += timedelta(days=1)
    return (max(timedelta(0), w0 - s) + max(timedelta(0), e - w1)).total_seconds() / 60


async def propose_slots(owner_id: str, contact_id: str, n: int = 3, minutes: int = 30, days: int = 7,
                        now: Optional[datetime] = None) -> dict:
    """The next n times inside both working days (one a day). When the two days barely meet (e.g. Shanghai and
    New York or Los Angeles), it says so and adds the least-bad times, each marked with whose hours it falls outside."""
    profile = await get_profile(owner_id)
    people = await _people(owner_id, contact_id)
    info = country_info(people["country"]["title"] if people["country"] else None)
    ctz_key = contact_zone(people, info)
    ctz, otz = ZoneInfo(ctz_key), ZoneInfo(profile.timezone)
    rules, used = await _rules(owner_id, contact_id)

    c_start, c_end = _hm(BUSINESS_START), _hm(BUSINESS_END)
    if rules.earliest:
        c_start = max(c_start, _hm(rules.earliest))
    if rules.latest:
        c_end = min(c_end, _hm(rules.latest))
    o_start, o_end = _hm(profile.work_start), _hm(profile.work_end)
    now = (now or datetime.now(timezone.utc)).astimezone(ctz)
    earliest_ok = now + LEAD
    duration = timedelta(minutes=minutes)

    def workdays():
        for i in range(days + 1):
            d = (now + timedelta(days=i)).date()
            day = datetime(d.year, d.month, d.day, tzinfo=ctz)
            if day.weekday() not in info.weekend and day.weekday() not in rules.avoid_weekdays:
                yield d, day

    by_day: dict = {}
    for d, day in workdays():
        t = day.replace(hour=c_start[0], minute=c_start[1])
        end = day.replace(hour=c_end[0], minute=c_end[1])
        while t + duration <= end:
            if t >= earliest_ok and _minutes_outside(t, t + duration, otz, o_start, o_end) == 0:
                preferred = rules.prefer == "any" or (rules.prefer == "morning") == (t.hour < 12)
                by_day.setdefault(d, []).append((0 if preferred else 1, t))
            t += timedelta(minutes=STEP_MIN)
    overlap = max((len(v) for v in by_day.values()), default=0) * STEP_MIN  # minutes of shared time on the best day
    # One slot per day: the preferred time closest to the middle of that day's window, earliest days first.
    picks = []
    for d in sorted(by_day):
        options = by_day[d]
        mid = options[len(options) // 2][1]
        best = sorted(options, key=lambda x: (x[0], abs((x[1] - mid).total_seconds())))[0][1]
        picks.append((best, ""))
        if len(picks) == n:
            break

    if len(picks) < n:  # little or no overlap: the least-bad times, never more than 2h early/late for them
        extra = []
        for d, day in workdays():
            if d in by_day:
                continue
            best = None
            t = day.replace(hour=7, minute=0)
            while t + duration <= day.replace(hour=20, minute=0):
                c_out = _minutes_outside(t, t + duration, ctz, c_start, c_end)
                o_out = _minutes_outside(t, t + duration, otz, o_start, o_end)
                if t >= earliest_ok and c_out <= 120 and o_out <= 150:
                    score = (2 * c_out + o_out, abs((t - day.replace(hour=12)).total_seconds()))  # their hours count double
                    if best is None or score < best[0]:
                        who = "both" if c_out and o_out else "them" if c_out else "you" if o_out else ""
                        best = (score, t, who)
                t += timedelta(minutes=STEP_MIN)
            if best:
                extra.append((best[1], best[2]))
        picks = sorted(picks + extra[: n - len(picks)])

    window_c = f"{c_start[0]:02}:{c_start[1]:02}-{c_end[0]:02}:{c_end[1]:02}"
    place, place_zh = city(ctz_key), ZH_CITY.get(ctz_key, city(ctz_key))
    note = note_zh = ""
    if overlap == 0:
        note = (f"Working hours in {place} ({window_c}) and yours ({profile.work_start}-{profile.work_end}) don't overlap "
                "this week. These are the least-bad times; each says whose hours it falls outside.")
        note_zh = (f"{place_zh}的工作时间（{window_c}）与你的通话时段（{profile.work_start}-{profile.work_end}）本周没有重叠。"
                   "以下是相对最合适的时间，并标明超出了谁的工作时间。")
    elif overlap < 120:
        note = f"Only {overlap} minutes a day overlap with {place}: the times below use that window."
        note_zh = f"与{place_zh}每天只有 {overlap} 分钟重叠，以下时间都在这段时间内。"
    return {
        "contact_timezone": ctz_key, "owner_timezone": profile.timezone, "country": info.name,
        "window_contact": window_c, "owner_hours": f"{profile.work_start}-{profile.work_end}",
        "overlap_minutes": overlap, "note": note, "note_zh": note_zh,
        "rules": rules.model_dump(), "lesson_ids": used,
        "slots": [_slot(p, minutes, ctz, otz, info.lang_code, who) for p, who in picks],
    }


def slot_lines(slots: list[dict], lang_code: str) -> dict:
    """The lines that replace {SLOTS} in a reply, in their language, English and Chinese."""
    return {
        "local": "\n".join(f"• {s['contact_local']}" for s in slots),
        "en": "\n".join(f"• {s['contact_local_en']} = {s['owner_local']} our time" for s in slots),
        "zh": "\n".join(f"• {s['owner_local_zh']}（对方：{s.get('contact_local_zh') or s['contact_local_en']}）" for s in slots),
    }


# ---------- the invite ----------

def _fold(line: str) -> str:
    """iCalendar lines are at most 75 octets; longer ones continue on lines starting with a space."""
    out, cur = [], b""
    for ch in line:
        b = ch.encode()
        if len(cur) + len(b) > (75 if not out else 74):
            out.append(cur.decode())
            cur = b""
        cur += b
    out.append(cur.decode())
    return "\r\n ".join(out)


def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r", "").replace("\n", "\\n")


def _param(s: str) -> str:
    """A parameter value (CN=...): quoted, since names can hold commas or colons; quotes and line breaks dropped."""
    return '"' + s.replace('"', "'").replace("\r", " ").replace("\n", " ") + '"'


def ics(uid: str, start: datetime, end: datetime, title: str, description: str, organizer_name: str,
        organizer_email: str, attendee_name: str, attendee_email: str, method: str = "REQUEST") -> str:
    z = lambda d: d.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")  # noqa: E731
    lines = [
        "BEGIN:VCALENDAR", "PRODID:-//Bridge//Outreach//EN", "VERSION:2.0", "CALSCALE:GREGORIAN", f"METHOD:{method}",
        "BEGIN:VEVENT", f"UID:{uid}", f"DTSTAMP:{z(datetime.now(timezone.utc))}", f"DTSTART:{z(start)}", f"DTEND:{z(end)}",
        f"SUMMARY:{_esc(title)}", f"DESCRIPTION:{_esc(description)}",
        f"ORGANIZER;CN={_param(organizer_name)}:mailto:{organizer_email}",
        f"ATTENDEE;CN={_param(attendee_name)};ROLE=REQ-PARTICIPANT;PARTSTAT=NEEDS-ACTION;RSVP=TRUE:mailto:{attendee_email}",
        "SEQUENCE:0", "STATUS:CONFIRMED", "TRANSP:OPAQUE",
        "BEGIN:VALARM", "TRIGGER:-PT15M", "ACTION:DISPLAY", "DESCRIPTION:Call reminder", "END:VALARM",
        "END:VEVENT", "END:VCALENDAR",
    ]
    return "\r\n".join(_fold(l) for l in lines) + "\r\n"


async def book(owner_id: str, contact_id: str, start_utc: datetime, minutes: int = 30,
               from_message_id: Optional[str] = None) -> dict:
    """A pending meeting + an unsent invite email (with the .ics). Nothing is sent until confirm()."""
    from calls.rules import blocked
    from outreach.send import SendRefused
    contact = await store.get_node(owner_id, contact_id)
    if contact and await blocked(owner_id, contact):
        raise SendRefused("This contact is on your do-not-contact list; Bridge won't book a meeting with them.")
    profile = await get_profile(owner_id)
    people = await _people(owner_id, contact_id)
    info = country_info(people["country"]["title"] if people["country"] else None)
    ctz_key = contact_zone(people, info)
    ctz, otz = ZoneInfo(ctz_key), ZoneInfo(profile.timezone)
    start = start_utc.astimezone(timezone.utc)
    end = start + timedelta(minutes=minutes)
    o_s, o_e = start.astimezone(otz), end.astimezone(otz)
    outside = not (profile.work_start <= o_s.strftime("%H:%M") and o_e.strftime("%H:%M") <= profile.work_end
                   and o_s.date() == o_e.date())
    company = people["company"]["title"] if people["company"] else people["contact"]["title"]
    title = f"Call: {company} × {profile.company_name}"
    real_to = (people["contact"]["data"] or {}).get("email", "")

    meeting_id = f"mt_{uuid.uuid4().hex[:12]}"
    uid = f"{meeting_id}@bridge"
    lang = info.lang_code
    when_local, when_en, when_owner = fmt(start.astimezone(ctz), lang), fmt(start.astimezone(ctz), "en"), fmt(o_s, "en")
    body = (f"{title}\n{when_local}\n({when_en} = {when_owner})\n\n"
            f"{profile.sender_name or profile.company_name} will call you at this time. "
            "The calendar invite is attached.")
    msg_id = f"m_{uuid.uuid4().hex[:16]}"
    await db().execute(
        """INSERT INTO messages (id, owner_id, contact_id, direction, status, kind, language, subject, body, body_en,
                                 body_zh, real_to_email, in_reply_to)
           VALUES ($1, $2, $3, 'out', 'draft', 'invite', $4, $5, $6, $6, $7, $8, $9)""",
        msg_id, owner_id, contact_id, info.language, f"Invitation: {title} — {when_local}", body,
        f"{title}\n对方时间：{when_en}\n我方时间：{fmt(o_s, 'zh')}\n日历邀请已附上。", real_to, from_message_id)
    await db().execute(
        """INSERT INTO meetings (id, owner_id, contact_id, start_utc, end_utc, status, title, contact_tz, owner_tz,
                                 outside_hours, ics_uid, invite_message_id, from_message_id)
           VALUES ($1, $2, $3, $4, $5, 'pending', $6, $7, $8, $9, $10, $11, $12)""",
        meeting_id, owner_id, contact_id, start, end, title, ctz_key, profile.timezone, outside, uid, msg_id,
        from_message_id)
    return await get_meeting(owner_id, meeting_id)


async def get_meeting(owner_id: str, meeting_id: str) -> Optional[dict]:
    row = await db().fetchrow("SELECT * FROM meetings WHERE owner_id = $1 AND id = $2", owner_id, meeting_id)
    if not row:
        return None
    m = dict(row)
    ctz, otz = ZoneInfo(m["contact_tz"]), ZoneInfo(m["owner_tz"])
    m["contact_local"] = fmt(m["start_utc"].astimezone(ctz), "en")
    m["contact_local_zh"] = fmt(m["start_utc"].astimezone(ctz), "zh")
    m["owner_local"] = fmt(m["start_utc"].astimezone(otz), "en")
    m["owner_local_zh"] = fmt(m["start_utc"].astimezone(otz), "zh")
    return m


async def meetings_for(owner_id: str, contact_id: str) -> list[dict]:
    rows = await db().fetch("SELECT id FROM meetings WHERE owner_id = $1 AND contact_id = $2 ORDER BY start_utc",
                            owner_id, contact_id)
    return [await get_meeting(owner_id, r["id"]) for r in rows]


async def confirm(owner_id: str, meeting_id: str, transport=None) -> dict:
    """The owner approves: send the invite (with the .ics) through the normal send rules."""
    from outreach import send as out  # imported here: send imports nothing from this module

    m = await get_meeting(owner_id, meeting_id)
    if not m:
        raise LookupError("Meeting not found")
    if m["status"] != "pending":
        raise out.SendRefused("This invite was already sent")
    invite = await out.get_message(owner_id, m["invite_message_id"])
    profile = await get_profile(owner_id)
    people = await _people(owner_id, m["contact_id"])
    attendee = settings.outreach_test_to if settings.outreach_test_mode else invite["real_to_email"]
    calendar = ics(m["ics_uid"], m["start_utc"], m["end_utc"], m["title"],
                   f"{m['contact_local']} = {m['owner_local']}", profile.sender_name or profile.company_name,
                   settings.email_from or "onboarding@resend.dev", people["contact"]["title"], attendee or invite["real_to_email"])
    attachment = [{"filename": "invite.ics", "content": base64.b64encode(calendar.encode()).decode(),
                   "content_type": "text/calendar; charset=UTF-8; method=REQUEST"}]
    kwargs = {"attachments": attachment}
    if transport:
        kwargs["transport"] = transport
    sent = await out.send(owner_id, m["invite_message_id"], **kwargs)
    await db().execute("UPDATE meetings SET status = 'invited' WHERE id = $1", meeting_id)
    return {**(await get_meeting(owner_id, meeting_id)), "invite": sent, "ics": calendar}
