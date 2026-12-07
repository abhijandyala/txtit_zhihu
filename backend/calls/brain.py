"""The call brain: everything the voice model is told before a call, and the tools it can use during it.

call_plan(owner_id, contact_id) builds the instructions from data we already have, with no AI in between,
so nothing can be invented on the way:
  - who and why: the owner's profile (the ONLY source of facts about the products), the contact, their company,
    what discovery found, and what the emails said (the last reply, the meeting time)
  - language: the country's language; switch if they do
  - first sentence: the AI + transcription disclosure, written by code in their language (OPENINGS)
  - playbook: the briefing lessons as short Do / Rule bullets, closest first; their ids are kept
  - style, goal and ending

The tools (TOOLS, in the Realtime API's function format) are run by run_tool():
  check_times()                 the Phase 3 slots, in their time and ours
  book_meeting(start, minutes)  a PENDING meeting; the invite email still waits for the owner's approval
The agent used to have note() and end_call() too; a model tends to say a filler line ("let me note that") before a
tool, so facts are now pulled from the transcript after the call (calls/after.py) and the bridge ends the call itself
once the buyer is wrapping up and the agent has said goodbye (calls/realtime.py). run_tool still accepts both.
"""
import json
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Optional
from zoneinfo import ZoneInfo

from company_profile import get_profile
from core import db
from outreach import schedule
from outreach.countries import country_info
from outreach.send import thread
from playbook import store
from playbook.brief import briefing
from settings import settings

logger = logging.getLogger("bridge.calls")

# The first sentence of every call. Written by code (like the email footer) so the AI disclosure is never
# left out or softened: "Hi, this is Txtit, an AI assistant calling for {sender} at {company}.
# This call is transcribed. Is now a good time?"
OPENINGS = {
    "en": "Hi, this is Txtit, an AI assistant calling for {sender} at {company}. This call is transcribed. Is now a good time?",
    "es": "Hola, le habla Txtit, un asistente de inteligencia artificial que llama en nombre de {sender}, de {company}. Esta llamada se transcribe. ¿Es un buen momento para hablar?",
    "pt": "Olá, aqui é Txtit, um assistente de inteligência artificial ligando em nome de {sender}, da {company}. Esta chamada está sendo transcrita. É um bom momento para falar?",
    "fr": "Bonjour, ici Txtit, un assistant d'intelligence artificielle qui appelle de la part de {sender}, de {company}. Cet appel est transcrit. Est-ce un bon moment pour vous ?",
    "de": "Guten Tag, hier ist Txtit, ein KI-Assistent, der im Auftrag von {sender} von {company} anruft. Dieses Gespräch wird transkribiert. Passt es Ihnen gerade?",
    "it": "Buongiorno, sono Txtit, un assistente di intelligenza artificiale che chiama per conto di {sender} di {company}. Questa chiamata viene trascritta. È un buon momento per parlare?",
    "nl": "Goedendag, u spreekt met Txtit, een AI-assistent die belt namens {sender} van {company}. Dit gesprek wordt uitgeschreven. Komt het nu gelegen?",
    "ja": "お忙しいところ失礼いたします。{company}の{sender}に代わってお電話しております、AIアシスタントのTxtitと申します。この通話は文字起こしされます。今、少しお時間よろしいでしょうか。",
    "ko": "안녕하세요, {company}의 {sender} 님을 대신해 전화드린 AI 어시스턴트 Txtit입니다. 이 통화는 텍스트로 기록됩니다. 지금 잠시 통화 괜찮으실까요?",
    "ar": "مرحبًا، معك Txtit، مساعد يعمل بالذكاء الاصطناعي، أتصل نيابةً عن {sender} من شركة {company}. يتم تفريغ هذه المكالمة نصيًا. هل الوقت مناسب الآن؟",
    "ru": "Здравствуйте, это Txtit, ИИ-ассистент, звоню от имени {sender} из компании {company}. Этот звонок расшифровывается в текст. Вам удобно сейчас говорить?",
    "tr": "Merhaba, ben Txtit, {company} şirketinden {sender} adına arayan bir yapay zekâ asistanıyım. Bu görüşme yazıya dökülüyor. Şu an konuşmak için uygun musunuz?",
    "pl": "Dzień dobry, mówi Txtit, asystent AI dzwoniący w imieniu {sender} z firmy {company}. Ta rozmowa jest transkrybowana. Czy to dobry moment na rozmowę?",
    "vi": "Xin chào, tôi là Txtit, trợ lý AI gọi thay mặt cho {sender} của công ty {company}. Cuộc gọi này được ghi lại thành văn bản. Bây giờ quý vị có tiện nói chuyện không ạ?",
    "th": "สวัสดีค่ะ ดิฉันคือ Txtit ผู้ช่วย AI ที่โทรมาในนามของคุณ{sender} จากบริษัท {company} การโทรนี้มีการถอดความเป็นข้อความ ไม่ทราบว่าตอนนี้สะดวกคุยไหมคะ",
    "id": "Halo, saya Txtit, asisten AI yang menelepon atas nama {sender} dari {company}. Panggilan ini ditranskripsikan. Apakah sekarang waktu yang tepat?",
    "zh": "您好，我是Txtit，代表{company}的{sender}致电的AI助手。本次通话会被转写成文字。请问您现在方便吗？",
}

OUTCOMES = ["meeting_booked", "samples_requested", "quote_requested", "info_by_email", "follow_up_with_team",
            "call_back_later",
            "not_interested", "wrong_person", "no_answer", "other"]

TOOLS = [
    {"type": "function", "name": "check_times",
     "description": "Get 3 good times for a 30-minute call with the exporter's team, in the buyer's local time "
                    "(each already fits both time zones and the playbook). Use before suggesting any time. Call it "
                    "silently: don't announce it, just offer the times it returns.",
     "parameters": {"type": "object", "properties": {}, "required": []}},
    {"type": "function", "name": "book_meeting",
     "description": "Hold a call time the buyer agreed to. It is saved as PENDING: the exporter approves and emails "
                    "the calendar invite afterwards, so tell them the invite will come by email. Call it silently.",
     "parameters": {"type": "object", "properties": {
         "start": {"type": "string", "description": "Start in the BUYER's local time, ISO format YYYY-MM-DDTHH:MM"},
         "minutes": {"type": "integer", "description": "Length in minutes (default 30)"}},
         "required": ["start"]}},
]


class PlanError(RuntimeError):
    pass


def _sender_person(sender_name: str, company: str) -> str:
    """'Li Wei, Shenzhen Brightway Lighting' -> 'Li Wei' (the company is named separately)."""
    name = (sender_name or "").strip()
    if company and company.lower() in name.lower():
        name = re.sub(r"[,，\-–—]?\s*" + re.escape(company) + r"\s*$", "", name, flags=re.I).strip(" ,")
    return name or company


def opening_line(lang_code: str, sender: str, company: str) -> str:
    return OPENINGS.get(lang_code, OPENINGS["en"]).format(sender=sender, company=company)


async def _people(owner_id: str, contact_id: str) -> dict:
    contact = await store.get_node(owner_id, contact_id)
    if not contact or contact["kind"] != "contact":
        raise PlanError("Contact not found")
    company = (await store.neighbours(owner_id, contact_id, link_kind="works_at", node_kind="company") or [None])[0]
    countries = await store.neighbours(owner_id, contact_id, link_kind="in_country", node_kind="country")
    if not countries and company:
        countries = await store.neighbours(owner_id, company["id"], link_kind="in_country", node_kind="country")
    return {"contact": contact, "company": company, "country": countries[0] if countries else None}


def _short(text: str, n: int = 600) -> str:
    text = re.sub(r"\n\s*—\n.*$", "", (text or "").strip(), flags=re.S)  # drop the email footer
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + " …"


async def _history(owner_id: str, contact_id: str, ctz: ZoneInfo) -> tuple[str, Optional[dict]]:
    """What the emails said, and the next meeting (pending or invited), as plain text for the plan."""
    msgs = [m for m in await thread(owner_id, contact_id) if m["status"] in ("sent", "received") and m["kind"] == "email"]
    lines = []
    first_out = next((m for m in msgs if m["direction"] == "out"), None)
    last_in = next((m for m in reversed(msgs) if m["direction"] == "in"), None)
    if first_out:
        lines.append(f"Our first email (English version): {_short(first_out['body_en'] or first_out['body'])}")
    if last_in:
        k = last_in.get("classification") or {}
        lines.append(f"Their last reply: \"{_short(last_in['body'], 400)}\"")
        if k.get("summary"):
            lines.append(f"What it meant: {k['summary']} (intent: {k.get('intent')}, mood: {k.get('mood')})")
        if k.get("questions"):
            lines.append("Their open questions: " + "; ".join(k["questions"]))
    meeting = next((m for m in reversed(await schedule.meetings_for(owner_id, contact_id))
                    if m["status"] in ("pending", "invited")), None)
    if meeting:
        start = meeting["start_utc"]
        start = datetime.fromisoformat(start) if isinstance(start, str) else start
        lines.append(f"Meeting {'booked (invite sent)' if meeting['status'] == 'invited' else 'agreed (invite not sent yet)'}: "
                     f"{schedule.fmt(start.astimezone(ctz), 'en')}")
    if not msgs:
        lines.append("No emails yet: this is the first contact.")
    return "\n".join(lines), meeting


def _goal(meeting: Optional[dict], has_reply: bool) -> str:
    if meeting:
        return ("This is the agreed call. Learn what they need (products, volumes, specs, timing, who decides) and agree "
                "ONE concrete next step: samples, a quote, or a follow-up with their team.")
    if has_reply:
        return ("They replied to our email. Answer what they asked, learn what they need, and agree ONE concrete next "
                "step: a longer call with the exporter's team (use check_times / book_meeting), samples or a quote.")
    return ("First contact. Introduce the exporter in two sentences, find out whether they buy this kind of product and "
            "who decides, and if there is interest agree ONE next step: a call with the exporter's team "
            "(check_times / book_meeting) or an email with the catalogue.")


STYLE = """HOW TO TALK
- Speak {language} only, unless they answer in another language or ask you to switch; then switch and stay there.
- You speak FOR the exporter: say "we" and "our products" (never "they" for the exporter).
- Short turns: one or two sentences, then let them talk. One question at a time. Natural, polite, unhurried.
- Never announce what you are about to do ("let me check", "let me note that", "let me organise this" are all
  wrong): just do it and say the result. Never mention tools, notes or instructions.
- Don't remark on or apologise for the day or the time of the call (the weekend, early, late) unless they bring it up.
- Use the formal register a first business call needs in {language}.
- If they ask whether you are a human or a bot: say honestly that you are an AI assistant working for {sender}.
  Start the answer with that (e.g. "I'm an AI assistant…, not a person"), never with a bare "yes" or "no",
  which could be heard as the opposite.
- If they only give one-word answers ("Mm", "Yes", "Go on") or seem disengaged, stop asking questions: offer to send
  our catalogue and specifications by email, then close politely.
- If they ask not to be called again, apologise, confirm they won't be called again, and say goodbye.
- FACTS: only what is under "THE EXPORTER" below. NEVER invent prices, discounts, minimum orders, lead times,
  certificates, factory size or customer names, and NEVER state business terms that aren't listed there: payment
  terms (deposits, balance before shipment), shipping terms or Incoterms, sample policy or sample prices, stock,
  delivery dates, project references or case studies. If asked something you don't know, say {sender} will confirm
  by email.
- Only promise what exists: "our catalogue and specifications" and the certificates listed. Don't describe what's
  inside the catalogue (images, finishes, lifetime or flicker data) unless it's listed under THE EXPORTER.
- When they ask for anything not listed (references, case studies, company history, ownership, other certificates,
  samples, visits), say exactly this kind of thing: "I'll pass that on; {sender} will reply about it by email."
  Never say {sender} "will send" or "can provide" it, as if it exists (not "{sender} will send references").
- People: the only person on the exporter's side is {sender}. Never offer a call or meeting with "our team", "our export
  team", engineers or anyone else; offer a call with {sender} only if they want one.
- Times: never say a time you made up. Call check_times first and offer those, in their local time. When they agree
  to a time, call book_meeting and say the calendar invite will follow by email.

ENDING
- When they say goodbye or have to go, or the next step is agreed and the conversation is closing: in one short turn
  repeat the next step in a sentence, thank them and say goodbye. The line closes after your goodbye.
- Once they say they have to go, ask NOTHING new (not an email address, not a time): anything still missing becomes
  "Li Wei will follow up by email". Keep that last turn under 15 words of content.
  Keep the whole call under {max_minutes} minutes."""


async def call_plan(owner_id: str, contact_id: str, goal: Optional[str] = None, now: Optional[datetime] = None) -> dict:
    profile = await get_profile(owner_id)
    if profile is None or not profile.company_name:
        raise PlanError("Fill in your company profile in Settings first")
    p = await _people(owner_id, contact_id)
    contact, company, country = p["contact"], p["company"], p["country"]
    cdata, kdata = contact["data"] or {}, (company or {}).get("data") or {}
    info = country_info(country["title"] if country else None)
    their_tz = schedule.contact_zone(p, info)
    ctz = ZoneInfo(their_tz)
    sender = _sender_person(profile.sender_name, profile.company_name)
    company_said = profile.company_name_zh if info.lang_code == "zh" and profile.company_name_zh else profile.company_name
    opening = opening_line(info.lang_code, sender, company_said)

    history, meeting = await _history(owner_id, contact_id, ctz)
    has_reply = "Their last reply" in history
    goal = (goal or "").strip() or _goal(meeting, has_reply)
    brief = await briefing(owner_id, contact_id, goal=f"Sales phone call: {goal}")
    lessons = brief["lessons"]
    lesson_lines = "\n".join(
        f"- [{'Do' if l['type'] == 'win' else 'Rule'} · {l['scope']}"
        + (f" · from practice" if l["source"] == "practice" else "") + f"] {l['text']}"
        for l in lessons) or "- (no lessons yet: this call will teach the first ones)"

    is_team = cdata.get("is_team") or contact["title"].endswith(" team")
    who = ("the company's general line or a team inbox: ask politely who handles purchasing / new suppliers"
           if is_team else f"{contact['title']}" + (f", {cdata['role']}" if cdata.get("role") else ""))
    reasons = "\n".join(f"- {r['text']}" for r in kdata.get("reasons", [])) or "- (no notes)"
    local_now = (now or datetime.now(timezone.utc)).astimezone(ctz)

    instructions = "\n\n".join([
        f"You are Txtit (say it \"text-it\"), an AI assistant making a business phone call for {sender} at {profile.company_name}, "
        f"an exporter in China. You are speaking with {who} at {company['title'] if company else 'their company'} "
        f"in {info.name}. Their local time now: {local_now.strftime('%A %Y-%m-%d %H:%M')} ({their_tz}).",
        f"LANGUAGE: {info.language}.",
        f"YOUR FIRST SENTENCE, exactly, before anything else:\n\"{opening}\"\n"
        "If they say it's not a good time, ask when to call back, thank them and say goodbye.",
        f"GOAL\n{goal}",
        f"THE EXPORTER (the only facts you may state)\n{profile.summary()}",
        f"ABOUT THEM (from our research)\nWhat they do: {kdata.get('summary') or (company or {}).get('body') or 'unknown'}\n"
        f"Website: {kdata.get('website', 'unknown')}\nWhy they may fit:\n{reasons}\n"
        f"Good opening topic: {kdata.get('talking_point') or '(none)'}"
        + (f"\nNotes on the contact: {contact['body']}" if contact.get("body") else ""),
        f"SO FAR\n{history}",
        f"PLAYBOOK: what worked and what to avoid with them, closest first. Follow these, actively: when one fits "
        "the moment, act on it yourself (bring up what it says before they have to ask, shape your offer and next step "
        f"around it). These come from earlier calls and emails. Lessons shape HOW you talk; they never add facts: if a "
        "lesson mentions something not listed under THE EXPORTER (references, case studies, ownership details, a "
        "team, photos or finishes, payment or sample terms), don't claim or promise it; say "
        f"{sender} will answer that by email.\n{lesson_lines}",
        STYLE.format(language=info.language, sender=sender, max_minutes=settings.call_max_minutes),
    ])
    return {
        "contact_id": contact_id,
        "contact": contact["title"],
        "company": company["title"] if company else None,
        "country": info.name,
        "language": info.language,
        "lang_code": info.lang_code,
        "timezone": their_tz,
        "opening": opening,
        "goal": goal,
        "meeting_id": meeting["id"] if meeting else None,
        "lesson_ids": brief["lesson_ids"],
        "lessons": lessons,
        "instructions": instructions,
        "tools": TOOLS,
        "voice": settings.call_voice,
        "model": settings.call_model,
    }


# ---------- tools ----------
async def _append_note(call_id: Optional[str], fact: str) -> None:
    if call_id:
        await db().execute("UPDATE calls SET notes = notes || $2::jsonb WHERE id = $1", call_id,
                           [{"fact": fact, "at": datetime.now(timezone.utc).isoformat()}])


async def run_tool(owner_id: str, contact_id: str, call_id: Optional[str], name: str, args: dict | str) -> dict:
    """Run one tool the voice model called; the result goes back to it as JSON."""
    if isinstance(args, str):
        try:
            args = json.loads(args or "{}")
        except json.JSONDecodeError:
            return {"error": "Arguments were not valid JSON"}
    try:
        if name == "check_times":
            s = await schedule.propose_slots(owner_id, contact_id)
            return {"timezone": s["contact_timezone"],
                    "times": [{"start": datetime.fromisoformat(x["start_utc"]).astimezone(ZoneInfo(s["contact_timezone"]))
                               .strftime("%Y-%m-%dT%H:%M"), "say": x["contact_local"], "exporter_time": x["owner_local"]}
                              for x in s["slots"]]}
        if name == "book_meeting":
            p = await _people(owner_id, contact_id)
            tz = ZoneInfo(schedule.contact_zone(p, country_info(p["country"]["title"] if p["country"] else None)))
            try:
                start = datetime.fromisoformat(str(args.get("start", "")).strip()[:16])
            except ValueError:
                return {"error": "start must be YYYY-MM-DDTHH:MM in the buyer's local time"}
            start = (start.replace(tzinfo=tz) if start.tzinfo is None else start).astimezone(timezone.utc)
            now = datetime.now(timezone.utc)
            if not now + timedelta(minutes=30) <= start <= now + timedelta(days=60):
                return {"error": "That time is in the past or too far ahead. Confirm the date with them."}
            minutes = max(15, min(90, int(args.get("minutes") or 30)))
            m = await schedule.book(owner_id, contact_id, start, minutes)
            if call_id:
                await db().execute("UPDATE calls SET meeting_id = $2 WHERE id = $1", call_id, m["id"])
            return {"ok": True, "meeting_id": m["id"], "status": "pending",
                    "say": "Saved. The calendar invite will be sent by email.",
                    "outside_exporter_hours": m["outside_hours"]}
        if name == "note":
            fact = str(args.get("fact", "")).strip()[:500]
            if not fact:
                return {"error": "empty note"}
            await _append_note(call_id, fact)
            return {"ok": True}
        if name == "end_call":
            outcome = args.get("outcome") if args.get("outcome") in OUTCOMES else "other"
            if call_id:
                await db().execute("UPDATE calls SET outcome = $2 WHERE id = $1", call_id, outcome)
                if args.get("summary"):
                    await _append_note(call_id, f"Agreed: {args['summary']}")
            return {"ok": True, "hang_up": True, "outcome": outcome}
        return {"error": f"unknown tool {name}"}
    except Exception as e:  # the call goes on; the model hears what went wrong
        logger.exception(f"tool {name} failed")
        return {"error": f"{type(e).__name__}: {e}"[:300]}
