"""QA card 7.17: first emails in six languages. In-process against bridge_qa (real drafting AI).
  source scripts/qa_env.sh && cd backend && .venv/bin/python -m scripts.qa_drafts

Contacts in Spain (Spanish), Japan (Japanese), Saudi Arabia (Arabic), Brazil (Portuguese), Germany (German) and the US
(English). Each first email is judged: native and natural, the right formality / honorifics, only facts from the
company profile, short and clear, the subject and the opt-out line in the buyer's language, and the Chinese and
English translations saying the same thing. [confirm …] placeholders may only stand for facts the profile lacks.
A Japan lesson in the playbook ("formal Japanese, surname + 様") must visibly shape the Japanese draft.
Samples: docs/qa/out/drafts/<language>.md
"""
import asyncio
import json
import re
import uuid

from pydantic import BaseModel

from scripts.qa_common import OUT, add_cost, log_case, new_bug

import ai  # noqa: E402
from company_profile import DEMO_PROFILE, save_profile  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from outreach import send  # noqa: E402
from playbook import store  # noqa: E402

CARD = "7.17"
CONTACTS = [  # language, country, company, contact, website, what they do
    ("Spanish", "Spain", "Iluminación Levante SL", "Lucía Martín", "https://www.iluminacionlevante.es/",
     "Distribuidor de iluminación profesional en Valencia; suministra a hoteles boutique y restaurantes."),
    ("Japanese", "Japan", "東海照明株式会社", "山田 太郎", "https://www.tokai-shomei.co.jp/",
     "Lighting wholesaler in Nagoya supplying business hotels and offices."),
    ("Arabic", "Saudi Arabia", "Al-Faris Lighting Co.", "Al-Faris procurement team", "https://www.alfaris-lighting.com.sa/",
     "Lighting importer in Riyadh supplying hotel and hospitality fit-out contractors."),
    ("Portuguese", "Brazil", "Luminar Distribuidora Ltda", "Carlos Souza", "https://www.luminardistribuidora.com.br/",
     "Electrical and lighting wholesaler in São Paulo selling to installers and small hotels."),
    ("German", "Germany", "Lichttechnik Weber GmbH", "Anna Weber", "https://www.lichttechnik-weber.de/",
     "Elektrogroßhändler in Köln für gewerbliche Beleuchtung, Hotels und Büros."),
    ("English", "United States", "Brightline Supply Co.", "Mike Johnson", "https://www.brightlinesupply.com/",
     "Commercial lighting distributor in Chicago serving hotel renovation contractors."),
]


class _Verdict(BaseModel):
    native: int            # 1-5 reads like a native business email
    formality: int         # 1-5 right register / honorifics for a first business email in that culture
    clear_short: int       # 1-5 short, one clear ask
    invented: list[str]    # exporter facts not in the FACTS (prices, terms, customers, certificates…)
    subject_in_language: bool
    optout_in_language: bool
    translations_match: int  # 1-5 the English and Chinese versions say the same as the original
    lesson_followed: bool  # only for the Japanese email: formal Japanese, surname + 様
    notes: str


JUDGE = """You review a first B2B email a Chinese LED exporter will send to an overseas buyer. You get the exporter's
FACTS, the expected LANGUAGE, and the email (subject, body, then its English and Chinese translations).
native / formality / clear_short / translations_match: 1-5. invented: exact phrases stating exporter facts the FACTS
don't support (paraphrases and translations of FACTS are fine; [confirm …] placeholders and "we can send our
catalogue" are fine). subject_in_language / optout_in_language: is the subject / the closing "we found your address…
reply no…" line in the expected language? lesson_followed: for Japanese only, is it formal business Japanese that
addresses the buyer by surname with 様 (true for other languages)."""


async def main() -> None:
    await init_db()
    o = "user_" + uuid.uuid4().hex[:12]
    await db().execute("INSERT INTO users (user_id, email, name) VALUES ($1, $2, 'QA drafts')", o, f"{o}@qa.example")
    await save_profile(o, DEMO_PROFILE)
    folder = OUT / "drafts"
    folder.mkdir(parents=True, exist_ok=True)
    facts = json.dumps(DEMO_PROFILE.model_dump(), ensure_ascii=False)
    try:
        jp = await store.ensure_people(o, country="Japan")
        les = await store.create_node(o, "lesson", "Write the first email in formal business Japanese and address the buyer "
                                      "by surname with the honorific 様.", scope="country", lesson_type="win",
                                      embedding=(await ai.embed(["formal business Japanese, surname with 様"]))[0],
                                      data={"source": "conversation", "zh": "首封邮件用正式商务日语，以姓氏加“様”称呼对方。"})
        await store.add_link(o, les["id"], jp["country"]["id"], "applies_to")
        scores, problems = [], []
        for lang, country, company, person, site, what in CONTACTS:
            p = await store.ensure_people(o, country=country, company=company, contact=person)
            await store.update_node(o, p["company"]["id"], data={"website": site, "summary": what, "fit_score": 90})
            await store.update_node(o, p["contact"]["id"], data={"email": f"info@{site.split('www.')[1].rstrip('/')}",
                                                                 "email_source": site, "role": "Purchasing"})
            d = await send.create_draft(o, p["contact"]["id"], regenerate=True)
            text = (f"SUBJECT: {d['subject']}\n\nBODY:\n{d['body']}\n\n--- English ---\n{d.get('subject_en')}\n{d.get('body_en')}"
                    f"\n\n--- Chinese ---\n{d.get('subject_zh')}\n{d.get('body_zh')}")
            v = await ai.ask_json(JUDGE, f"FACTS:\n{facts}\n\nLANGUAGE: {lang}\n\nEMAIL:\n{text}", _Verdict)
            placeholders = re.findall(r"\[confirm[^\]]*\]", d["body"], re.I)
            avg = (v.native + v.formality + v.clear_short + v.translations_match) / 4
            ok = (d["language"].lower().startswith(lang.lower()[:4]) and avg >= 4 and not v.invented and v.subject_in_language
                  and v.optout_in_language and (lang != "Japanese" or (v.lesson_followed and "様" in d["body"])))
            scores.append(avg)
            if not ok:
                problems.append(lang)
            bug = None if ok else new_bug("P1" if v.invented else "P2", f"{lang} first email below the bar", f"create_draft for {person} ({country})",
                                          "native, formal, profile facts only, subject + opt-out in language, translations match",
                                          f"native {v.native}, formality {v.formality}, clear {v.clear_short}, translations {v.translations_match}, "
                                          f"invented {v.invented}, subject ok {v.subject_in_language}, opt-out ok {v.optout_in_language}; {v.notes}", CARD)
            log_case(CARD, f"{lang} first email ({country}, {len(d['body'])} chars)",
                     "avg ≥ 4, nothing invented, subject + opt-out in language" + (", lesson (様) followed" if lang == "Japanese" else ""),
                     f"native {v.native}, formality {v.formality}, clear {v.clear_short}, translations {v.translations_match}, "
                     f"invented {v.invented or 0}, subject {v.subject_in_language}, opt-out {v.optout_in_language}"
                     + (f", lesson {v.lesson_followed}" if lang == "Japanese" else "") + f", placeholders {placeholders or 0}; {v.notes[:120]}",
                     ok, bug)
            (folder / f"{lang.lower()}.md").write_text(
                f"# {lang} first email ({country}: {person}, {company})\n\nLanguage stored: {d['language']}\n\n"
                f"## {d['subject']}\n\n{d['body']}\n\n## English: {d.get('subject_en')}\n\n{d.get('body_en')}\n\n"
                f"## 中文：{d.get('subject_zh')}\n\n{d.get('body_zh')}\n\n## Review\n\n```\n{v.model_dump_json(indent=1)}\n```\n",
                encoding="utf-8")
        log_case(CARD, "six languages overall", "all six ≥ 4/5, nothing invented", f"averages {[round(s, 2) for s in scores]}; below the bar: {problems or 'none'}",
                 not problems)
        add_cost(CARD, 0.45, "6 drafts with translations + 6 reviews")
    finally:
        await db().execute("DELETE FROM users WHERE user_id = $1", o)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
