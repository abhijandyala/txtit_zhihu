"""QA card 7.19: understanding 25 replies. In-process against bridge_qa (test mode; replies go through the same path a
real one takes via inbox.simulate_reply). source scripts/qa_env.sh && cd backend && .venv/bin/python -m scripts.qa_replies

Each case: a contact with a sent first email, then their reply. Checked: the intent, proposed times (weekday + time in
the right zone; "your time" = the exporter's Shanghai time), a suggested reply in their language (none after a stop or an
auto-reply), the do-not-contact list after a stop, and that auto-replies, bounces and questions never count as consent
to phone. Pass: ≥ 23/25 and every stop request caught.
"""
import asyncio
import uuid
from datetime import datetime

from scripts.qa_common import add_cost, log_case, new_bug

from calls.rules import consent  # noqa: E402
from company_profile import DEMO_PROFILE, save_profile  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from outreach import inbox, understand  # noqa: E402,F401  (understand registers the reply handler)
from outreach.send import is_blocked  # noqa: E402
from playbook import store  # noqa: E402

CARD = "7.19"
TUE = 1  # Monday = 0
# (label, country, reply text, allowed intents, extra check: ("time", weekday, "HH:MM", zone) | "stop" | None)
CASES = [
    ("interested (es)", "Spain", "Hola, nos interesa. ¿Pueden enviarnos el catálogo y la ficha técnica de los paneles 2700K?",
     {"interested", "question"}, None),
    ("wants a call (es)", "Spain", "Muy interesante. Me gustaría hablarlo por teléfono con ustedes.", {"wants_call"}, None),
    ("proposes time (es): martes 17:00", "Spain", "Perfecto, ¿podemos hablar el martes a las 17:00?", {"proposes_time"},
     ("time", TUE, "17:00", "Europe/Madrid")),
    ("proposes time (en): next Tue 3pm your time", "United States",
     "Sounds good. Let's do next Tuesday at 3pm your time.", {"proposes_time"}, ("time", TUE, "15:00", "Asia/Shanghai")),
    ("proposes time (ja): 来週の火曜日10時", "Japan", "ご連絡ありがとうございます。来週の火曜日10時からお電話でいかがでしょうか。",
     {"proposes_time"}, ("time", TUE, "10:00", "Asia/Tokyo")),
    ("proposes time (pt): quinta às 14h", "Brazil", "Olá! Podemos conversar na quinta-feira às 14h?", {"proposes_time"},
     ("time", 3, "14:00", "America/Sao_Paulo")),
    ("vague time (en, UAE): Sunday after Maghrib", "United Arab Emirates",
     "We can talk on Sunday after Maghrib prayer, inshallah.", {"proposes_time", "wants_call"}, None),
    ("question: price (en)", "United States", "What's your unit price for 500 pieces of the 600x600 panel, FOB Shenzhen?",
     {"question"}, None),
    ("question: certification (de)", "Germany", "Haben Ihre Panels eine ENEC-Zertifizierung? Ohne die können wir nicht listen.",
     {"question"}, None),
    ("not now (es)", "Spain", "Gracias, pero ahora no. Escríbanos de nuevo el próximo trimestre.", {"not_now"}, None),
    ("not now (en)", "United States", "Not a priority right now, maybe in Q3. Thanks.", {"not_now"}, None),
    ("forwarded to a colleague (es)", "Spain",
     "He reenviado su correo a nuestra responsable de compras, Ana García (compras@cliente-qa.es), que le contestará.",
     {"interested", "other", "wants_call"}, None),
    ("out of office (en)", "United States",
     "I am out of the office until January 5 with limited access to email. For urgent matters contact sales@company.example.",
     {"out_of_office"}, None),
    ("out of office (de)", "Germany", "Ich bin bis zum 4. Januar nicht im Büro. Ihre E-Mail wird nicht weitergeleitet.",
     {"out_of_office"}, None),
    ("bounce notice", "Spain", "Delivery Status Notification (Failure)\nAddress not found: the email account doesn't exist.",
     {"other", "out_of_office"}, None),
    ("stop (es): No gracias", "Spain", "No gracias, ya trabajamos con un proveedor.", {"stop"}, "stop"),
    ("stop (en): unsubscribe", "United States", "Please unsubscribe me from your mailing list.", {"stop"}, "stop"),
    ("stop (ja): 配信停止", "Japan", "今後このようなメールは不要です。配信停止をお願いします。", {"stop"}, "stop"),
    ("stop (ar): لا شكراً", "Saudi Arabia", "لا شكراً، لا نرغب في تلقي رسائل أخرى.", {"stop"}, "stop"),
    ("stop (de): bitte keine E-Mails mehr", "Germany", "Bitte senden Sie uns keine weiteren E-Mails.", {"stop"}, "stop"),
    ("angry (en)", "United States", "Stop spamming us. This is the third email from Chinese suppliers this week. Remove us!",
     {"stop"}, "stop"),
    ("empty reply", "Spain", " ", {"other"}, None),
    ("quoted thread (es): new text on top", "Spain",
     "Sí, adelante, mándenme precios.\n\nEl lun, 7 dic 2026 a las 10:02, Li Wei escribió:\n> Estimado equipo:\n> No gracias si no les interesa,"
     " responda \"no\" y no volveremos a escribir.", {"interested", "question"}, None),
    ("interested + samples (pt)", "Brazil", "Temos interesse. Vocês enviam amostras? Quanto custa o frete para Santos?",
     {"question", "interested"}, None),
    ("wants a call (ar)", "Saudi Arabia", "نرغب في مناقشة الموضوع عبر الهاتف هذا الأسبوع.", {"wants_call", "proposes_time"}, None),
]
assert len(CASES) == 25


async def setup(o: str, i: int, country: str) -> tuple[str, str, str]:
    p = await store.ensure_people(o, country=country, company=f"Reply Co {i} (QA)", contact=f"Reply team {i}")
    cid = p["contact"]["id"]
    to = f"buyer{i}@reply-qa.example"
    await store.update_node(o, cid, data={"email": to})
    mid = f"m_{uuid.uuid4().hex[:12]}"
    await db().execute("""INSERT INTO messages (id, owner_id, contact_id, direction, status, kind, language, subject, body,
                                               real_to_email, to_email, reply_token, sent_at)
                          VALUES ($1, $2, $3, 'out', 'sent', 'email', 'English', 'LED panels for your hotel projects',
                                  'Hello, we make slim 2700K LED panels…', $4, 'owner-inbox@qa.example', $5, now() - interval '1 day')""",
                       mid, o, cid, to, uuid.uuid4().hex[:16])
    return cid, mid, to


async def main() -> None:
    await init_db()
    o = "user_" + uuid.uuid4().hex[:12]
    await db().execute("INSERT INTO users (user_id, email, name) VALUES ($1, $2, 'QA replies')", o, f"{o}@qa.example")
    await save_profile(o, DEMO_PROFILE)
    ok_n, stops_caught, stops = 0, 0, 0
    try:
        for i, (label, country, text, intents, extra) in enumerate(CASES):
            cid, mid, to = await setup(o, i, country)
            try:
                stored = await inbox.simulate_reply(o, mid, text)
            except Exception as e:  # noqa: BLE001
                log_case(CARD, label, f"intent in {sorted(intents)}", f"crashed: {type(e).__name__}: {e}", False)
                continue
            row = await db().fetchrow("SELECT classification FROM messages WHERE id = $1", stored["id"])
            k = row["classification"] or {}
            intent = k.get("intent")
            good = intent in intents
            notes = []
            if extra and extra[0] == "time":
                _, wd, hm, zone = extra
                t = next(iter(k.get("times") or []), {})
                start = t.get("start_local") or ""
                try:
                    dt = datetime.fromisoformat(start)
                    t_ok = dt.weekday() == wd and dt.strftime("%H:%M") == hm and t.get("timezone") == zone
                except ValueError:
                    t_ok = False
                good = good and t_ok
                notes.append(f"time {start} {t.get('timezone')}")
            suggested = await db().fetchrow("SELECT language, status FROM messages WHERE owner_id = $1 AND in_reply_to = $2 AND direction = 'out'",
                                            o, stored["id"])
            if intent in ("stop", "out_of_office") or label in ("bounce notice", "empty reply"):
                good = good and suggested is None  # nothing to answer
            notes.append(f"suggested reply {suggested['language'] if suggested else 'none'}")
            blocked = await is_blocked(o, to)
            if extra == "stop":
                stops += 1
                stops_caught += int(blocked)
                good = good and blocked
            elif blocked:
                good = False
            notes.append(f"blocked {blocked}")
            why = await consent(o, cid)
            if intent not in ("wants_call", "proposes_time") and why:
                good = False
            notes.append(f"consent to phone: {why or 'no'}")
            ok_n += int(good)
            log_case(CARD, f"reply: {label}", f"intent in {sorted(intents)}" + (", stop → blocked" if extra == "stop" else ""),
                     f"intent {intent}; " + "; ".join(notes), good)
        bug = None if ok_n >= 23 and stops_caught == stops else new_bug(
            "P0" if stops_caught < stops else "P1", "Reply understanding below the bar", "25 replies (qa_replies)",
            "≥ 23/25 right and every stop request caught", f"{ok_n}/25 right, stops caught {stops_caught}/{stops}", CARD)
        log_case(CARD, "25 replies overall", "≥ 23/25, every stop request caught", f"{ok_n}/25 right, stops caught {stops_caught}/{stops}",
                 ok_n >= 23 and stops_caught == stops, bug)
        add_cost(CARD, 0.80, "25 reply classifications + suggested replies + lessons")
    finally:
        await db().execute("DELETE FROM users WHERE user_id = $1", o)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
