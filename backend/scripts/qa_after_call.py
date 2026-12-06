"""QA card 7.11: after-call processing. In-process against bridge_qa (no backend, no voice calls: each case inserts a
finished call with a written transcript and runs calls.after.after_call on it).
  source scripts/qa_env.sh && cd backend && .venv/bin/python -m scripts.qa_after_call

Cases (Spanish buyer, a real phone call in test mode): short "send me info", a long call full of facts, no answer,
hung up early, a booked meeting, a call that applied a lesson, and OpenAI failing mid-processing (+ retry).
Checks: summary in English and Chinese, a known outcome, notes, the to-confirm list, a follow-up draft in Spanish with
[confirm …] placeholders (none after a meeting or a "no"), lessons that are advice and actionable, applied-lesson quotes
that are exact transcript text, the booked meeting on the contact, and after_error + retry.
"""
import asyncio
import json
import re
import uuid

from pydantic import BaseModel

from scripts.qa_common import add_cost, log_case

import ai  # noqa: E402
from calls import after  # noqa: E402
from company_profile import DEMO_PROFILE, save_profile  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from outreach import schedule  # noqa: E402
from playbook import store  # noqa: E402

CARD = "7.11"
OUTCOMES = {"meeting_booked", "samples_requested", "quote_requested", "info_by_email", "follow_up_with_team",
            "call_back_later", "not_interested", "wrong_person", "no_answer", "other"}
OPEN = "Hola, le habla Bridge, un asistente de inteligencia artificial que llama en nombre de Li Wei, de Shenzhen Brightway Lighting. Esta llamada se transcribe. ¿Tiene un momento?"
CASES = {
    "short_info": [("agent", OPEN),
                   ("them", "Ahora mismo no puedo hablar mucho. Mándeme el catálogo y el precio por unidad de los paneles de 2700K por correo."),
                   ("agent", "Claro. Le enviamos el catálogo y las especificaciones por correo, y Li Wei le confirmará el precio. Gracias, adiós."),
                   ("them", "Adiós.")],
    "long_details": [("agent", OPEN),
                     ("them", "Sí. Somos distribuidores en Valencia. Compramos unos dos mil paneles al año para hoteles de cuatro estrellas."),
                     ("agent", "Gracias. ¿Quién decide sobre nuevos proveedores?"),
                     ("them", "Nuestro director de compras, Javier Torres. Revisamos proveedores en enero. Necesitamos el certificado ENEC."),
                     ("agent", "Entendido. Tenemos certificación CE y RoHS; Li Wei le confirmará lo del ENEC por correo."),
                     ("them", "De acuerdo. Envíen el catálogo a compras y hablamos en enero. Adiós."),
                     ("agent", "Perfecto, gracias por su tiempo. Adiós.")],
    "no_answer": [("agent", OPEN)],
    "hung_up_early": [("agent", OPEN), ("them", "¿Quién es? No me interesa, gracias.")],
    "meeting": [("agent", OPEN),
                ("them", "Sí, me interesa. ¿Podemos hablarlo con calma el martes a las diez?"),
                ("agent", "Perfecto, le reservo el martes a las 10:00 hora de Madrid; la invitación le llegará por correo. Gracias, adiós."),
                ("them", "Muy bien, adiós.")],
    "applied": [("agent", OPEN),
                ("them", "Bueno, cuénteme rápido qué ofrecen."),
                ("agent", "Paneles LED delgados con luz cálida de 2700K para hoteles. Si le parece, le envío primero el catálogo y las especificaciones por correo, y después vemos si tiene sentido una reunión."),
                ("them", "Vale, mándelo. Adiós."),
                ("agent", "Gracias, adiós.")],
}


class _LessonVerdict(BaseModel):
    advice: bool       # reusable advice, not a to-do for this one contact
    actionable: bool   # can be followed without facts the exporter hasn't given (prices, references, terms)
    names_ok: bool     # no company or person name in a country/everyone lesson
    reason: str


async def owner() -> str:
    uid = "user_" + uuid.uuid4().hex[:12]
    await db().execute("INSERT INTO users (user_id, email, name) VALUES ($1, $2, 'QA after')", uid, f"{uid}@qa.example")
    await save_profile(uid, DEMO_PROFILE)
    return uid


async def make_call(o: str, name: str, lines, meeting_id=None, lesson_ids=None) -> tuple[str, str]:
    p = await store.ensure_people(o, country="Spain", company=f"{name} Iluminación SL (QA)", contact=f"{name} team")
    cid = p["contact"]["id"]
    await store.update_node(o, cid, data={"email": f"{name}@qa.example", "phone": "+34911000999", "is_team": True})
    call_id = f"call_{uuid.uuid4().hex[:12]}"
    transcript = [{"who": w, "text": t, "t": i * 8.0, "seq": i} for i, (w, t) in enumerate(lines)]
    if meeting_id == "make":
        m = await schedule.book(o, cid, __import__("datetime").datetime(2026, 12, 15, 9, 0, tzinfo=__import__("datetime").timezone.utc))
        meeting_id = m["id"]
    await db().execute("""INSERT INTO calls (id, owner_id, contact_id, channel, status, test_mode, language, duration_s, transcript,
                                            briefing_lesson_ids, meeting_id, started_at, ended_at)
                          VALUES ($1, $2, $3, 'phone', 'completed', true, 'Spanish', $4, $5, $6, $7, now() - interval '2 minutes', now())""",
                       call_id, o, cid, len(lines) * 8, transcript, lesson_ids or [], meeting_id)
    return call_id, cid


def cjk(s: str) -> bool:
    return bool(re.search(r"[一-鿿]", s or ""))


async def main() -> None:
    await init_db()
    o = await owner()
    all_lessons = []
    try:
        # a Spain lesson for the 'applied' call to carry
        les = await store.create_node(o, "lesson", "Offer to email the catalogue and specifications before asking a Spanish buyer for a meeting.",
                                      scope="country", lesson_type="win", data={"source": "conversation", "zh": "先提出发送目录和规格，再约会议。"})
        spain = await store.find_by_title(o, "country", "Spain") or (await store.ensure_people(o, country="Spain"))["country"]
        await store.add_link(o, les["id"], spain["id"], "applies_to")

        results = {}
        for name, lines in CASES.items():
            call_id, cid = await make_call(o, name.replace("_", ""), lines,
                                           meeting_id="make" if name == "meeting" else None,
                                           lesson_ids=[les["id"]] if name == "applied" else None)
            await after.after_call(o, call_id)
            d = dict(await db().fetchrow("SELECT * FROM calls WHERE id = $1", call_id))
            results[name] = (d, cid)
            all_lessons += [(name, x) for x in (d.get("learned") or {}).get("created", [])]
            draft = await db().fetchrow("SELECT language, body, body_zh, subject FROM messages WHERE id = $1", d["follow_up_id"]) if d["follow_up_id"] else None
            print(f"\n[{name}] outcome={d['outcome']} to_confirm={d['to_confirm']} follow_up={'yes' if draft else 'no'} after_error={d['after_error']}")

            base_ok = bool(d["processed_at"]) and not d["after_error"] and d["outcome"] in OUTCOMES
            if name == "no_answer":
                log_case(CARD, "no answer: the standard summary, no AI", "outcome no_answer, fixed en + zh text",
                         f"{d['outcome']} · {d['summary']} / {d['summary_zh']}", d["outcome"] == "no_answer" and cjk(d["summary_zh"]))
                continue
            log_case(CARD, f"{name}: summary in English and Chinese, a known outcome", "both summaries, outcome in the list",
                     f"outcome {d['outcome']}; en {d['summary'][:70]!r}; zh {d['summary_zh'][:30]!r}",
                     base_ok and len(d["summary"]) > 20 and cjk(d["summary_zh"]))
            if name == "short_info":
                ph = bool(draft and "[confirm" in (draft["body"] or "").lower())
                price_tc = any("price" in x.lower() for x in d["to_confirm"] or [])
                log_case(CARD, "short_info: to-confirm has the price; a Spanish follow-up draft with [confirm …] for it",
                         "price in to_confirm; draft in Spanish with a placeholder",
                         f"to_confirm {d['to_confirm']}; draft lang {draft and draft['language']}, placeholder {ph}",
                         d["outcome"] in ("info_by_email", "quote_requested") and price_tc and draft is not None
                         and draft["language"] == "Spanish" and ph)
                if draft:
                    invented = re.findall(r"\b\d+[.,]?\d*\s?(?:€|eur|euros|usd|\$)", (draft["body"] or "").lower())
                    log_case(CARD, "short_info: the draft states no price", "no amounts", invented or "none", not invented)
            if name == "long_details":
                notes = " ".join(n["fact"] for n in d["notes"] or [])
                log_case(CARD, "long_details: notes keep the buyer's facts", "volume 2,000, Javier Torres, January, ENEC",
                         notes[:200], all(k.lower() in notes.lower() for k in ("2", "Javier", "ENEC")) and ("January" in notes or "enero" in notes.lower()))
                log_case(CARD, "long_details: to-confirm has ENEC", "ENEC in to_confirm", d["to_confirm"],
                         any("enec" in x.lower() for x in d["to_confirm"] or []))
            if name == "hung_up_early":
                log_case(CARD, "hung_up_early: not interested, no follow-up email", "not_interested, no draft",
                         f"{d['outcome']}, follow-up {bool(draft)}", d["outcome"] == "not_interested" and not draft)
            if name == "meeting":
                ms = await schedule.meetings_for(o, cid)
                log_case(CARD, "meeting: outcome meeting_booked, no follow-up, the meeting on the contact",
                         "meeting_booked, no draft, 1 meeting", f"{d['outcome']}, draft {bool(draft)}, meetings {[m['status'] for m in ms]}",
                         d["outcome"] == "meeting_booked" and not draft and len(ms) == 1)
            if name == "applied":
                applied = [a for a in d.get("applied_lessons") or [] if a.get("applied")]
                texts = [l["text"] for l in d["transcript"]]
                exact = all(a.get("quote") and any(a["quote"].strip() in t for t in texts) for a in applied)
                log_case(CARD, "applied: the carried lesson is marked applied with an exact quote", "applied, quote = transcript text",
                         [(a.get("title", "")[:40], (a.get("quote") or "")[:60]) for a in applied] or "nothing applied",
                         bool(applied) and exact)
                uses = await db().fetchval("SELECT count(*) FROM links WHERE owner_id = $1 AND kind = 'used_in' AND src = $2", o, les["id"])
                log_case(CARD, "applied: the lesson's timeline records the use", "a used_in link", uses, uses >= 1)

        # lessons: advice, actionable, no names in general lessons
        bad = []
        for name, n in all_lessons:
            node = await store.get_node(o, n["id"])
            v = await ai.ask_json("You review lessons an AI sales agent wrote after a call for a Chinese LED exporter (profile: LED panels, "
                                  "downlights, high-bays, warm 2700K slim panels; 5-year warranty; CE and RoHS; MOQ 500; 30-day lead time; OEM). "
                                  "advice: reusable advice for future calls, not a to-do for this contact. actionable: can be followed "
                                  "without facts the exporter hasn't given (prices, references, other certificates, terms). names_ok: no "
                                  "company or person name if scope is country or everyone.",
                                  f"scope: {node.get('scope')}\nlesson: {node['title']}", _LessonVerdict)
            if not (v.advice and v.actionable and v.names_ok):
                bad.append(f"[{name}/{node.get('scope')}] {node['title'][:90]} → {v.reason[:90]}")
        log_case(CARD, f"lessons written ({len(all_lessons)}) are advice, actionable, no names in general ones", "≥ 90% pass",
                 bad or "all pass", len(bad) <= max(1, len(all_lessons) // 10))
        for b in bad:
            print("   lesson issue:", b)

        # OpenAI fails during processing → after_error, then retry works
        call_id, _ = await make_call(o, "failing", CASES["short_info"])
        real = ai.ask_json

        async def boom(*a, **k):
            raise ai.AIError("QA: the AI service is down")
        ai.ask_json = boom
        try:
            await after.after_call(o, call_id)
        finally:
            ai.ask_json = real
        d = dict(await db().fetchrow("SELECT after_error, processed_at, summary FROM calls WHERE id = $1", call_id))
        log_case(CARD, "OpenAI down during processing", "after_error set, processed (no endless 'summarising')",
                 f"after_error={d['after_error']!r}, processed={bool(d['processed_at'])}", bool(d["after_error"]) and bool(d["processed_at"]))
        await after.retry(o, call_id)
        d = dict(await db().fetchrow("SELECT after_error, processed_at, summary, summary_zh FROM calls WHERE id = $1", call_id))
        log_case(CARD, "retry after the failure (POST /calls/{id}/retry-summary)", "summary filled, after_error cleared",
                 f"after_error={d['after_error']!r}, summary {d['summary'][:60]!r}", not d["after_error"] and len(d["summary"] or "") > 20 and cjk(d["summary_zh"]))
        try:
            await after.retry(o, call_id)
            twice = "accepted"
        except ValueError as e:
            twice = f"refused: {e}"
        log_case(CARD, "retry on a call without an error", "refused", twice, twice.startswith("refused"))
        add_cost(CARD, 1.20, "7 after-call runs (summary, lessons, translation, applied check, follow-ups) + lesson judging")
    finally:
        await db().execute("DELETE FROM users WHERE user_id = $1", o)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
