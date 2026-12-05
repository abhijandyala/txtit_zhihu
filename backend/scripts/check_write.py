"""Dev check for the email writer: run from backend/ with `.venv/bin/python -m scripts.check_write`.

A throwaway owner with the demo profile, Spain + UAE Zhihu notes, and two saved contacts shaped exactly
like discovery saves them (Saltoki in Spain, LED Corner in the UAE). Drafts a first email to each.
"""
import asyncio
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from company_profile import DEMO_PROFILE, save_profile  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from outreach.write import draft_first_email  # noqa: E402
from playbook import store  # noqa: E402
from playbook.seed import seed_country  # noqa: E402

OWNER = "user_writecheck"
CONTACTS = [
    {"country": "Spain", "company": "Saltoki", "contact": "Saltoki team",
     "company_data": {"website": "https://www.saltoki.com/", "fit_score": 94,
                      "summary": "Spanish trade-only distributor of electrical and lighting supplies with a hospitality offering.",
                      "reasons": [{"text": "Its lighting division lists panels and downlights for shops and offices.", "url": "https://www.saltoki.com/soluciones/iluminacion"},
                                  {"text": "Sells only to electrical and construction professionals.", "url": "https://www.saltoki.com/servicios-para-instaladores"}],
                      "talking_point": "Your lighting range includes panels and downlights for shops and offices; would slim 2700K panels for hotel projects fit it?"},
     "contact_data": {"email": "atencionalcliente@saltoki.com", "email_source": "https://www.saltoki.com/quienes-somos", "is_team": True,
                      "role": "Buying / sales team"}},
    {"country": "United Arab Emirates", "company": "LED Corner Electrical Trading LLC", "contact": "LED Corner team",
     "company_data": {"website": "https://ledcorner.ae/", "fit_score": 94,
                      "summary": "Dubai-based lighting distributor serving residential and commercial projects across the UAE.",
                      "reasons": [{"text": "Sources lighting from overseas manufacturers and supplies LED panels in bulk.", "url": "https://ledcorner.ae/"},
                                  {"text": "Offers project pricing for hospitality, retail and office projects.", "url": "https://ledcorner.ae/"}],
                      "talking_point": "I saw that you quote lighting for hospitality projects in the UAE."},
     "contact_data": {"email": "info@ledcorner.co.uk", "email_source": "https://ledcorner.ae/", "is_team": True,
                      "role": "Buying / sales team"}},
]


async def main() -> None:
    await init_db()
    try:
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await db().execute("INSERT INTO users (user_id, email) VALUES ($1, 'writecheck@bridge.local')", OWNER)
        await save_profile(OWNER, DEMO_PROFILE)
        country_lessons = {}
        for c in ("Spain", "United Arab Emirates"):
            r = await seed_country(OWNER, c)
            country_lessons[c] = {n["id"] for n in r["created"] + r["strengthened"]}

        for spec in CONTACTS:
            p = await store.ensure_people(OWNER, country=spec["country"], company=spec["company"], contact=spec["contact"])
            await store.update_node(OWNER, p["company"]["id"], data=spec["company_data"], body=spec["company_data"]["summary"])
            await store.update_node(OWNER, p["contact"]["id"], data=spec["contact_data"])
            d = await draft_first_email(OWNER, p["contact"]["id"])
            print(f"\n===== {spec['company']} ({d['language']}, {d['words']} words, to {d['to_email']}) =====")
            print(f"Subject: {d['subject']}\n{d['body']}")
            print(f"\n-- English --\nSubject: {d['subject_en']}\n{d['body_en'][:400]}…")
            print(f"\n-- 中文 --\n主题: {d['subject_zh']}\n{d['body_zh'][:160]}…")
            used = set(d["lesson_ids"])
            print(f"\nlessons followed: {len(used)} ({len(used & country_lessons[spec['country']])} are {spec['country']} lessons)")

            assert d["words"] <= 170, "keep it short"
            assert "Li Wei" in d["body"], "signed with the sender name"
            assert spec["contact_data"]["email_source"].split("//")[1].rstrip("/").split("/")[0] in d["body"], "footer names the source"
            if spec["country"] == "Spain":
                assert d["language"] == "Spanish"
                assert len(re.findall(r"\b(su|sus|para|con|una|que|nuestro|nuestros|le|los|las)\b", d["body"], re.I)) >= 5, "written in Spanish"
                assert "responder" in d["body"], "Spanish opt-out footer"
                assert not re.search(r"\b(vuestro|vuestra|vuestros|vuestras|os|vosotros)\b", d["body"], re.I), "formal register (no vosotros)"
            else:
                assert d["language"] == "English" and "reply \"no\"" in d["body"]
            assert re.search(r"[一-鿿]", d["body_zh"]), "Chinese translation"
            assert used & country_lessons[spec["country"]], "follows at least one country lesson"
        print("\nAll email-writer checks passed")
    finally:
        await db().execute("DELETE FROM users WHERE user_id = $1", OWNER)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
