"""The daily briefing email: the Today briefing, Chinese first and English below, in the owner's inbox each morning.

- When: once a day, at the owner's work_start in their own time zone (any time until work_end if the server was
  down at that moment). A day is recorded in owner_digests once sent (by the schedule or by "Send it now"), so a
  restart never sends it twice.
- To: OUTREACH_TEST_TO in test mode; the profile's owner_email otherwise. OUTREACH_DRY_RUN records it without
  sending. Demo accounts never get it on a schedule.
- Quiet days (nothing waiting, no meetings, nothing happened since yesterday) are skipped by the schedule.
"""
import asyncio
import html
import logging
from datetime import datetime, timezone
from typing import Optional
from zoneinfo import ZoneInfo

from company_profile import Profile, get_profile
from core import db
from outreach.send import EMAIL, SendRefused, Transport, dry_run_transport, resend_transport
from owner.today import today
from settings import settings

logger = logging.getLogger("bridge.owner")

SCHEMA = """
ALTER TABLE profiles ADD COLUMN IF NOT EXISTS owner_email    TEXT NOT NULL DEFAULT '';
ALTER TABLE profiles ADD COLUMN IF NOT EXISTS daily_briefing BOOLEAN NOT NULL DEFAULT TRUE;
CREATE TABLE IF NOT EXISTS owner_digests (
    owner_id    TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    day         DATE NOT NULL,
    sent_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    to_email    TEXT NOT NULL,
    provider_id TEXT,
    how         TEXT NOT NULL,            -- 'schedule' or 'manual'
    dry_run     BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (owner_id, day)
);
"""
CHECK_SECONDS = 60
ZH_WEEK = "一二三四五六日"


def app_url() -> str:
    """Where links in the email point: the first allowed page origin (the app)."""
    return (settings.cors_origins or ["http://localhost:3001"])[0].rstrip("/")


def recipient(profile: Optional[Profile]) -> tuple[str, str]:
    """(address, why). Empty address = nowhere to send yet."""
    if settings.outreach_test_mode:
        return settings.outreach_test_to, "test mode: your test inbox (OUTREACH_TEST_TO)"
    return (profile.owner_email if profile else ""), "your email in Settings"


def quiet(t: dict) -> bool:
    c = t["counts"]
    return not any(c[k] for k in ("replies", "drafts", "invites", "meetings_today", "emails_sent", "replies_received",
                                  "calls", "lessons_new", "lessons_stronger"))


def compose(t: dict, profile: Optional[Profile]) -> dict:
    d = datetime.fromisoformat(t["now"])
    date_zh = f"{d.month}月{d.day}日（周{ZH_WEEK[d.weekday()]}）"
    date_en = d.strftime("%a %-d %b")
    b = t.get("briefing") or {}
    zh, en = b.get("zh") or [], b.get("en") or []
    base = app_url()
    subject = f"Bridge 今日简报 · {date_zh} | Today's briefing, {date_en}"
    actions = t.get("actions") or []

    text = [f"今日简报 · {date_zh}", ""] + [f"• {l}" for l in zh]
    if actions:
        text += ["", "下一步："] + [f"{i}. {a['zh']}  {base}{a['link']}" for i, a in enumerate(actions, 1)]
    text += ["", f"打开 Bridge：{base}/today", "", "—", "", f"Today's briefing · {date_en}", ""] + [f"• {l}" for l in en]
    if actions:
        text += ["", "Next steps:"] + [f"{i}. {a['en']}  {base}{a['link']}" for i, a in enumerate(actions, 1)]
    text += ["", f"Open Bridge: {base}/today", "",
             "You get this because the daily briefing is on in Bridge Settings. 在设置中可以关闭每日简报。"]

    e = html.escape
    li = lambda lines: "".join(f'<li style="margin:4px 0">{e(l)}</li>' for l in lines)  # noqa: E731
    acts = lambda key: "".join(  # noqa: E731
        f'<li style="margin:4px 0"><a href="{e(base + a["link"])}" style="color:#0f766e">{e(a[key])}</a></li>' for a in actions)
    body = f"""<div style="font-family:-apple-system,'PingFang SC','Microsoft YaHei',sans-serif;max-width:600px;color:#0f172a">
<h2 style="margin:0 0 4px">今日简报 <span style="color:#94a3b8;font-weight:normal">{e(date_zh)}</span></h2>
<p style="margin:0 0 12px;color:#64748b">{e(profile.company_name_zh or profile.company_name if profile else '')}</p>
<ul style="padding-left:18px;line-height:1.6">{li(zh)}</ul>
{f'<p style="margin:12px 0 4px;font-weight:600">下一步</p><ol style="padding-left:18px">{acts("zh")}</ol>' if actions else ''}
<p><a href="{e(base)}/today" style="display:inline-block;background:#0f172a;color:#fff;padding:8px 14px;border-radius:8px;text-decoration:none">打开 Bridge</a></p>
<hr style="border:none;border-top:1px solid #e2e8f0;margin:20px 0">
<h3 style="margin:0 0 4px">Today's briefing <span style="color:#94a3b8;font-weight:normal">{e(date_en)}</span></h3>
<ul style="padding-left:18px;line-height:1.6;color:#334155">{li(en)}</ul>
{f'<p style="margin:12px 0 4px;font-weight:600">Next steps</p><ol style="padding-left:18px">{acts("en")}</ol>' if actions else ''}
<p style="color:#94a3b8;font-size:12px">You get this because the daily briefing is on in Bridge Settings. 在设置中可以关闭每日简报。</p>
</div>"""
    return {"subject": subject, "text": "\n".join(text), "html": body}


async def last_sent(owner_id: str) -> Optional[dict]:
    r = await db().fetchrow("SELECT day, sent_at, to_email, how, dry_run FROM owner_digests WHERE owner_id = $1 "
                            "AND how IN ('schedule', 'manual') ORDER BY day DESC LIMIT 1", owner_id)
    return dict(r) if r else None


async def send_briefing(owner_id: str, how: str = "manual", transport: Optional[Transport] = None,
                        skip_quiet: bool = False, now: Optional[datetime] = None) -> dict:
    """Sends today's briefing once. Manual sends always go (and count as today's); the schedule skips quiet days.
    A scheduled send first claims the day in owner_digests, so two passes at the same moment send it once."""
    profile = await get_profile(owner_id)
    to, why = recipient(profile)
    import guard
    if guard.is_guest(owner_id):
        to, why = "demo-inbox@example.com", "demo account: recorded only"
    if not EMAIL.match(to or ""):
        raise SendRefused("No address to send the briefing to: " + (
            "set OUTREACH_TEST_TO in backend/.env (test mode)." if settings.outreach_test_mode
            else "add your email in Settings."))
    tz = ZoneInfo(profile.timezone if profile else "Asia/Shanghai")
    day = (now or datetime.now(timezone.utc)).astimezone(tz).date()
    claimed = False
    if how == "schedule":
        claimed = bool(await db().fetchval(
            "INSERT INTO owner_digests (owner_id, day, to_email, how) VALUES ($1, $2, $3, 'sending') ON CONFLICT DO NOTHING RETURNING 1",
            owner_id, day, to))
        if not claimed:
            return {"sent": False, "reason": "already sent today"}
    try:
        t = await today(owner_id, now=now)
        if how == "schedule" and skip_quiet and quiet(t):
            await db().execute("UPDATE owner_digests SET how = 'quiet' WHERE owner_id = $1 AND day = $2", owner_id, day)
            return {"sent": False, "reason": "quiet day: nothing to report"}
        if not (t.get("briefing") or {}).get("zh"):
            raise SendRefused("The briefing couldn't be written right now; try again in a minute.")
    except BaseException:
        if claimed:  # give the day back so the next pass can try again
            await db().execute("DELETE FROM owner_digests WHERE owner_id = $1 AND day = $2 AND how = 'sending'", owner_id, day)
        raise
    mail = compose(t, profile)
    import guard
    dry = settings.outreach_dry_run or guard.is_guest(owner_id)  # demo accounts never deliver
    transport = transport or (dry_run_transport if dry else resend_transport)
    payload = {"from": f"Bridge <{settings.email_from}>", "to": [to], "subject": mail["subject"],
               "text": mail["text"], "html": mail["html"]}
    try:
        provider_id = await transport(payload)
    except BaseException:
        if claimed:
            await db().execute("DELETE FROM owner_digests WHERE owner_id = $1 AND day = $2 AND how = 'sending'", owner_id, day)
        raise
    await db().execute(
        """INSERT INTO owner_digests (owner_id, day, to_email, provider_id, how, dry_run) VALUES ($1, $2, $3, $4, $5, $6)
           ON CONFLICT (owner_id, day) DO UPDATE SET sent_at = now(), to_email = EXCLUDED.to_email,
               provider_id = EXCLUDED.provider_id, how = EXCLUDED.how, dry_run = EXCLUDED.dry_run""",
        owner_id, day, to, provider_id, how, dry)
    logger.info(f"daily briefing for {owner_id} sent to {to} ({how}{', dry run' if dry else ''})")
    return {"sent": True, "to": to, "why": why, "dry_run": dry, "provider_id": provider_id, "subject": mail["subject"],
            "day": day.isoformat()}


def due(profile: Profile, already: bool, now: Optional[datetime] = None) -> bool:
    """True when it's past work_start (and before work_end) in the owner's time zone and today's isn't sent."""
    if already or not profile.daily_briefing:
        return False
    local = (now or datetime.now(timezone.utc)).astimezone(ZoneInfo(profile.timezone))
    return profile.work_start <= local.strftime("%H:%M") < profile.work_end


def next_send(profile: Profile, already: bool, now: Optional[datetime] = None) -> Optional[str]:
    if not profile.daily_briefing:
        return None
    tz = ZoneInfo(profile.timezone)
    local = (now or datetime.now(timezone.utc)).astimezone(tz)
    h, m = map(int, profile.work_start.split(":"))
    at = local.replace(hour=h, minute=m, second=0, microsecond=0)
    if already or local.strftime("%H:%M") >= profile.work_end:
        from datetime import timedelta
        at = at + timedelta(days=1)
    elif local >= at:
        at = local  # due now
    return at.isoformat()


async def status(owner_id: str) -> dict:
    profile = await get_profile(owner_id)
    to, why = recipient(profile)
    last = await last_sent(owner_id)
    today_local = datetime.now(ZoneInfo(profile.timezone if profile else "Asia/Shanghai")).date()
    already = bool(await db().fetchval("SELECT 1 FROM owner_digests WHERE owner_id = $1 AND day = $2", owner_id, today_local))
    quiet_today = bool(await db().fetchval("SELECT 1 FROM owner_digests WHERE owner_id = $1 AND day = $2 AND how = 'quiet'",
                                           owner_id, today_local))
    return {"enabled": bool(profile and profile.daily_briefing), "to": to, "why": why, "test_mode": settings.outreach_test_mode,
            "dry_run": settings.outreach_dry_run, "work_start": profile.work_start if profile else "09:00",
            "timezone": profile.timezone if profile else "Asia/Shanghai",
            "last": {**last, "day": last["day"].isoformat(), "sent_at": last["sent_at"].isoformat()} if last else None,
            "sent_today": already and not quiet_today, "skipped_today_quiet": quiet_today,
            "next": next_send(profile, already) if profile else None}


async def run_due(now: Optional[datetime] = None, transport: Optional[Transport] = None,
                  only: Optional[list[str]] = None) -> list[dict]:
    """One pass of the schedule over every (non-demo) owner with the briefing on (or just `only`, for tests)."""
    rows = await db().fetch(
        """SELECT p.owner_id FROM profiles p JOIN users u ON u.user_id = p.owner_id
           WHERE p.daily_briefing AND NOT u.is_demo AND ($1::text[] IS NULL OR p.owner_id = ANY($1::text[]))""", only)
    done = []
    for r in rows:
        profile = await get_profile(r["owner_id"])
        local_day = (now or datetime.now(timezone.utc)).astimezone(ZoneInfo(profile.timezone)).date()
        already = bool(await db().fetchval("SELECT 1 FROM owner_digests WHERE owner_id = $1 AND day = $2",
                                           r["owner_id"], local_day))
        if not due(profile, already, now):
            continue
        try:
            done.append({"owner_id": r["owner_id"], **await send_briefing(r["owner_id"], "schedule", transport, skip_quiet=True, now=now)})
        except SendRefused as e:
            logger.info(f"daily briefing for {r['owner_id']} not sent: {e}")
        except Exception:
            logger.exception(f"daily briefing for {r['owner_id']} failed")
    return done


async def digest_forever() -> None:
    while True:
        await asyncio.sleep(CHECK_SECONDS)
        try:
            await run_due()
        except Exception as e:
            logger.warning(f"daily briefing check failed: {e}")
