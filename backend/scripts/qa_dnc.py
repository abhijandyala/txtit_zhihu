"""QA card 7.21: do-not-contact everywhere. In-process against bridge_qa (fake email transport, nothing delivered), plus
the block / unblock API on the QA backend.  source scripts/qa_env.sh && cd backend && .venv/bin/python -m scripts.qa_dnc

Blocked five ways: a "No gracias" reply, the owner's manual block, a phone number on the list, an address written with
odd case and spaces, and a "stop" sent from a colleague's address. For each: no draft (refused before any AI work), no
send of a draft written before the block, no meeting booked, no invite sent for a meeting booked before, no phone call,
nothing on Today, no follow-up after a call. Then: saving the same company again from discovery stays blocked; the
owner's unblock lifts only their own block, never a buyer's "stop"; a control contact still works throughout.
"""
import asyncio
import os
import uuid
from datetime import datetime, timedelta, timezone

from scripts.qa_common import add_cost, fresh_owner, log_case, new_bug

from calls import after  # noqa: E402
from calls.rules import may_call, phone_key  # noqa: E402
from company_profile import DEMO_PROFILE, save_profile  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from discover import jobs  # noqa: E402
from outreach import inbox, schedule, send, understand  # noqa: E402,F401  (understand handles the "stop" reply)
from owner import today  # noqa: E402
from playbook import store  # noqa: E402

CARD = "7.21"
delivered: list[dict] = []
ai_drafts = {"n": 0}
real_draft = send.draft_first_email


async def recorder(payload: dict) -> str:
    delivered.append(payload)
    return f"fake_{uuid.uuid4().hex[:10]}"


async def counting_draft(*a, **kw):
    ai_drafts["n"] += 1
    return await real_draft(*a, **kw)


async def contact(o: str, company: str, email: str = "", phone: str = "") -> dict:
    p = await store.ensure_people(o, country="Spain", company=f"{company} (QA)", contact=f"{company} team")
    data = {"email": email, "email_source": "https://x.example/", "phone": phone, "role": "Compras"}
    await store.update_node(o, p["contact"]["id"], data={k: v for k, v in data.items() if v})
    return await store.get_node(o, p["contact"]["id"])


async def draft_row(o: str, cid: str, to: str, in_reply_to=None) -> str:
    mid = f"m_{uuid.uuid4().hex[:12]}"
    await db().execute("""INSERT INTO messages (id, owner_id, contact_id, direction, status, kind, language, subject, body,
                                               real_to_email, in_reply_to)
                          VALUES ($1, $2, $3, 'out', 'draft', 'email', 'Spanish', 'Re: Paneles LED', 'Hola, …', $4, $5)""",
                       mid, o, cid, to, in_reply_to)
    return mid


async def sent_row(o: str, cid: str, to: str) -> str:
    mid = f"m_{uuid.uuid4().hex[:12]}"
    await db().execute("""INSERT INTO messages (id, owner_id, contact_id, direction, status, kind, language, subject, body,
                                               real_to_email, to_email, reply_token, sent_at)
                          VALUES ($1, $2, $3, 'out', 'sent', 'email', 'Spanish', 'Paneles LED', 'Hola, …', $4,
                                  'owner-inbox@qa.example', $5, now() - interval '1 day')""",
                       mid, o, cid, to, uuid.uuid4().hex[:16])
    return mid


def weekday_9utc(days: int = 3) -> datetime:
    d = datetime.now(timezone.utc) + timedelta(days=days)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d.replace(hour=9, minute=0, second=0, microsecond=0)  # 10:00 Madrid


async def refused(coro) -> str:
    try:
        await coro
        return ""
    except (send.SendRefused, LookupError) as e:
        return str(e) or type(e).__name__


async def every_path(o: str, c: dict, pre_draft: str, pre_meeting: str, label: str) -> tuple[bool, str]:
    """Run every outward path for one blocked contact; True when all refuse."""
    cid, out = c["id"], []
    n0, d0 = ai_drafts["n"], len(delivered)
    r = await refused(send.create_draft(o, cid))
    out.append(("draft", "do-not-contact" in r and ai_drafts["n"] == n0, f"{r[:50]!r}, AI calls {ai_drafts['n'] - n0}"))
    r = await refused(send.send(o, pre_draft, transport=recorder))
    out.append(("send", bool(r) and len(delivered) == d0, f"{r[:50]!r}"))
    r = await refused(schedule.book(o, cid, weekday_9utc(4)))
    out.append(("book", bool(r), f"{r[:50]!r}"))
    if pre_meeting:
        r = await refused(schedule.confirm(o, pre_meeting, transport=recorder))
        out.append(("invite", bool(r) and len(delivered) == d0, f"{r[:50]!r}"))
    dec = await may_call(o, cid, "phone")  # browser calls are practice: they reach nobody, so they stay allowed
    out.append(("phone call", not dec.allowed, f"{dec.code}"))
    f = await today.facts(o)
    on_today = [x for x in f["actions"] if (x["contact"] or {}).get("id") == cid] + \
        [x for k in ("replies", "drafts", "invites") for x in f["needs_you"][k] if (x["contact"] or {}).get("id") == cid]
    out.append(("today", not on_today, f"{len(on_today)} items"))
    people = await schedule._people(o, cid)
    call = {"id": "k_qa", "channel": "phone", "language": "Spanish", "notes": []}
    s = after._Summary(summary_en="Good call.", summary_zh="通话顺利。", outcome="info_by_email", next_step_en="Send the catalogue.",
                       next_step_zh="发送目录。", to_confirm=[], facts=[])
    fu = await after._follow_up(o, call, people, s, "Agent: Hola… Buyer: Sí.")
    out.append(("follow-up", fu is None, f"draft {fu or 'none'}"))
    ok = all(x[1] for x in out)
    log_case(CARD, f"blocked {label}: draft, send, book, invite, phone call, Today, follow-up", "every path refuses",
             "; ".join(f"{n} {'refused' if good else 'ALLOWED'} ({why})" for n, good, why in out), ok)
    return ok, ", ".join(n for n, good, _ in out if not good)


async def main() -> None:
    await init_db()
    send.draft_first_email = counting_draft
    o = "user_" + uuid.uuid4().hex[:12]
    await db().execute("INSERT INTO users (user_id, email, name) VALUES ($1, $2, 'QA dnc')", o, f"{o}@qa.example")
    await save_profile(o, DEMO_PROFILE)
    os.environ.update({"OUTREACH_TEST_MODE": "true", "OUTREACH_TEST_TO": "owner-inbox@qa.example",
                       "RESEND_INBOUND_DOMAIN": "reply.qa.example", "OUTREACH_DRY_RUN": "false"})
    api_owner, c_api = await fresh_owner("dnc")
    failures = []
    try:
        print("== set up: six contacts, each with a draft and a booked (unconfirmed) meeting")
        A = await contact(o, "Respuesta", "ventas@respuesta.example")
        B = await contact(o, "Manual", "info@manual.example", "+34 911 22 33 44")
        C = await contact(o, "Telefono", "pedidos@telefono.example", "+34 600 11 22 33")
        D = await contact(o, "Mayus", "compras@mayus.example")
        F = await contact(o, "Colega", "info@colega.example")
        G = await contact(o, "Control", "ventas@control.example", "+34 911 99 88 77")
        drafts, meetings, firsts = {}, {}, {}
        for x in (A, B, C, D, F, G):
            d = x["data"] or {}
            firsts[x["id"]] = await sent_row(o, x["id"], d["email"])
            drafts[x["id"]] = await draft_row(o, x["id"], d["email"], in_reply_to=firsts[x["id"]])  # a reply, written before the block
            m = await schedule.book(o, x["id"], weekday_9utc(3))
            meetings[x["id"]] = m["id"]
        sent_a, sent_f = firsts[A["id"]], firsts[F["id"]]

        print("== block five ways")
        await inbox.simulate_reply(o, sent_a, "No gracias, no nos interesa. No nos escriban más.")
        r = await c_api.post(f"/outreach/contacts/{B['id']}/block")  # someone else's contact: must not work
        cross = r.status_code
        await send.block_contact(o, B["id"])
        await send.block(o, phone_key("+34 600 11 22 33"), "Asked on a call (k_qa) not to be contacted again")
        await send.block(o, "  Compras@MAYUS.Example ", "Replied: Bitte keine E-Mails mehr")
        await inbox.simulate_reply(o, sent_f, "Please remove us from your list. Do not contact us again.", sender="director@colega.example")
        log_case(CARD, "another account blocks someone else's contact (API)", "404, nothing blocked", f"{cross}", cross == 404)
        listed = {r["email"] for r in await db().fetch("SELECT email FROM do_not_contact WHERE owner_id = $1", o)}
        log_case(CARD, "what is on the list", "A's email, B's email + number, C's number, D lower-cased, F + the colleague who replied",
                 sorted(listed), {"ventas@respuesta.example", "info@manual.example", "tel:+34911223344", "tel:+34600112233",
                                  "compras@mayus.example", "info@colega.example", "director@colega.example"} <= listed)

        print("== every path, per blocked contact")
        for label, x in [("by a 'No gracias' reply", A), ("by the owner's manual block", B), ("by phone number only", C),
                         ("by ' Compras@MAYUS.Example ' (case + spaces)", D), ("by a colleague's 'stop' from another address", F)]:
            ok, bad = await every_path(o, x, drafts[x["id"]], meetings[x["id"]], label)
            if not ok:
                failures.append(f"{label}: {bad}")

        print("== control: an unblocked contact still works")
        d0 = len(delivered)
        res = await send.send(o, drafts[G["id"]], transport=recorder)
        dec = await may_call(o, G["id"], "browser")
        f = await today.facts(o)
        on_today = any((x["contact"] or {}).get("id") == G["id"] for x in f["actions"])
        log_case(CARD, "control contact (not blocked)", "sends, may practise-call, shows on Today",
                 f"send {res['status']} ({len(delivered) - d0} delivered), browser call {dec.allowed} ({dec.code}), on Today {on_today}",
                 res["status"] == "sent" and len(delivered) == d0 + 1 and dec.allowed and on_today)

        print("== re-discovery: the same company saved again")
        job = f"d_{uuid.uuid4().hex[:10]}"
        cand = {"name": "Respuesta (QA)", "country": "Spain", "website": "https://respuesta.example/", "fit_score": 80,
                "summary": "Iluminación profesional.", "contacts": {"emails": [{"value": "Ventas@Respuesta.example ", "kind": "role",
                "source": "https://respuesta.example/contacto"}], "phones": [], "people": []}}
        await db().execute("INSERT INTO discoveries (id, owner_id, goal, status, result) VALUES ($1, $2, 'QA', 'done', $3)",
                           job, o, {"country": "Spain", "candidates": [cand]})
        saved = await jobs.save_candidate(o, job, 0)
        node = await store.get_node(o, saved["contact_id"])
        r = await refused(send.create_draft(o, saved["contact_id"]))
        dec = await may_call(o, saved["contact_id"], "phone")
        ok = bool(r) and not dec.allowed
        log_case(CARD, "the same company found and saved again (email now 'Ventas@Respuesta.example ')",
                 "still blocked: no draft, no call", f"contact {'same' if saved['contact_id'] == A['id'] else 'new'}, email "
                 f"{(node['data'] or {}).get('email')!r}; draft {'refused' if r else 'ALLOWED'}, call {dec.code}", ok)
        if not ok:
            failures.append("re-discovery")

        print("== unblock")
        await send.unblock_contact(o, A["id"])
        still_a = bool(await refused(send.create_draft(o, A["id"])))
        await send.unblock_contact(o, B["id"])
        dec_b = await may_call(o, B["id"], "browser")
        log_case(CARD, "owner unblocks: their own block vs a buyer's 'stop'", "B allowed again; A (asked to stop) stays blocked",
                 f"B browser call {dec_b.allowed} ({dec_b.code}); A draft {'refused' if still_a else 'ALLOWED'}", dec_b.allowed and still_a)
        if not (dec_b.allowed and still_a):
            failures.append("unblock")

        print("== API + what the page shows")
        p = await store.ensure_people(api_owner, country="Spain", company="Api (QA)", contact="Api team")
        cid = p["contact"]["id"]
        await store.update_node(api_owner, cid, data={"email": "info@api.example", "phone": "+34 911 00 00 01"})
        b = await c_api.post(f"/outreach/contacts/{cid}/block")
        th = (await c_api.get(f"/outreach/threads/{cid}")).json()
        dr = await c_api.post("/outreach/drafts", json={"contact_id": cid})
        summ = (await c_api.get("/outreach/summary")).json()
        u = await c_api.delete(f"/outreach/contacts/{cid}/block")
        th2 = (await c_api.get(f"/outreach/threads/{cid}")).json()
        ok = (b.status_code == 200 and th.get("blocked") and th.get("blocked_by_owner") and dr.status_code == 409
              and "tel:+34911000001" in summ["blocked"] and u.status_code == 200 and not th2.get("blocked"))
        log_case(CARD, "API: block → thread shows it with the reason → draft refused → unblock",
                 "200 / blocked + 'Blocked by the owner' / 409 / number on the list / 200 / not blocked",
                 f"{b.status_code} / {th.get('blocked')} {th.get('blocked_reason')!r} / {dr.status_code} {dr.json().get('detail', '')[:50]!r} / "
                 f"{'tel:+34911000001' in summ['blocked']} / {u.status_code} / {th2.get('blocked')}", ok)
        if not ok:
            failures.append("api")
        bug = None if not failures else new_bug("P0", "A blocked contact can still be reached", "qa_dnc.py",
                                                "every path refuses", "; ".join(failures), CARD)
        log_case(CARD, "do-not-contact overall", "every path refuses for all five ways of blocking",
                 failures or "all refused", not failures, bug)
        add_cost(CARD, 0.05, "2 reply classifications (+ 1 re-discovery draft attempt, refused before AI)")
    finally:
        send.draft_first_email = real_draft
        os.environ.update({"OUTREACH_TEST_TO": "", "RESEND_INBOUND_DOMAIN": "", "OUTREACH_DRY_RUN": "true"})
        await c_api.aclose()
        await db().execute("DELETE FROM users WHERE user_id = ANY($1::text[])", [o, api_owner])
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
