"""Today / 今日: what the owner needs to know and do, in their own time zone.

today(owner_id) returns plain facts gathered from the database (no AI):
  needs_you      replies waiting for an answer, drafts waiting for approval, meeting invites waiting for approval
  meetings       today's meetings (owner's date), in their city's time and the owner's
  since          since the start of yesterday: emails sent, replies by intent, calls, lessons new / stronger
  actions        up to 5 best next actions, each with a link to where to do it
and a briefing: 5-8 short lines in Chinese with an English version, written by AI from those facts only.
The briefing is cached per owner per day and rewritten when the facts change or on refresh.
"""
import hashlib
import json
import logging
from datetime import datetime, time as dtime, timedelta, timezone
from typing import Optional
from zoneinfo import ZoneInfo

from pydantic import BaseModel

import ai
from company_profile import get_profile
from core import db
from outreach.schedule import fmt
from playbook import store

logger = logging.getLogger("bridge.owner")

SCHEMA = """
CREATE TABLE IF NOT EXISTS owner_briefings (
    owner_id   TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    day        DATE NOT NULL,
    facts_hash TEXT NOT NULL,
    lines_zh   JSONB NOT NULL,
    lines_en   JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (owner_id, day)
);
"""
MAX_ACTIONS = 5
INTENT_EN = {"interested": "is interested", "wants_call": "asked for a call", "proposes_time": "proposed a time",
             "question": "asked a question", "not_now": "said not now", "other": "replied"}
INTENT_ZH = {"interested": "有兴趣", "wants_call": "想通话", "proposes_time": "提议了时间", "question": "提了问题",
             "not_now": "暂时不需要", "other": "回复了", "stop": "要求不再联系", "out_of_office": "不在办公室"}
OUTCOME_ZH = {"meeting_booked": "约好了会议", "samples_requested": "要样品", "quote_requested": "要报价",
              "info_by_email": "请发邮件资料", "follow_up_with_team": "与团队跟进", "call_back_later": "稍后再打",
              "not_interested": "没兴趣", "wrong_person": "找错人", "no_answer": "无人接听", "other": "其他"}


def _link(contact_id: str, **extra) -> str:
    q = "&".join(f"{k}={v}" for k, v in extra.items())
    return f"/contacts?open={contact_id}" + (f"&{q}" if q else "")


async def _people(owner_id: str, ids: set[str]) -> dict[str, dict]:
    if not ids:
        return {}
    rows = await db().fetch(
        """SELECT n.id, n.title,
                  (SELECT k.title FROM links l JOIN nodes k ON k.id = l.dst WHERE l.src = n.id AND l.kind = 'works_at' LIMIT 1) AS company,
                  coalesce((SELECT k.title FROM links l JOIN nodes k ON k.id = l.dst WHERE l.src = n.id AND l.kind = 'in_country' LIMIT 1),
                           (SELECT c.title FROM links l1 JOIN links l2 ON l2.src = l1.dst AND l2.kind = 'in_country'
                              JOIN nodes c ON c.id = l2.dst WHERE l1.src = n.id AND l1.kind = 'works_at' LIMIT 1)) AS country
           FROM nodes n WHERE n.owner_id = $1 AND n.id = ANY($2::text[])""", owner_id, list(ids))
    return {r["id"]: {"id": r["id"], "name": r["title"], "company": r["company"], "country": r["country"]} for r in rows}


def _who(p: Optional[dict]) -> str:
    if not p:
        return "a contact"
    return p["company"] or p["name"]


async def facts(owner_id: str, now: Optional[datetime] = None) -> dict:
    profile = await get_profile(owner_id)
    tz = ZoneInfo(profile.timezone if profile else "Asia/Shanghai")
    now = (now or datetime.now(timezone.utc)).astimezone(tz)
    today_start = datetime.combine(now.date(), dtime(0), tz)
    since = today_start - timedelta(days=1)

    # --- needs you ---
    last = await db().fetch(
        """SELECT DISTINCT ON (contact_id) contact_id, id, direction, kind, created_at,
                  classification->>'intent' AS intent, classification->>'suggested_reply_id' AS suggestion
           FROM messages WHERE owner_id = $1 AND status IN ('sent', 'received')
           ORDER BY contact_id, created_at DESC""", owner_id)
    replies = [r for r in last if r["direction"] == "in" and r["intent"] not in ("stop", "out_of_office")]
    drafts = await db().fetch(
        """SELECT id, contact_id, kind, language, subject, in_reply_to, classification->>'follow_up_of_call' AS call_id,
                  created_at, body LIKE '%[confirm%' AS has_placeholder
           FROM messages WHERE owner_id = $1 AND status IN ('draft', 'failed') AND kind = 'email' ORDER BY created_at""",
        owner_id)
    pending = await db().fetch(
        """SELECT id, contact_id, start_utc, contact_tz, outside_hours FROM meetings
           WHERE owner_id = $1 AND status = 'pending' AND start_utc > $2 ORDER BY start_utc""", owner_id, now)
    upcoming = await db().fetch(
        """SELECT id, contact_id, start_utc, end_utc, contact_tz, status, title FROM meetings
           WHERE owner_id = $1 AND status IN ('pending', 'invited') AND start_utc >= $2 AND start_utc < $3
           ORDER BY start_utc""", owner_id, today_start, today_start + timedelta(days=7))

    # --- since yesterday ---
    sent = await db().fetchval(
        "SELECT count(*) FROM messages WHERE owner_id = $1 AND direction = 'out' AND status = 'sent' AND sent_at >= $2",
        owner_id, since)
    received = await db().fetch(
        """SELECT coalesce(classification->>'intent', 'other') AS intent, count(*) AS n FROM messages
           WHERE owner_id = $1 AND direction = 'in' AND created_at >= $2 GROUP BY 1""", owner_id, since)
    calls = await db().fetch(
        """SELECT id, contact_id, channel, status, outcome, duration_s, created_at, summary, summary_zh
           FROM calls WHERE owner_id = $1 AND created_at >= $2 ORDER BY created_at""", owner_id, since)
    new_lessons = await db().fetch(
        """SELECT id, title, coalesce(data->>'source', 'conversation') AS source, data->>'zh' AS zh FROM nodes
           WHERE owner_id = $1 AND kind = 'lesson' AND created_at >= $2 ORDER BY created_at""", owner_id, since)
    stronger = await db().fetch(
        """SELECT id, title, strength, coalesce(data->>'source', 'conversation') AS source, data->>'zh' AS zh FROM nodes
           WHERE owner_id = $1 AND kind = 'lesson' AND created_at < $2 AND updated_at >= $2 AND strength > 1""",
        owner_id, since)
    asked_call = await db().fetch(
        """SELECT DISTINCT m.contact_id FROM messages m
           WHERE m.owner_id = $1 AND m.direction = 'in' AND m.classification->>'intent' = 'wants_call'
             AND NOT EXISTS (SELECT 1 FROM meetings x WHERE x.contact_id = m.contact_id AND x.status IN ('pending', 'invited'))
             AND NOT EXISTS (SELECT 1 FROM calls k WHERE k.contact_id = m.contact_id AND k.created_at > m.created_at)""",
        owner_id)
    never_emailed = await db().fetch(
        """SELECT n.id FROM nodes n WHERE n.owner_id = $1 AND n.kind = 'contact' AND n.data ? 'email'
             AND NOT EXISTS (SELECT 1 FROM messages m WHERE m.contact_id = n.id)
           ORDER BY n.created_at DESC LIMIT 12""", owner_id)

    ids = ({r["contact_id"] for r in replies} | {r["contact_id"] for r in drafts} | {r["contact_id"] for r in pending}
           | {r["contact_id"] for r in upcoming} | {r["contact_id"] for r in calls} | {r["contact_id"] for r in asked_call}
           | {r["id"] for r in never_emailed})
    people = await _people(owner_id, ids)
    from calls.rules import blocked as is_dnc  # never ask the owner to write to, invite or call someone on the list
    dnc = set()
    for cid in ids:
        node = await store.get_node(owner_id, cid)
        if node and await is_dnc(owner_id, node):
            dnc.add(cid)
    replies = [r for r in replies if r["contact_id"] not in dnc]
    drafts = [d for d in drafts if d["contact_id"] not in dnc]
    pending = [m for m in pending if m["contact_id"] not in dnc]
    asked_call = [r for r in asked_call if r["contact_id"] not in dnc]
    never_emailed = [r for r in never_emailed if r["id"] not in dnc][:3]

    def when(r) -> dict:
        start = r["start_utc"]
        return {"theirs": fmt(start.astimezone(ZoneInfo(r["contact_tz"])), "en"), "ours": fmt(start.astimezone(tz), "en"),
                "theirs_zh": fmt(start.astimezone(ZoneInfo(r["contact_tz"])), "zh"),
                "ours_zh": fmt(start.astimezone(tz), "zh"), "start_utc": start.isoformat()}

    def draft_kind(d) -> str:
        return "follow_up" if d["call_id"] else "reply" if d["in_reply_to"] else "first_email"

    needs_you = {
        "replies": [{"contact": people.get(r["contact_id"]), "intent": r["intent"] or "other",
                     "received": r["created_at"].astimezone(tz).isoformat(), "suggested_reply_id": r["suggestion"],
                     "link": _link(r["contact_id"])} for r in replies],
        "drafts": [{"id": d["id"], "contact": people.get(d["contact_id"]), "kind": draft_kind(d), "language": d["language"],
                    "subject": d["subject"], "has_placeholder": d["has_placeholder"], "link": _link(d["contact_id"])}
                   for d in drafts],
        "invites": [{"id": m["id"], "contact": people.get(m["contact_id"]), **when(m), "outside_hours": m["outside_hours"],
                     "link": _link(m["contact_id"])} for m in pending],
    }
    meetings = [{"id": m["id"], "contact": people.get(m["contact_id"]), "status": m["status"], **when(m),
                 "link": _link(m["contact_id"])}
                for m in upcoming if m["start_utc"].astimezone(tz).date() == now.date()]
    since_block = {
        "from": since.isoformat(),
        "emails_sent": sent,
        "replies": {r["intent"]: r["n"] for r in received},
        "calls": [{"id": k["id"], "contact": people.get(k["contact_id"]), "channel": k["channel"], "status": k["status"],
                   "outcome": k["outcome"], "duration_s": k["duration_s"], "summary": k["summary"],
                   "summary_zh": k["summary_zh"]} for k in calls],
        "lessons_new": [dict(r) for r in new_lessons],
        "lessons_stronger": [dict(r) for r in stronger],
    }

    # --- best next actions, most urgent first ---
    actions: list[dict] = []
    for r in replies:
        p = people.get(r["contact_id"])
        actions.append({"kind": "reply", "contact": p, "link": _link(r["contact_id"]),
                        "en": f"Reply to {_who(p)}: they {INTENT_EN.get(r['intent'] or 'other', 'replied')}",
                        "zh": f"回复{_who(p)}：对方{INTENT_ZH.get(r['intent'] or 'other', '回复了')}"})
    for m in pending:
        p, w = people.get(m["contact_id"]), when(m)
        actions.append({"kind": "invite", "contact": p, "link": _link(m["contact_id"]),
                        "en": f"Approve the invite for {w['ours']} with {_who(p)}",
                        "zh": f"批准与{_who(p)}的会议邀请：{w['ours_zh']}"})
    for m in upcoming:
        if m["start_utc"] - now < timedelta(hours=48):
            p, w = people.get(m["contact_id"]), when(m)
            actions.append({"kind": "rehearse", "contact": p, "link": _link(m["contact_id"], call="rehearsal"),
                            "en": f"Rehearse before the {w['ours']} call with {_who(p)}",
                            "zh": f"{w['ours_zh']}与{_who(p)}通话前，先和AI买家演练一次"})
    for r in asked_call:
        p = people.get(r["contact_id"])
        actions.append({"kind": "call", "contact": p, "link": _link(r["contact_id"]),
                        "en": f"Call {_who(p)}: they asked for a call", "zh": f"给{_who(p)}打电话：对方想通话"})
    for d in drafts:
        p, k = people.get(d["contact_id"]), draft_kind(d)
        label = {"first_email": ("the first email to", "首封邮件"), "reply": ("the reply to", "回复"),
                 "follow_up": ("the follow-up to", "跟进邮件")}[k]
        actions.append({"kind": "draft", "contact": p, "link": _link(d["contact_id"]),
                        "en": f"Approve {label[0]} {_who(p)}" + (" (fill in the [confirm] parts)" if d["has_placeholder"] else ""),
                        "zh": f"审批发给{_who(p)}的{label[1]}" + ("（先填写[confirm]部分）" if d["has_placeholder"] else "")})
    for r in never_emailed:
        p = people.get(r["id"])
        actions.append({"kind": "first_email", "contact": p, "link": _link(r["id"]),
                        "en": f"Write the first email to {_who(p)}", "zh": f"给{_who(p)}写第一封邮件"})
    actions = [a for a in actions if (a["contact"] or {}).get("id") not in dnc]
    seen, best = set(), []
    for a in actions:  # one action per contact, most urgent kept
        cid = (a["contact"] or {}).get("id")
        if cid in seen:
            continue
        seen.add(cid)
        best.append(a)
        if len(best) == MAX_ACTIONS:
            break

    setup = {"profile": bool(profile and profile.company_name),
             "contacts": await db().fetchval("SELECT count(*) FROM nodes WHERE owner_id = $1 AND kind = 'contact'", owner_id),
             "emails": await db().fetchval("SELECT count(*) FROM messages WHERE owner_id = $1 AND status = 'sent'", owner_id),
             "calls": await db().fetchval("SELECT count(*) FROM calls WHERE owner_id = $1", owner_id)}
    return {"date": now.date().isoformat(), "timezone": str(tz.key), "now": now.isoformat(), "setup": setup,
            "owner": profile.company_name if profile else "", "needs_you": needs_you, "meetings": meetings,
            "since": since_block, "actions": best,
            "counts": {"replies": len(replies), "drafts": len(drafts), "invites": len(pending), "meetings_today": len(meetings),
                       "emails_sent": sent, "replies_received": sum(r["n"] for r in received), "calls": len(calls),
                       "lessons_new": len(new_lessons), "lessons_stronger": len(stronger)}}


class _Briefing(BaseModel):
    lines_zh: list[str]
    lines_en: list[str]


BRIEFING = """You write the owner's morning briefing for Bridge, an AI sales agent working for a Chinese exporter.
Write 5 to 8 short lines in Simplified Chinese (lines_zh), and the same lines in English (lines_en), same order.
Use ONLY the facts given: every number must match the counts exactly, every name must appear in the facts.
Never invent replies, meetings, prices or results. Order: what needs the owner now, today's meetings, what happened
since yesterday (calls and what they taught; say "演练" / "practice" for rehearsals and browser practice calls),
then the single most important next step. Plain, warm, businesslike; times in the owner's own time (北京时间 for
Asia/Shanghai). If nothing happened, say so in one line and suggest the next step."""


def _compact(f: dict) -> dict:
    """The facts the briefing may use (no ids or links)."""
    name = lambda p: (p or {}).get("company") or (p or {}).get("name")  # noqa: E731
    s = f["since"]
    return {
        "date": f["date"], "owner_timezone": f["timezone"], "counts": f["counts"],
        "replies_waiting": [{"from": name(r["contact"]), "intent": r["intent"]} for r in f["needs_you"]["replies"]],
        "drafts_waiting": [{"to": name(d["contact"]), "kind": d["kind"], "has_confirm_placeholders": d["has_placeholder"]}
                           for d in f["needs_you"]["drafts"]],
        "invites_waiting": [{"with": name(m["contact"]), "our_time": m["ours_zh"], "their_time": m["theirs"]}
                            for m in f["needs_you"]["invites"]],
        "meetings_today": [{"with": name(m["contact"]), "our_time": m["ours_zh"], "their_time": m["theirs"]} for m in f["meetings"]],
        "since_yesterday": {
            "emails_sent": s["emails_sent"], "replies_by_intent": s["replies"],
            "calls": [{"with": name(k["contact"]), "kind": k["channel"], "outcome": k["outcome"], "minutes": round((k["duration_s"] or 0) / 60, 1),
                       "summary": k["summary"]} for k in s["calls"]],
            "lessons_new": [{"text": l["title"], "source": {"practice": "practice call", "zhihu": "Zhihu exporter posts"}.get(
                l["source"], "real conversation")} for l in s["lessons_new"]],
            "lessons_stronger": [{"text": l["title"], "strength": l["strength"]} for l in s["lessons_stronger"]],
        },
        "next_actions": [a["en"] for a in f["actions"]],
    }


def _digest(f: dict) -> str:
    return hashlib.sha256(json.dumps(_compact(f), sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


async def save_cached_briefing(owner_id: str, f: dict, zh: list[str], en: list[str]) -> None:
    """Store a briefing for these facts (the demo loader: same data, same lines, no AI call)."""
    await db().execute(
        """INSERT INTO owner_briefings (owner_id, day, facts_hash, lines_zh, lines_en) VALUES ($1, $2, $3, $4, $5)
           ON CONFLICT (owner_id, day) DO UPDATE SET facts_hash = EXCLUDED.facts_hash, lines_zh = EXCLUDED.lines_zh,
               lines_en = EXCLUDED.lines_en, created_at = now()""",
        owner_id, datetime.fromisoformat(f["date"]).date(), _digest(f), zh, en)


async def briefing(owner_id: str, f: dict, refresh: bool = False) -> dict:
    compact = _compact(f)
    digest = _digest(f)
    day = datetime.fromisoformat(f["date"]).date()
    row = await db().fetchrow("SELECT facts_hash, lines_zh, lines_en, created_at FROM owner_briefings WHERE owner_id = $1 AND day = $2",
                              owner_id, day)
    if row and row["facts_hash"] == digest and not refresh:
        return {"zh": row["lines_zh"], "en": row["lines_en"], "written_at": row["created_at"].isoformat(), "cached": True}
    b = await ai.ask_json(BRIEFING, json.dumps(compact, ensure_ascii=False, indent=1), _Briefing)
    zh, en = [l.strip() for l in b.lines_zh if l.strip()][:8], [l.strip() for l in b.lines_en if l.strip()][:8]
    written = await db().fetchval(
        """INSERT INTO owner_briefings (owner_id, day, facts_hash, lines_zh, lines_en) VALUES ($1, $2, $3, $4, $5)
           ON CONFLICT (owner_id, day) DO UPDATE SET facts_hash = EXCLUDED.facts_hash, lines_zh = EXCLUDED.lines_zh,
               lines_en = EXCLUDED.lines_en, created_at = now()
           RETURNING created_at""", owner_id, day, digest, zh, en)
    return {"zh": zh, "en": en, "written_at": written.isoformat(), "cached": False}


NEW_ACCOUNT = {
    "zh": ["欢迎使用 Bridge！先在设置里介绍你的公司，再去“发现”找到第一批海外买家。",
           "Bridge 会用对方的语言写第一封邮件，你批准后才会发送。",
           "每一次邮件往来和通话都会沉淀为经验，下一次联系时自动用上。"],
    "en": ["Welcome to Bridge! Start by telling it about your company in Settings, then find your first overseas buyers in Discover.",
           "Bridge writes the first email in their language, and nothing is sent until you approve it.",
           "Every email and call becomes a lesson that the next conversation uses."],
}


async def today(owner_id: str, refresh: bool = False, now: Optional[datetime] = None) -> dict:
    f = await facts(owner_id, now)
    if not f["setup"]["contacts"] and not f["setup"]["calls"]:  # a brand-new account: no AI call for an empty day
        f["briefing"] = {**NEW_ACCOUNT, "new_account": True}
        f["moments"] = []
        return f
    from playbook.usage import moments
    f["moments"] = await moments(owner_id, 2)  # the "it learned" examples (not part of the briefing's facts)
    try:
        f["briefing"] = await briefing(owner_id, f, refresh)
    except Exception as e:
        import ai
        busy = isinstance(e, ai.AIUnavailable)
        if not busy:
            logger.exception("briefing failed")
        f["briefing"] = {"zh": [], "en": [],  # the rest of Today still shows; only the AI summary is missing
                         "error": ai.UNAVAILABLE if busy else "Something went wrong. Try refreshing in a minute.",
                         "error_zh": "AI 服务繁忙或无法连接，请稍后再试。" if busy else "出了点问题，请稍后刷新。"}
    return f
