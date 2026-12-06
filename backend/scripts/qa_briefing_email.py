"""QA card 7.28: the daily briefing email. In-process against bridge_qa with a recording transport (nothing is
delivered).  source scripts/qa_env.sh && cd backend && .venv/bin/python -m scripts.qa_briefing_email

  1. due / next_send for owners in Shanghai, Madrid and New York, just before and at work_start, after work_end, and
     across both DST changes (the next send lands on the right wall-clock time in the new offset)
  2. a simulated schedule: run_due every 15 minutes for 3-4 days per owner (Madrid over 29 Mar, New York over 8 Mar):
     each busy owner gets exactly one email per local day, at its first pass after work_start; a quiet owner gets none
     (recorded as skipped); two passes at the same instant send once
  3. "Send it now": sends, counts as today's (the schedule then skips the day), status shows it
  4. the off switch: not due, no next send, the schedule skips the owner
  5. test mode: it goes only to OUTREACH_TEST_TO, never the owner's own address
  6. the HTML email rendered in headless Chrome: Chinese first, then English, every link points into the app (to a
     real contact or Today), the HTML is well formed. Screenshot: docs/qa/out/briefing-email.png
"""
import asyncio
import os
import subprocess
import uuid
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlparse

from scripts.qa_common import OUT, add_cost, log_case, new_bug

from company_profile import DEMO_PROFILE, get_profile, save_profile  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from owner import digest  # noqa: E402
from playbook import store  # noqa: E402

CARD = "7.28"
U = lambda *a: datetime(*a, tzinfo=timezone.utc)  # noqa: E731
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
sent: list[dict] = []


async def recorder(payload: dict) -> str:
    sent.append(payload)
    return f"fake_{uuid.uuid4().hex[:8]}"


def P(tz: str, start: str, end: str, on: bool = True):
    return DEMO_PROFILE.model_copy(update={"timezone": tz, "work_start": start, "work_end": end, "daily_briefing": on})


async def owner(label: str, tz: str, start: str, end: str, busy: bool = True) -> str:
    o = "user_" + uuid.uuid4().hex[:12]
    await db().execute("INSERT INTO users (user_id, email, name) VALUES ($1, $2, $3)", o, f"{o}@qa.example", label)
    await save_profile(o, P(tz, start, end).model_copy(update={"owner_email": "owner-own-address@qa.example"}))
    if busy:  # a waiting draft: never a quiet day
        p = await store.ensure_people(o, country="Spain", company=f"{label} buyer SL", contact=f"{label} buyer")
        await store.update_node(o, p["contact"]["id"], data={"email": "buyer@qa.example"})
        await db().execute("""INSERT INTO messages (id, owner_id, contact_id, direction, status, kind, language, subject, body, real_to_email)
                              VALUES ($1, $2, $3, 'out', 'draft', 'email', 'Spanish', 'Paneles LED', 'Hola…', 'buyer@qa.example')""",
                           f"m_{uuid.uuid4().hex[:12]}", o, p["contact"]["id"])
    return o


class _Tags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack, self.errors, self.links = [], [], []

    def handle_starttag(self, tag, attrs):
        if tag not in ("br", "hr", "img", "meta"):
            self.stack.append(tag)
        if tag == "a":
            self.links.append(dict(attrs).get("href", ""))

    def handle_endtag(self, tag):
        if not self.stack or self.stack[-1] != tag:
            self.errors.append(f"</{tag}> closes {self.stack[-1] if self.stack else 'nothing'}")
        else:
            self.stack.pop()


async def main() -> None:
    await init_db()
    os.environ.update({"OUTREACH_TEST_MODE": "true", "OUTREACH_TEST_TO": "owner-test-inbox@qa.example", "OUTREACH_DRY_RUN": "false"})
    failed, owners = [], []

    def check(label, expected, actual, ok):
        log_case(CARD, label, expected, actual, ok)
        if not ok:
            failed.append(label)

    try:
        print("== 1 due / next_send")
        sh, mad, ny = P("Asia/Shanghai", "09:00", "21:00"), P("Europe/Madrid", "09:00", "18:00"), P("America/New_York", "08:30", "17:30")
        cases = [  # (label, profile, now, already, due?, next as ISO)
            ("Shanghai 08:59", sh, U(2026, 12, 7, 0, 59), False, False, "2026-12-07T09:00:00+08:00"),
            ("Shanghai 09:00", sh, U(2026, 12, 7, 1, 0), False, True, "2026-12-07T09:00:00+08:00"),
            ("Shanghai 10:00, already sent", sh, U(2026, 12, 7, 2, 0), True, False, "2026-12-08T09:00:00+08:00"),
            ("Shanghai 21:00 (after hours)", sh, U(2026, 12, 7, 13, 0), False, False, "2026-12-08T09:00:00+08:00"),
            ("Madrid 08:59 on 29 Mar (first CEST morning)", mad, U(2026, 3, 29, 6, 59), False, False, "2026-03-29T09:00:00+02:00"),
            ("Madrid 09:00 on 29 Mar (07:00 UTC)", mad, U(2026, 3, 29, 7, 0), False, True, "2026-03-29T09:00:00+02:00"),
            ("Madrid Sat 28 Mar 19:00 → Sunday's 09:00 CEST", mad, U(2026, 3, 28, 18, 0), False, False, "2026-03-29T09:00:00+02:00"),
            ("Madrid Sat 24 Oct 19:00 → Sunday's 09:00 CET", mad, U(2026, 10, 24, 17, 0), False, False, "2026-10-25T09:00:00+01:00"),
            ("New York Sat 7 Mar 18:00 → Sunday's 08:30 EDT", ny, U(2026, 3, 7, 23, 0), False, False, "2026-03-08T08:30:00-04:00"),
            ("New York 08:30 on 8 Mar (12:30 UTC)", ny, U(2026, 3, 8, 12, 30), False, True, "2026-03-08T08:30:00-04:00"),
            ("New York Sat 31 Oct 18:00 → Sunday's 08:30 EST", ny, U(2026, 10, 31, 22, 0), False, False, "2026-11-01T08:30:00-05:00"),
            ("Off switch", P("Asia/Shanghai", "09:00", "21:00", on=False), U(2026, 12, 7, 2, 0), False, False, None),
        ]
        bad = []
        for label, prof, now, already, want_due, want_next in cases:
            d, n = digest.due(prof, already, now), digest.next_send(prof, already, now)
            n = n and datetime.fromisoformat(n).isoformat()
            if d != want_due or n != want_next:
                bad.append(f"{label}: due {d} (want {want_due}), next {n} (want {want_next})")
        check(f"due / next_send: {len(cases)} cases (Shanghai, Madrid, New York; both DST changes; off)", "all as expected",
              bad or "all as expected", not bad)

        print("== 2 the simulated schedule")
        o_sh = await owner("QA Shanghai", "Asia/Shanghai", "09:00", "21:00")
        o_mad = await owner("QA Madrid", "Europe/Madrid", "09:00", "18:00")
        o_ny = await owner("QA New York", "America/New_York", "08:30", "17:30")
        o_quiet = await owner("QA quiet", "Asia/Shanghai", "09:00", "21:00", busy=False)
        owners += [o_sh, o_mad, o_ny, o_quiet]
        runs = {o_sh: (U(2026, 12, 6, 16), 3, "Asia/Shanghai", "09:00"), o_mad: (U(2026, 3, 27, 22), 4, "Europe/Madrid", "09:00"),
                o_ny: (U(2026, 3, 6, 5), 4, "America/New_York", "08:30"), o_quiet: (U(2026, 12, 6, 16), 3, "Asia/Shanghai", "09:00")}
        from zoneinfo import ZoneInfo
        for o, (start, days, tz, ws) in runs.items():
            n0, per_day = len(sent), {}
            t = start
            while t < start + timedelta(days=days):
                n_before = len(sent)
                # two passes at the same instant every time (a restart overlap / two server workers)
                await asyncio.gather(digest.run_due(t, recorder, only=[o]), digest.run_due(t, recorder, only=[o]))
                for _ in range(len(sent) - n_before):
                    local = t.astimezone(ZoneInfo(tz))
                    per_day.setdefault(local.date().isoformat(), []).append(local.strftime("%H:%M %Z"))
                t += timedelta(minutes=15)
            quiet_rows = await db().fetchval("SELECT count(*) FROM owner_digests WHERE owner_id = $1 AND how = 'quiet'", o)
            label = {o_sh: "Shanghai", o_mad: "Madrid (over 29 Mar)", o_ny: "New York (over 8 Mar)", o_quiet: "a quiet Shanghai owner"}[o]
            if o == o_quiet:
                check(f"schedule: {label}, {days} days every 15 min", "no email; each day recorded as skipped",
                      f"{len(sent) - n0} emails; {quiet_rows} quiet days", len(sent) == n0 and quiet_rows == days)
            else:
                times_ok = all(len(v) == 1 and v[0].startswith(ws) for v in per_day.values())
                check(f"schedule: {label}, {days} days every 15 min (two passes at every tick)", f"one email a day, at {ws} local, never twice",
                      per_day, len(per_day) >= days - 1 and times_ok)

        print("== 3 send it now")
        o = await owner("QA manual", "Asia/Shanghai", "09:00", "21:00")
        owners.append(o)
        n0 = len(sent)
        r = await digest.send_briefing(o, "manual", recorder)
        st = await digest.status(o)
        n1 = len(sent)
        now_sh = datetime.now(timezone.utc).astimezone(ZoneInfo("Asia/Shanghai"))
        sched = await digest.run_due(max(datetime.now(timezone.utc), now_sh.replace(hour=9, minute=5).astimezone(timezone.utc))
                                     if now_sh.hour < 21 else datetime.now(timezone.utc), recorder, only=[o])
        check("Send it now", "sent to the test inbox; status: sent today, by hand, next send tomorrow; the schedule skips today",
              f"sent {r['sent']} to {r['to']}; status sent_today {st['sent_today']}, last {st['last'] and st['last']['how']}, next {st['next']}; "
              f"schedule after: {len(sent) - n1} more ({sched})",
              r["sent"] and n1 == n0 + 1 and st["sent_today"] and st["last"]["how"] == "manual"
              and st["next"].startswith((now_sh + timedelta(days=1)).date().isoformat()) and len(sent) == n1)

        print("== 4 the off switch")
        await save_profile(o_sh, (await get_profile(o_sh)).model_copy(update={"daily_briefing": False}))
        n0 = len(sent)
        await digest.run_due(U(2026, 12, 20, 2), recorder, only=[o_sh])
        st = await digest.status(o_sh)
        check("turned off in Settings", "the schedule sends nothing; status off, no next send",
              f"{len(sent) - n0} sent; enabled {st['enabled']}, next {st['next']}", len(sent) == n0 and not st["enabled"] and st["next"] is None)

        print("== 5 test mode")
        tos = {tuple(p["to"]) for p in sent}
        check("test mode: who it goes to", "only OUTREACH_TEST_TO, never the owner's own address", tos, tos == {("owner-test-inbox@qa.example",)})

        print("== 6 the HTML email")
        from owner.today import today
        t = await today(o_mad)
        mail = digest.compose(t, await get_profile(o_mad))
        page = OUT / "briefing-email.html"
        page.write_text(f"<!doctype html><meta charset='utf-8'><body style='margin:24px'>{mail['html']}</body>", encoding="utf-8")
        png = OUT / "briefing-email.png"
        subprocess.run([CHROME, "--headless=new", f"--screenshot={png}", "--window-size=700,1100", "--hide-scrollbars",
                        page.as_uri()], capture_output=True, timeout=60)
        parsed = _Tags()
        parsed.feed(mail["html"])
        app = digest.app_url()
        contacts = {r["id"] for r in await db().fetch("SELECT id FROM nodes WHERE owner_id = $1 AND kind = 'contact'", o_mad)}
        link_bad = []
        for href in parsed.links:
            u = urlparse(href)
            if not href.startswith(app) or (u.path == "/contacts" and parse_qs(u.query).get("open", [""])[0] not in contacts) \
                    or u.path not in ("/today", "/contacts"):
                link_bad.append(href)
        zh_first = mail["html"].find("今日简报") < mail["html"].find("Today's briefing")
        check("the HTML email (rendered in Chrome)", "well formed; Chinese first then English; every link into the app (Today or a real contact); subject in both",
              f"{len(parsed.links)} links, bad {link_bad or 0}; tag errors {parsed.errors or 0}, unclosed {parsed.stack or 0}; Chinese first {zh_first}; "
              f"subject {mail['subject']!r}; screenshot {png.name} ({png.stat().st_size // 1024 if png.exists() else 0} KB)",
              png.exists() and not link_bad and not parsed.errors and not parsed.stack and zh_first and parsed.links
              and "今日简报" in mail["subject"] and "Today's briefing" in mail["subject"])

        bug = None if not failed else new_bug("P1", "Daily briefing email problems", "qa_briefing_email.py", "all cases pass", ", ".join(failed), CARD)
        log_case(CARD, "daily briefing email overall", "all cases pass, screenshot saved", failed or "all passed", not failed, bug)
        add_cost(CARD, 0.25, "~12 briefings for simulated days")
    finally:
        os.environ.update({"OUTREACH_TEST_TO": "", "OUTREACH_DRY_RUN": "true"})
        if owners:
            await db().execute("DELETE FROM users WHERE user_id = ANY($1::text[])", owners)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
