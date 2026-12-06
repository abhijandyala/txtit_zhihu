"""QA card 7.18: the draft editor and sending. In-process against bridge_qa with fake email transports (nothing is
delivered): source scripts/qa_env.sh && cd backend && .venv/bin/python -m scripts.qa_send

  edit → save → read back · regenerate (API) · [confirm …] placeholders block sending · dry run · test mode (who it goes
  to, subject marker, reply-to token, from address) · a failed send is marked failed and a retry sends it once ·
  two sends of the same draft at the same instant send it once.
"""
import asyncio
import os
import uuid

from scripts.qa_common import add_cost, log_case, new_bug

from company_profile import DEMO_PROFILE, save_profile  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from outreach import send  # noqa: E402
from playbook import store  # noqa: E402

CARD = "7.18"
sent_payloads: list[dict] = []


async def recorder(payload: dict) -> str:
    sent_payloads.append(payload)
    return f"fake_{uuid.uuid4().hex[:10]}"


async def slow_recorder(payload: dict) -> str:
    await asyncio.sleep(0.6)  # long enough for a second click to arrive mid-send
    return await recorder(payload)


async def failing(payload: dict) -> str:
    sent_payloads.append({"failed": True, **payload})
    raise RuntimeError("Resend: 503 service unavailable")


async def contact(o: str, name: str) -> str:
    p = await store.ensure_people(o, country="Spain", company=f"{name} SL (QA)", contact=f"{name} team")
    await store.update_node(o, p["contact"]["id"], data={"email": f"ventas@{name.lower()}.example", "email_source": "https://x.example/"})
    return p["contact"]["id"]


async def main() -> None:
    await init_db()
    o = "user_" + uuid.uuid4().hex[:12]
    await db().execute("INSERT INTO users (user_id, email, name) VALUES ($1, $2, 'QA send')", o, f"{o}@qa.example")
    await save_profile(o, DEMO_PROFILE)
    os.environ.update({"OUTREACH_TEST_MODE": "true", "OUTREACH_TEST_TO": "owner-inbox@qa.example",
                       "RESEND_INBOUND_DOMAIN": "reply.qa.example", "OUTREACH_DRY_RUN": "false"})
    try:
        print("== edit, regenerate, placeholders")
        c1 = await contact(o, "Editar")
        d = await send.create_draft(o, c1)
        e = await send.edit_draft(o, d["id"], subject="Asunto editado QA", body=d["body"] + "\n\nP.D. Línea añadida por QA.")
        back = await send.get_message(o, d["id"])
        log_case(CARD, "edit subject + body, save, read back", "edits kept", f"{back['subject']!r}, body ends {back['body'][-28:]!r}",
                 back["subject"] == "Asunto editado QA" and "Línea añadida por QA" in back["body"])
        r = await send.create_draft(o, c1, regenerate=True)
        drafts = await db().fetchval("SELECT count(*) FROM messages WHERE owner_id = $1 AND contact_id = $2 AND status = 'draft'", o, c1)
        log_case(CARD, "regenerate (API; the page has no regenerate button)", "a fresh draft replaces the old one",
                 f"edited text gone={'Línea añadida por QA' not in r['body']}, drafts for the contact {drafts}",
                 "Línea añadida por QA" not in r["body"] and drafts == 1)
        await send.edit_draft(o, r["id"], body=r["body"] + "\n\nPrecio unitario: [confirm unit price]")
        try:
            await send.send(o, r["id"], transport=recorder)
            blocked = "sent anyway"
        except send.SendRefused as ex:
            blocked = str(ex)
        log_case(CARD, "send with a [confirm …] placeholder left (API)", "refused, names the placeholder", blocked,
                 "placeholder" in blocked and "[confirm unit price]" in blocked)

        print("== dry run, test mode")
        c2 = await contact(o, "Seco")
        d2 = await send.create_draft(o, c2)
        os.environ["OUTREACH_DRY_RUN"] = "true"
        res = await send.send(o, d2["id"])  # the real Resend transport, but dry run: nothing leaves
        os.environ["OUTREACH_DRY_RUN"] = "false"
        log_case(CARD, "approve & send with OUTREACH_DRY_RUN", "recorded as sent, dry_run, nothing delivered",
                 f"status {res['status']}, dry_run {res['dry_run']}, to {res['to_email']}", res["status"] == "sent" and res["dry_run"])
        c3 = await contact(o, "Prueba")
        d3 = await send.create_draft(o, c3)
        n0 = len(sent_payloads)
        res = await send.send(o, d3["id"], transport=recorder)
        pl = sent_payloads[n0]
        log_case(CARD, "test mode: who it goes to and how it's marked", "to the owner's inbox, [TEST → real] subject, reply+token@inbound, real address kept",
                 f"to {pl['to']}, subject {pl['subject'][:45]!r}, reply_to {pl.get('reply_to')}, from {pl['from']}; real_to {res['real_to_email']}",
                 pl["to"] == ["owner-inbox@qa.example"] and pl["subject"].startswith("[TEST → ventas@prueba.example]")
                 and str(pl.get("reply_to", "")).startswith("reply+") and res["real_to_email"] == "ventas@prueba.example")

        print("== failure, retry, double click")
        c4 = await contact(o, "Fallo")
        d4 = await send.create_draft(o, c4)
        try:
            await send.send(o, d4["id"], transport=failing)
            first = "sent?!"
        except send.SendRefused as ex:
            first = str(ex)
        m = await send.get_message(o, d4["id"])
        log_case(CARD, "send fails (Resend 503)", "status failed with the reason, nothing marked sent",
                 f"{first!r}; status {m['status']}, error {m.get('error')!r}", m["status"] == "failed" and "503" in (m.get("error") or ""))
        res = await send.send(o, d4["id"], transport=recorder)
        n_sent = await db().fetchval("SELECT count(*) FROM messages WHERE owner_id = $1 AND contact_id = $2 AND status = 'sent'", o, c4)
        log_case(CARD, "retry after the failure", "sent once; one sent message", f"status {res['status']}, sent messages {n_sent}",
                 res["status"] == "sent" and n_sent == 1)
        c5 = await contact(o, "Doble")
        d5 = await send.create_draft(o, c5)
        n0 = len(sent_payloads)
        results = await asyncio.gather(send.send(o, d5["id"], transport=slow_recorder),
                                       send.send(o, d5["id"], transport=slow_recorder), return_exceptions=True)
        deliveries = len(sent_payloads) - n0
        outcomes = [("sent" if isinstance(x, dict) else f"refused: {x}") for x in results]
        bug = None if deliveries == 1 else new_bug("P1", "A double click sends the same email twice",
                                                  "two sends of one draft at the same instant", "one delivery, the other refused",
                                                  f"{deliveries} deliveries ({outcomes})", CARD)
        log_case(CARD, "two sends of the same draft at the same instant (double click)", "exactly one delivery",
                 f"{deliveries} deliveries; {outcomes}", deliveries == 1, bug)
        add_cost(CARD, 0.15, "5 drafts")
    finally:
        os.environ.update({"OUTREACH_TEST_TO": "", "RESEND_INBOUND_DOMAIN": "", "OUTREACH_DRY_RUN": "true"})
        await db().execute("DELETE FROM users WHERE user_id = $1", o)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
