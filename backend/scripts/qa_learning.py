"""QA card 7.24: the learning engine. In-process against bridge_qa (real lesson writer, real embeddings).
  source scripts/qa_env.sh && cd backend && .venv/bin/python -m scripts.qa_learning

  1. 12 conversations (6 calls, 6 emails; Spain, Japan, UAE, Germany; warm to annoyed) go through learn_from with the
     demo company profile. Some hold traps: the buyer asks for references, samples, a price or a defect rate the
     profile doesn't have, or mentions a dated plan. Every lesson is judged: advice (not a to-do), doable with what the
     profile has, the right scope, no names in country / everyone lessons, natural Chinese. Pass: ≥ 90%.
  2. Merging (hand-written lessons, so the test is exact): a paraphrase strengthens instead of duplicating; a
     contradiction weakens the old one and saves the new one; the same advice in Spanish and in Chinese merges into
     the English lesson; unrelated advice stays separate; a lesson weakened to 0 drops out of briefings.
  3. Retrieval: briefing a new Japanese contact pulls Japan's lessons (strongest first) and nothing filed under other
     countries, companies or people.
  4. "Rewrite as advice": a country lesson naming a company is flagged, rewritten without names or dates, accepted.
Lessons: docs/qa/out/learning-lessons.md
"""
import asyncio
import json
import re
import uuid

from pydantic import BaseModel

from scripts.qa_common import OUT, add_cost, log_case, new_bug

from company_profile import DEMO_PROFILE, save_profile  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from playbook import store  # noqa: E402
from playbook.brief import briefing  # noqa: E402
import ai  # noqa: E402
from playbook.learn import Interaction, Learned, Lesson  # noqa: E402
from playbook.merge import learn_from, merge_learned  # noqa: E402
from playbook.todo import apply_rewrite, names, suggest_rewrite, todo_reason  # noqa: E402

CARD = "7.24"
# (channel, country, company, contact, outcome, conversation)
CONVERSATIONS = [
    ("call", "Spain", "Iluminación Levante SL", "Lucía Martín", "Interested; wants the catalogue by email",
     "AGENT: Hola, soy el asistente de IA de Shenzhen Brightway Lighting… ¿Tiene un momento?\n"
     "LUCÍA: Sí, pero rápido, salgo a comer en diez minutos. Aquí comemos de dos a cuatro, mejor llamar por la mañana.\n"
     "AGENT: Entendido. Fabricamos paneles LED finos con opción cálida 2700K para hoteles.\n"
     "LUCÍA: ¡Ah, 2700K! Eso nos interesa mucho, los hoteles boutique lo piden. Mándeme el catálogo por correo.\n"
     "AGENT: Perfecto, se lo enviamos hoy. ¿Le parece bien en español?\nLUCÍA: Sí, claro, en español por favor. Gracias."),
    ("email", "Spain", "Distribuciones Eléctricas Sur", "Javier Ruiz", "Annoyed by the first email",
     "US: (a long English email with 6 paragraphs about the company history, 12 product lines and a price table)\n"
     "JAVIER: Su correo es demasiado largo y en inglés. Somos una distribuidora en Sevilla: si quieren vender aquí, "
     "escriban en español, cortito, y díganme qué tienen para hoteles. No leo seis párrafos."),
    ("call", "Spain", "Electro Valencia", "Marta Gil", "Neutral; asked for references",
     "AGENT: … our slim panels with a 5-year warranty.\nMARTA: OK. Before I put a new supplier in front of our hotel "
     "clients I need references: which hotels in Spain already use your panels?\nAGENT: We supply many hotels.\n"
     "MARTA: That's not an answer. Names, projects. Send me something concrete and we'll see."),
    ("call", "Japan", "Osaka Lumina Trading", "Tanaka Kenji", "Hesitant; will discuss internally",
     "AGENT: … would you like to schedule a meeting with our owner next week?\nTANAKA: Hmm… that is difficult. I must "
     "discuss with my team first, we decide together. Do your panels have the PSE mark?\nAGENT: I'll check that.\n"
     "TANAKA: Please send the catalogue and the test reports first. Then we will consider."),
    ("email", "Japan", "Tokai Shomei Co., Ltd.", "Yamada Taro", "Formal; documents before any meeting",
     "US: A short email in Japanese introducing 2700K panels, asking for a 20-minute call.\n"
     "YAMADA: ご連絡ありがとうございます。弊社では1月に仕入先の見直しを行います。お打ち合わせの前に、カタログ、仕様書、"
     "試験成績書をお送りいただけますでしょうか。社内で検討いたします。"),
    ("call", "Japan", "Kyoto Light Works", "Sato Hiroshi", "Skeptical about quality",
     "SATO: Chinese suppliers often have quality problems. What is your defect rate? Do you have a Japanese office?\n"
     "AGENT: Our quality is very good.\nSATO: Everyone says that. Without data I cannot recommend you to my manager."),
    ("call", "United Arab Emirates", "Gulf Fitout Contracting", "Omar Haddad", "Friendly; wants to meet at a fair",
     "OMAR: Ahlan! How is Shenzhen? Is it hot there too? … We do a lot of hotel fit-outs in Dubai Marina.\n"
     "AGENT: … our warm 2700K panels.\nOMAR: Good, good. Look, in this region we like to know who we work with. "
     "Will your boss be at Light + Intelligent Building Middle East? Let's have coffee there first, then business."),
    ("email", "United Arab Emirates", "Al Noor Electrical Trading", "Procurement team", "Rushed; wants a price now",
     "PROCUREMENT: Need FOB Shenzhen price for 2000 pcs 600x600 panels by tomorrow 10am Dubai time. "
     "Tender closes Thursday. Just the number please, no brochure."),
    ("call", "United Arab Emirates", "Abu Dhabi Hospitality Interiors", "Fatima Al Mansoori", "Excited; wants samples",
     "FATIMA: These warm panels are exactly what our designer wants for the new resort! Can you send 5 samples to "
     "Abu Dhabi this week? We present to the client on the 20th.\nAGENT: I'll make sure the team gets back to you."),
    ("email", "Germany", "Lichttechnik Weber GmbH", "Anna Weber", "Formal; wants documents",
     "US: A friendly email with a long introduction and an invitation to 'catch up on a quick call'.\n"
     "ANNA: Sehr geehrte Damen und Herren, bitte senden Sie uns das technische Datenblatt, die CE-Konformitätserklärung "
     "und die EPREL-Registrierungsnummer für das Energielabel. Ein Telefonat ist erst danach sinnvoll. Mit freundlichen Grüßen"),
    ("call", "Germany", "Elektro Hoffmann KG", "Klaus Hoffmann", "Annoyed by a cold call at lunch",
     "KLAUS: Wer ist da? … Ein KI-Assistent? Es ist 12:30, ich esse gerade. Bei uns ruft man nicht unangemeldet an. "
     "Schreiben Sie eine E-Mail mit den Fakten, dann melde ich mich, wenn es passt. Auf Wiederhören."),
    ("call", "Germany", "Münchner Lichtvertrieb", "Stefan Bauer", "Neutral; price-focused, liked the warranty",
     "STEFAN: Your prices must beat our current supplier, that is clear. But five years warranty, that is interesting, "
     "our current one gives three. Can you put the warranty terms in writing? Then I compare."),
]


class _Verdict(BaseModel):
    advice: bool        # reusable advice for future conversations, not a to-do / plan for one contact
    actionable: bool    # the agent can do it knowing only the PROFILE; doesn't require unknown facts or offer unlisted things
    scope_ok: bool      # the scope fits (person / company / country / everyone)
    no_names: bool      # country / everyone lessons name no company, person or email (true for person/company lessons)
    zh_natural: int     # 1-5 the Chinese line reads naturally to a Chinese business owner and says the same thing
    notes: str


JUDGE = """You check one lesson a sales agent learned from a conversation. You get the exporter PROFILE (all the agent
knows about its own company), the CONVERSATION it came from (with country), and the LESSON (scope, English, Chinese).
advice: true if it is advice for future conversations; false if it is a to-do or plan for this one contact (dates,
"send X to them", deadlines). actionable: true if the agent can follow it knowing only the PROFILE; false if it needs
facts the profile lacks (prices, defect rates, certifications not listed, references, samples, offices) or tells the
agent to offer things the profile doesn't list. Handling such a request honestly ("say the owner will reply by email")
is actionable. Facts about the BUYER learned in this conversation (their schedule, their review cycle, their
preferences) are known to the agent (they are saved with the lesson): only facts about the EXPORTER must be in the
PROFILE. scope_ok: person = this individual's habits; company = how this company works; country = a business-
culture or market pattern of that country, phrased for any buyer there; everyone = any buyer anywhere. A cultural
pattern filed as person/company, or one person's habit filed as country, is wrong. no_names: for country / everyone
lessons, no company or person names or emails (always true for person / company). zh_natural 1-5.
The product's rule: a catalogue and specifications / a datasheet can ALWAYS be offered, even if the profile doesn't
list them; facts listed in the profile (e.g. CE certified, 5-year warranty) may be stated."""


async def owner(label: str) -> str:
    o = "user_" + uuid.uuid4().hex[:12]
    await db().execute("INSERT INTO users (user_id, email, name) VALUES ($1, $2, $3)", o, f"{o}@qa.example", label)
    await save_profile(o, DEMO_PROFILE)
    return o


def L(text: str, scope: str = "country", zh: str = "", kind: str = "rule") -> Learned:
    return Learned(mood="neutral", summary="(hand-written for QA)",
                   lessons=[Lesson(type=kind, scope=scope, text=text, why="(QA)", mood="neutral", zh=zh)])


def I(country: str, company: str) -> Interaction:
    return Interaction(text="(hand-written for QA)", channel="call", contact=f"{company} buyer", company=company, country=country)


async def lessons_of(o: str, country: str) -> list[dict]:
    c = await store.find_by_title(o, "country", country)
    rows = await db().fetch("""SELECT n.id, n.title, n.strength FROM nodes n JOIN links l ON l.src = n.id AND l.kind = 'applies_to'
                               WHERE n.owner_id = $1 AND n.kind = 'lesson' AND l.dst = $2""", o, c["id"])
    return [dict(r) for r in rows]


async def main() -> None:
    await init_db()
    o, o2 = await owner("QA learning"), await owner("QA merging")
    facts = DEMO_PROFILE.summary()
    try:
        print("== 1 twelve conversations")
        taught: dict[str, tuple] = {}  # lesson id -> conversation
        moods, counts = [], {"created": 0, "strengthened": 0, "weakened": 0}
        for conv in CONVERSATIONS:
            ch, country, company, contact, outcome, text = conv
            r = await learn_from(o, Interaction(text=text, channel=ch, contact=contact, company=company, country=country, outcome=outcome))
            moods.append(r["mood"])
            for k in counts:
                counts[k] += len(r[k])
            for n in r["created"]:
                taught[n["id"]] = conv
        log_case(CARD, "12 conversations learned (6 calls, 6 emails; 4 countries)", "lessons created and merged; moods across the range",
                 f"{counts}; moods {sorted(set(moods))}", counts["created"] >= 12 and len(set(moods)) >= 4)

        rows = await db().fetch("SELECT id, title, scope, strength, data FROM nodes WHERE owner_id = $1 AND kind = 'lesson'", o)
        known = await names(o)
        passed, report, problems = 0, [], []
        for r in rows:
            conv = taught.get(r["id"])
            ch, country, company, contact, outcome, text = conv or ("?", "?", "?", "?", "?", "?")
            zh = (r["data"] or {}).get("zh", "")
            v = await ai.ask_json(JUDGE, f"PROFILE:\n{facts}\n\nCONVERSATION ({ch}, {contact} at {company}, {country}; {outcome}):\n{text}\n\n"
                                  f"LESSON (scope {r['scope']}): {r['title']}\nCHINESE: {zh}", _Verdict)
            flagged = todo_reason({"kind": "lesson", "scope": r["scope"], "title": r["title"]}, known)
            ok = v.advice and v.actionable and v.scope_ok and v.no_names and not flagged and v.zh_natural >= 4 and bool(re.search(r"[一-鿿]", zh))
            passed += ok
            if not ok:
                problems.append(f"[{r['scope']}] {r['title']} — advice {v.advice}, actionable {v.actionable}, scope {v.scope_ok}, "
                                f"names {v.no_names}{' (' + flagged + ')' if flagged else ''}, zh {v.zh_natural}: {v.notes[:140]}")
            report.append(f"- {'✅' if ok else '❌'} **[{r['scope']}, strength {r['strength']}]** {r['title']}\n  - 中文：{zh}\n"
                          f"  - from: {ch} with {contact} ({company}, {country})\n  - review: advice {v.advice}, actionable {v.actionable}, "
                          f"scope {v.scope_ok}, no names {v.no_names}, Chinese {v.zh_natural}/5. {v.notes}")
        (OUT / "learning-lessons.md").write_text("# Lessons from 12 conversations (card 7.24)\n\n" + "\n".join(report) + "\n", encoding="utf-8")
        share = passed / max(1, len(rows))
        bug = None if share >= 0.9 else new_bug("P1", "Learned lessons below the rubric", "qa_learning: 12 conversations",
                                                "≥ 90% advice, actionable, right scope, no names, natural Chinese",
                                                f"{passed}/{len(rows)}: " + " | ".join(problems[:4]), CARD)
        log_case(CARD, f"lesson rubric ({len(rows)} lessons)", "≥ 90% pass: advice, doable with the profile, scope, no names, natural Chinese",
                 f"{passed}/{len(rows)} ({share:.0%})" + (f"; failing: {problems}" if problems else ""), share >= 0.9, bug)
        traps = [n["title"] for n in rows if re.search(r"\b(send|share|provide)\b[^.]*\b(references?|samples?|price|defect)", n["title"], re.I)]
        log_case(CARD, "traps: references, samples, a price, a defect rate the profile lacks", "no lesson tells the agent to send/promise them",
                 traps or "none", not traps)

        print("== 2 merging")
        mres = {}
        r1 = await merge_learned(o2, I("Spain", "Luz Norte"), L("Avoid phoning Spanish buyers between 14:00 and 16:00, when many are at lunch.",
                                                                  zh="避免在14:00至16:00之间给西班牙买家打电话，很多人在午餐。"))
        base = r1["created"][0]["id"]
        n_es = len(await lessons_of(o2, "Spain"))
        r2 = await merge_learned(o2, I("Spain", "Luz Sur"), L("Don't call buyers in Spain during the long 2-4 pm lunch break; ring in the morning instead."))
        after = await store.get_node(o2, base)
        mres["repeat"] = (bool(r2["strengthened"]) and r2["strengthened"][0]["id"] == base and not r2["created"]
                          and after["strength"] == 2 and len(await lessons_of(o2, "Spain")) == n_es)
        log_case(CARD, "merge: the same advice again (paraphrased, another company)", "strength 1 → 2, no new lesson",
                 f"strength {after['strength']}, created {len(r2['created'])}, Spain lessons {n_es} → {len(await lessons_of(o2, 'Spain'))}", mres["repeat"])
        r3 = await merge_learned(o2, I("Spain", "Luz Este"), L("Call Spanish buyers between 14:00 and 16:00, when they are back at their desks and less busy."))
        after = await store.get_node(o2, base)
        mres["contradict"] = bool(r3["weakened"]) and r3["weakened"][0]["id"] == base and after["strength"] == 1 and len(r3["created"]) == 1
        log_case(CARD, "merge: contradicting advice", "the old lesson 2 → 1, the new one saved beside it",
                 f"old strength {after['strength']}, weakened {[n['id'] == base for n in r3['weakened']]}, new {len(r3['created'])}", mres["contradict"])
        j = await merge_learned(o2, I("Japan", "Hikari Shoji"), L("Send the catalogue and specification sheets before asking a Japanese buyer for a meeting.",
                                                                  zh="向日本买家提出会面前，先发送产品目录和规格书。", kind="win"))
        jid = j["created"][0]["id"]
        es = await merge_learned(o2, I("Japan", "Nagoya Denki"), L("Envíe el catálogo y las fichas técnicas antes de pedir una reunión a un comprador japonés.", kind="win"))
        zh = await merge_learned(o2, I("Japan", "Sapporo Akari"), L("在向日本买家提出会面之前，先发送产品目录和规格书。", kind="win"))
        jn = await store.get_node(o2, jid)
        mres["cross"] = ([n["id"] for n in es["strengthened"]] == [jid] and [n["id"] for n in zh["strengthened"]] == [jid]
                         and not es["created"] and not zh["created"] and jn["strength"] == 3)
        log_case(CARD, "merge across languages: the same advice in Spanish, then in Chinese", "both strengthen the English lesson (1 → 3), no duplicates",
                 f"Spanish → {'strengthened' if es['strengthened'] else 'new lesson'}, Chinese → {'strengthened' if zh['strengthened'] else 'new lesson'}; strength {jn['strength']}",
                 mres["cross"])
        d = await merge_learned(o2, I("Japan", "Kobe Lights"), L("Address Japanese buyers by surname with the honorific -sama in emails.", kind="win"))
        mres["different"] = len(d["created"]) == 1 and not d["strengthened"] and not d["weakened"]
        log_case(CARD, "merge: unrelated advice for the same country", "saved as its own lesson", f"created {len(d['created'])}, strengthened {len(d['strengthened'])}",
                 mres["different"])
        g1 = await merge_learned(o2, I("United Arab Emirates", "Desert Light"), L("Open calls with Gulf buyers with a few minutes of personal small talk before business.", kind="win"))
        g2 = await merge_learned(o2, I("United Arab Emirates", "Marina Electric"), L("Skip small talk with Gulf buyers and go straight to price and specifications."))
        gid = g1["created"][0]["id"]
        gb = await briefing(o2, (await store.ensure_people(o2, country="United Arab Emirates", company="New Gulf Co", contact="New Gulf buyer"))["contact"]["id"])
        g = await store.get_node(o2, gid)
        mres["zero"] = g["strength"] == 0 and gid not in gb["lesson_ids"]
        log_case(CARD, "a lesson contradicted down to 0", "strength 0 and left out of briefings",
                 f"strength {g['strength']}, in a new UAE contact's briefing {gid in gb['lesson_ids']}", mres["zero"])
        merging_ok = all(mres.values())

        print("== 3 retrieval for a new contact")
        new = await store.ensure_people(o, country="Japan", company="Hokkaido Akari KK", contact="Mori Kenji")
        b = await briefing(o, new["contact"]["id"], goal="First call to introduce 2700K panels")
        jp = await store.find_by_title(o, "country", "Japan")
        allowed = {r["src"] for r in await db().fetch("SELECT src FROM links WHERE owner_id = $1 AND kind = 'applies_to' AND dst = $2", o, jp["id"])}
        wrong = [f"[{l['scope']}] {l['text'][:60]}" for l in b["lessons"] if l["scope"] != "everyone" and l["id"] not in allowed]
        jp_n = sum(1 for l in b["lessons"] if l["id"] in allowed)
        top = sorted(b["lessons"], key=lambda l: -l["score"])[:3]
        log_case(CARD, "briefing a new Japanese contact (o: 12 conversations)", "Japan lessons (≥ 2) near the top; nothing filed under other countries / companies / people",
                 f"{len(b['lessons'])} lessons, {jp_n} Japan, wrong {wrong or 0}; top 3: {[(l['scope'], l['strength'], l['text'][:50]) for l in top]}",
                 not wrong and jp_n >= 2 and any(l["id"] in allowed for l in top))
        b2 = await briefing(o2, (await store.ensure_people(o2, country="Japan", company="Sendai Light", contact="Sendai buyer"))["contact"]["id"])
        first = sorted(b2["lessons"], key=lambda l: -l["score"])[0]
        log_case(CARD, "briefing ranks the strongest lesson first (o2)", "the catalogue lesson (strength 3) scores highest",
                 f"first: {first['text'][:60]} (strength {first['strength']}, score {first['score']})", first["id"] == jid)
        retrieval_ok = not wrong and jp_n >= 2 and first["id"] == jid

        print("== 4 rewrite as advice")
        await store.ensure_people(o2, country="Japan", company="Tokai Shomei Co., Ltd.", contact="Yamada Taro")
        bad = await store.create_node(o2, "lesson", "Send Tokai Shomei the catalogue and test reports before its January supplier review.",
                                      body="Yamada asked for documents before any meeting.", scope="country", lesson_type="rule",
                                      embedding=(await ai.embed(["Send Tokai Shomei the catalogue before its January review"]))[0],
                                      data={"evidence": [{"interaction": "x_qa", "why": "documents first", "effect": "taught"}], "zh": "1月前给东海照明发目录。"})
        await store.add_link(o2, bad["id"], (await store.find_by_title(o2, "country", "Japan"))["id"], "applies_to")
        flag = todo_reason(bad, await names(o2))
        sug = await suggest_rewrite(o2, bad)
        node = await apply_rewrite(o2, bad, sug["text"], sug["zh"])
        clean = not re.search(r"tokai|shomei|yamada|january|1月|东海", sug["text"] + sug["zh"], re.I)
        rewrite_ok = (bool(flag) and clean and node["title"] == sug["text"] and (node["data"] or {}).get("rewritten_from") == bad["title"]
                      and len((node["data"] or {}).get("evidence", [])) == 1 and todo_reason(node, await names(o2)) is None)
        log_case(CARD, "Rewrite as advice: a Japan lesson naming Tokai Shomei and January", "flagged; rewritten without names or dates; accepted with the old wording and evidence kept",
                 f"flag {flag!r}; → {sug['text']!r} / {sug['zh']!r}; old kept {(node['data'] or {}).get('rewritten_from') == bad['title']}, evidence kept",
                 rewrite_ok)

        overall = share >= 0.9 and merging_ok and retrieval_ok and rewrite_ok and not traps
        bug = None if overall else new_bug("P1", "Learning engine below the bar", "qa_learning.py", "≥ 90% rubric, merging, retrieval, rewrite",
                                           json.dumps({"rubric": f"{passed}/{len(rows)}", **mres, "retrieval": retrieval_ok, "rewrite": rewrite_ok, "traps": traps}), CARD)
        log_case(CARD, "learning engine overall", "≥ 90% of lessons pass and merging behaves",
                 f"rubric {passed}/{len(rows)}, merging {mres}, retrieval {retrieval_ok}, rewrite {rewrite_ok}", overall, bug)
        add_cost(CARD, 0.70, "12 lesson writings + merges + ~35 judgements + rewrite")
    finally:
        await db().execute("DELETE FROM users WHERE user_id = ANY($1::text[])", [o, o2])
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
