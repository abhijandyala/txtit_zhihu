"""After the call: what happened, what it taught, and what to send next.

after_call(owner_id, call_id) runs once when any call ends (phone, browser or rehearsal):
  1. summary in English and Chinese, the outcome, the next step, and what the owner must confirm
     (the agent's own end_call outcome wins when it gave one)
  2. English + Chinese for every transcript line
  3. learning: the transcript goes through learn_from (channel "call"); browser and rehearsal calls are
     practice (their lessons are marked so and never move a real lesson)
  4. a follow-up email in their language, as an unsent draft for the owner's approval (Phase 3 rules apply when
     it's sent). Skipped when they're not interested, nobody answered, or a meeting was booked (the invite,
     already drafted by book_meeting, is the follow-up).
Results are saved on the calls row: summary, summary_zh, outcome, learned, follow_up_id, processed_at.
"""
import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Literal, Optional

from pydantic import BaseModel

import ai
from calls import live
from calls.brain import OUTCOMES, _people, _sender_person
from calls.translate import translate_lines
from company_profile import get_profile
from core import db
from outreach.countries import country_info
from outreach.send import is_blocked
from outreach.write import footer
from playbook.learn import Interaction
from playbook.merge import learn_from

logger = logging.getLogger("bridge.calls")

NO_FOLLOW_UP = ("not_interested", "no_answer", "wrong_person", "meeting_booked")
Outcome = Literal["meeting_booked", "samples_requested", "quote_requested", "info_by_email", "follow_up_with_team",
                  "call_back_later", "not_interested", "wrong_person", "no_answer", "other"]


class _Summary(BaseModel):
    summary_en: str        # 2-4 sentences: who, what they need, how it went
    summary_zh: str
    outcome: Outcome
    next_step_en: str      # one sentence
    next_step_zh: str
    to_confirm: list[str]  # things we promised to check or they asked that the profile doesn't answer (English)
    facts: list[str]       # useful facts the buyer gave: volumes, needs, projects, who decides, timing, objections
    opted_out: bool = False  # they clearly asked not to be called or contacted again


SUMMARY = """You summarise a sales phone call made by Bridge (an AI assistant) for a Chinese exporter, for the exporter's
owner. Be factual: only what was said. summary_en / summary_zh: 2-4 sentences (who they are, what they need, how it
went, their mood). outcome: the best fit. next_step: the one agreed next step (or "none"). to_confirm: anything we
promised to check, or that they asked and we couldn't answer (e.g. a certificate, a price), as short English items.
facts: the useful facts the buyer gave (volumes, needs, projects, who decides, timing, objections), short English items,
only what they actually said. opted_out: true only if they clearly asked not to be called or contacted again
("don't call me again", "remove us from your list", "stop calling"); a plain "not interested" is not enough."""


class _FollowUp(BaseModel):
    subject: str
    body: str          # in their language, signed with the sender name, no footer
    subject_en: str
    body_en: str
    subject_zh: str
    body_zh: str
    attach: list[str]  # files the owner should attach, in English (e.g. "Product catalogue (PDF)")


FOLLOW_UP = """Write a short follow-up email after a phone call, from a Chinese exporter to the buyer, in {language},
formal register. Under 140 words. Thank them for the call, recap the agreed next step in one sentence, and deliver
what was promised (if documents were promised, say they are attached). Never state a fact that isn't in the
exporter profile: for anything still to be confirmed (e.g. a certificate, a price), write a short placeholder in
square brackets in English for the owner to fill, like [confirm PSE status]. Sign with the sender name exactly as given.
No footer. Also give English (subject_en/body_en) and Simplified Chinese (subject_zh/body_zh) versions of the same email,
and attach = the files to attach."""


def transcript_text(lines: list[dict]) -> str:
    return "\n".join(f"{'Bridge (us)' if l['who'] == 'agent' else 'Them'}: {l['text']}" for l in lines)


async def _follow_up(owner_id: str, call: dict, people: dict, s: _Summary, text: str) -> Optional[str]:
    contact = people["contact"]
    email = (contact.get("data") or {}).get("email", "")
    if s.outcome in NO_FOLLOW_UP or call.get("meeting_id"):
        return None
    if email and await is_blocked(owner_id, email):
        return None
    from calls.rules import blocked
    if await blocked(owner_id, contact):  # by phone number, or a "stop" from another address
        return None
    profile = await get_profile(owner_id)
    info = country_info(people["country"]["title"] if people["country"] else None)
    lang = call.get("language") or info.language
    notes = "\n".join(f"- {n['fact']}" for n in call.get("notes") or []) or "(none)"
    f = await ai.ask_json(
        FOLLOW_UP.format(language=lang),
        f"EXPORTER PROFILE:\n{profile.summary()}\nSender name: {profile.sender_name or profile.company_name}\n\n"
        f"TO: {contact['title']} at {people['company']['title'] if people['company'] else 'their company'} ({info.name})\n\n"
        f"CALL SUMMARY: {s.summary_en}\nNEXT STEP: {s.next_step_en}\nTO CONFIRM: {'; '.join(s.to_confirm) or 'nothing'}\n"
        f"NOTES TAKEN:\n{notes}\n\nTRANSCRIPT:\n{text}", _FollowUp)
    source = (contact.get("data") or {}).get("email_source") or ((people["company"] or {}).get("data") or {}).get("website", "")
    lang_code = info.lang_code if lang == info.language else "en"
    msg_id = f"m_{uuid.uuid4().hex[:16]}"
    await db().execute(
        """INSERT INTO messages (id, owner_id, contact_id, direction, status, kind, language, subject, body, body_en, body_zh,
                                 subject_en, subject_zh, real_to_email, lesson_ids, classification)
           VALUES ($1, $2, $3, 'out', 'draft', 'email', $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)""",
        msg_id, owner_id, contact["id"], lang, f.subject.strip(),
        f.body.strip() + "\n\n—\n" + footer(lang_code, source),
        f.body_en.strip() + "\n\n—\n" + footer("en", source), f.body_zh.strip() + "\n\n—\n" + footer("zh", source),
        f.subject_en.strip(), f.subject_zh.strip(), email, call.get("briefing_lesson_ids") or [],
        {"follow_up_of_call": call["id"], "attach": f.attach, "to_confirm": s.to_confirm})
    return msg_id


async def apply_opt_out(owner_id: str, call: dict, contact: dict) -> str:
    """The buyer asked on the call not to be contacted again. On a real phone call: block their email and number (the
    do-not-contact list stops every email, invite and call). Practice calls (rehearsal / browser) only note it."""
    from calls.rules import phone_key
    from outreach.send import block
    d = contact.get("data") or {}
    if call["channel"] != "phone":
        return "practice call: noted, nothing blocked"
    reason = f"Asked on a call ({call['id']}) not to be contacted again"
    if d.get("email"):
        await block(owner_id, d["email"], reason)
    if d.get("phone"):
        await block(owner_id, phone_key(d["phone"]), reason)
    return "blocked: " + ", ".join(x for x in (d.get("email"), d.get("phone")) if x)


async def after_call(owner_id: str, call_id: str) -> dict:
    call = dict(await db().fetchrow("SELECT * FROM calls WHERE owner_id = $1 AND id = $2", owner_id, call_id))
    if call.get("processed_at"):
        return call
    lines = call["transcript"] or []
    people = await _people(owner_id, call["contact_id"])
    try:
        if not any(l["who"] == "them" for l in lines):
            await db().execute(
                """UPDATE calls SET summary = 'No conversation: nobody answered or the call dropped.',
                       summary_zh = '没有通话：无人接听或通话中断。', outcome = COALESCE(NULLIF(outcome, ''), 'no_answer'),
                       processed_at = now() WHERE id = $1""", call_id)
            return dict(await db().fetchrow("SELECT * FROM calls WHERE id = $1", call_id))

        text = transcript_text(lines)
        notes = "\n".join(f"- {n['fact']}" for n in call.get("notes") or [])
        practice = call["channel"] in ("rehearsal", "browser")
        country = people["country"]["title"] if people["country"] else None

        async def summarise() -> _Summary:
            return await ai.ask_json(SUMMARY, f"Agent's own outcome: {call['outcome'] or 'none'}\nNotes:\n{notes or '(none)'}"
                                              f"\n\nTRANSCRIPT ({call['language']}):\n{text}", _Summary)

        async def learn() -> dict:
            return await learn_from(owner_id, Interaction(
                text=f"{text}\n\nNotes taken: {notes or 'none'}"[:60_000], channel="call",
                source="practice" if practice else "conversation", contact=people["contact"]["title"],
                company=people["company"]["title"] if people["company"] else None, country=country,
                outcome=call["outcome"] or None))

        needs_translation = not all(l.get("en") for l in lines)
        s, learned, translated = await asyncio.gather(
            summarise(), learn(),
            translate_lines(lines, call["language"]) if needs_translation else asyncio.sleep(0, result=lines))
        outcome = call["outcome"] if call["outcome"] in OUTCOMES else s.outcome
        if call.get("meeting_id"):
            outcome = "meeting_booked"
        if s.opted_out:
            outcome = s.outcome = "not_interested"  # no follow-up email either
            done = await apply_opt_out(owner_id, call, people["contact"])
            s.facts = [f"Asked not to be contacted again ({done})", *s.facts]
            if call.get("notes"):  # the facts list below only fills empty notes: add this one explicitly
                call["notes"] = [{"fact": s.facts[0], "at": datetime.now(timezone.utc).isoformat()}, *call["notes"]]
                await db().execute("UPDATE calls SET notes = $2 WHERE id = $1", call_id, call["notes"])
            logger.info(f"call {call_id}: the buyer opted out; {done}")
        s.outcome = outcome
        if not call.get("notes") and s.facts:  # the facts the agent no longer notes during the call
            now_iso = datetime.now(timezone.utc).isoformat()
            call["notes"] = [{"fact": f, "at": now_iso} for f in s.facts[:12]]
            await db().execute("UPDATE calls SET notes = $2 WHERE id = $1", call_id, call["notes"])
        follow_up_id = await _follow_up(owner_id, call, people, s, text)
        brief = lambda nodes: [{"id": n["id"], "title": n["title"], "strength": n["strength"],  # noqa: E731
                                "source": (n.get("data") or {}).get("source", "conversation"),
                                "zh": (n.get("data") or {}).get("zh")} for n in nodes]
        summary_learned = {"interaction_id": learned["interaction"]["id"], "source": "practice" if practice else "conversation",
                           "mood": learned["mood"], "created": brief(learned["created"]),
                           "strengthened": brief(learned["strengthened"]), "weakened": brief(learned["weakened"])}
        await db().execute(
            """UPDATE calls SET summary = $2, summary_zh = $3, outcome = $4, next_step = $5, next_step_zh = $6,
                   to_confirm = $7, learned = $8, transcript = $9, follow_up_id = $10,
                   after_error = NULL WHERE id = $1""",
            call_id, s.summary_en, s.summary_zh, outcome, s.next_step_en, s.next_step_zh, s.to_confirm,
            summary_learned, translated, follow_up_id)
        try:  # which lessons the agent carried into this call, and which it actually applied (with the quote)
            from playbook.usage import record_call
            await record_call(owner_id, call_id)
        except Exception:
            logger.exception("recording lesson use failed")
        await db().execute("UPDATE calls SET processed_at = now() WHERE id = $1", call_id)  # last: everything is saved
        logger.info(f"after call {call_id}: {outcome}; learned {len(learned['created'])} new / "
                    f"{len(learned['strengthened'])} stronger; follow-up {'drafted' if follow_up_id else 'not needed'}")
    except Exception as e:
        logger.exception(f"after-call processing failed for {call_id}")
        await db().execute("UPDATE calls SET after_error = $2, processed_at = now() WHERE id = $1", call_id, str(e)[:300])
    finally:
        live.publish(call_id, {"type": "processed"})
    return dict(await db().fetchrow("SELECT * FROM calls WHERE id = $1", call_id))


_running: set[asyncio.Task] = set()


async def retry(owner_id: str, call_id: str) -> Optional[dict]:
    """Run the after-call step again for a call whose processing failed (after_error set). None if not yours."""
    row = await db().fetchrow("SELECT after_error FROM calls WHERE owner_id = $1 AND id = $2", owner_id, call_id)
    if not row:
        return None
    if not row["after_error"]:
        raise ValueError("This call was processed without an error; nothing to retry.")
    await db().execute("UPDATE calls SET processed_at = NULL, after_error = NULL WHERE id = $1", call_id)
    return await after_call(owner_id, call_id)


def schedule_after_call(owner_id: str, call_id: str) -> None:
    """Runs after_call in the background (the call's own task has finished)."""
    task = asyncio.create_task(after_call(owner_id, call_id))
    _running.add(task)
    task.add_done_callback(_running.discard)


async def detail(owner_id: str, call: dict, zh_mode: bool = False) -> dict:
    """A call plus its follow-up draft and meeting, for the API."""
    from outreach.schedule import get_meeting
    from outreach.send import get_message
    out = {k: v for k, v in call.items() if k != "stream_token"}
    out["follow_up"] = await get_message(owner_id, call["follow_up_id"]) if call.get("follow_up_id") else None
    out["meeting"] = await get_meeting(owner_id, call["meeting_id"]) if call.get("meeting_id") else None
    out["processing"] = call.get("processed_at") is None and call.get("status") in ("completed", "failed")
    ids = call.get("briefing_lesson_ids") or []
    rows = await db().fetch("SELECT id, title, lesson_type, scope, data->>'source' AS source, data->>'zh' AS zh FROM nodes "
                            "WHERE owner_id = $1 AND id = ANY($2::text[])", owner_id, ids) if ids else []
    by_id = {r["id"]: r for r in rows}
    out["used_lessons"] = [{"id": i, "text": by_id[i]["title"], "type": by_id[i]["lesson_type"], "scope": by_id[i]["scope"],
                            "source": by_id[i]["source"] or "conversation", "zh": by_id[i]["zh"]} for i in ids if i in by_id]
    if not zh_mode:
        return out
    from zh import zh_many  # AI-written English for 中文 mode: what to confirm, the practice buyer, the notes (cached)
    confirm = [x for x in out.get("to_confirm") or [] if isinstance(x, str)]
    notes = [n.get("fact", "") for n in out.get("notes") or [] if isinstance(n, dict)]
    zh = await zh_many(confirm + notes + ([out["persona"]] if out.get("persona") else []))
    out["to_confirm_zh"] = [zh.get(x.strip(), x) for x in confirm]
    if out.get("persona"):
        out["persona_zh"] = zh.get(out["persona"].strip(), "")
    out["notes"] = [{**n, "fact_zh": zh.get((n.get("fact") or "").strip(), "")} if isinstance(n, dict) else n for n in out.get("notes") or []]
    return out
