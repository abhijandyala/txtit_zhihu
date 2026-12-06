"""QA card 7.27: the Today page and its briefing. Needs the QA backend and the frontend dev server on :3001 (links are
opened in an isolated headless Chrome).  source scripts/qa_env.sh && cd backend && .venv/bin/python -m scripts.qa_today

Three states: a fresh account, the demo story (Try demo), and a busy account built here with 20+ items (replies of
every kind including a stop and an out-of-office, drafts, a draft for a blocked contact, invites, meetings today, calls,
new and stronger lessons, and older activity that must not count).
  1. every count on Today = an independent SQL count
  2. an AI judge checks the briefing (中文 and English) against the facts: any invented number, name or claim is P0;
     the two languages say the same thing
  3. next steps: at most 5, one per contact, in priority order (replies, invites, rehearse, asked to call, drafts,
     first emails); every link opens the right contact (with the draft / reply / meeting there) in the browser
  4. caching: the same facts give the cached briefing; changed facts or "refresh" write a new one
"""
import asyncio
import json
import shutil
import subprocess
import tempfile
import time
import urllib.request
import uuid
from datetime import datetime, time as dtime, timedelta, timezone
from urllib.parse import parse_qs, urlparse
from zoneinfo import ZoneInfo

import websockets
from pydantic import BaseModel

from scripts.qa_common import BASE, PASSWORD, add_cost, fresh_guest, fresh_owner, log_case, new_bug

import ai  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from owner import today as today_mod  # noqa: E402
from playbook import store  # noqa: E402

CARD = "7.27"
APP = "http://localhost:3001"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
PORT = 9336
SH = ZoneInfo("Asia/Shanghai")
PRIORITY = ["reply", "invite", "rehearse", "call", "draft", "first_email"]
NOW = datetime.now(timezone.utc)


# ---------- independent counts ----------
async def db_counts(o: str) -> dict:
    now_sh = NOW.astimezone(SH)
    today0 = datetime.combine(now_sh.date(), dtime(0), SH)
    since = today0 - timedelta(days=1)
    blocked_contacts = {r["id"] for r in await db().fetch(
        """SELECT n.id FROM nodes n WHERE n.owner_id = $1 AND n.kind = 'contact' AND (
             lower(trim(n.data->>'email')) IN (SELECT email FROM do_not_contact WHERE owner_id = $1)
             OR EXISTS (SELECT 1 FROM messages m JOIN do_not_contact d ON d.owner_id = m.owner_id AND d.email = lower(m.from_email)
                        WHERE m.owner_id = $1 AND m.contact_id = n.id AND m.direction = 'in'))""", o)}
    last = await db().fetch(
        """SELECT DISTINCT ON (contact_id) contact_id, direction, classification->>'intent' AS intent FROM messages
           WHERE owner_id = $1 AND status IN ('sent', 'received') ORDER BY contact_id, created_at DESC""", o)
    replies = [r for r in last if r["direction"] == "in" and r["intent"] not in ("stop", "out_of_office")
               and r["contact_id"] not in blocked_contacts]
    drafts = [r for r in await db().fetch("SELECT contact_id FROM messages WHERE owner_id = $1 AND status IN ('draft', 'failed') AND kind = 'email'", o)
              if r["contact_id"] not in blocked_contacts]
    invites = [r for r in await db().fetch("SELECT contact_id FROM meetings WHERE owner_id = $1 AND status = 'pending' AND start_utc > $2", o, NOW)
               if r["contact_id"] not in blocked_contacts]
    meetings_today = await db().fetchval(
        "SELECT count(*) FROM meetings WHERE owner_id = $1 AND status IN ('pending', 'invited') AND (start_utc AT TIME ZONE 'Asia/Shanghai')::date = $2",
        o, now_sh.date())
    return {
        "replies": len(replies), "drafts": len(drafts), "invites": len(invites), "meetings_today": meetings_today,
        "emails_sent": await db().fetchval("SELECT count(*) FROM messages WHERE owner_id = $1 AND direction = 'out' AND status = 'sent' AND sent_at >= $2", o, since),
        "replies_received": await db().fetchval("SELECT count(*) FROM messages WHERE owner_id = $1 AND direction = 'in' AND created_at >= $2", o, since),
        "calls": await db().fetchval("SELECT count(*) FROM calls WHERE owner_id = $1 AND created_at >= $2", o, since),
        "lessons_new": await db().fetchval("SELECT count(*) FROM nodes WHERE owner_id = $1 AND kind = 'lesson' AND created_at >= $2", o, since),
        "lessons_stronger": await db().fetchval(
            "SELECT count(*) FROM nodes WHERE owner_id = $1 AND kind = 'lesson' AND created_at < $2 AND updated_at >= $2 AND strength > 1", o, since),
    }


# ---------- the busy account ----------
async def person(o: str, country: str, company: str, name: str, email: str) -> str:
    p = await store.ensure_people(o, country=country, company=company, contact=name)
    await store.update_node(o, p["contact"]["id"], data={"email": email, "email_source": "https://x.example/"})
    return p["contact"]["id"]


async def msg(o: str, cid: str, direction: str, status: str, at: datetime, intent: str = "", body: str = "Hola…",
              to: str = "x@x.example", in_reply_to=None, sender: str = "") -> str:
    mid = f"m_{uuid.uuid4().hex[:12]}"
    await db().execute(
        """INSERT INTO messages (id, owner_id, contact_id, direction, status, kind, language, subject, body, real_to_email,
                                 from_email, classification, in_reply_to, created_at, sent_at)
           VALUES ($1, $2, $3, $4, $5, 'email', 'Spanish', 'Paneles LED', $6, $7, $8, $9, $10, $11, $12)""",
        mid, o, cid, direction, status, body, to, sender, {"intent": intent} if intent else {}, in_reply_to, at,
        at if status in ("sent", "received") else None)
    return mid


async def busy(o: str) -> dict:
    d1 = NOW - timedelta(hours=3)          # since yesterday
    old = NOW - timedelta(days=5)          # before: must not count
    c = {}
    names = [("Spain", "Iluminación Levante SL", "Lucía Martín"), ("Spain", "Luz Norte SA", "Javier Ruiz"),
             ("Japan", "東海照明株式会社", "山田 太郎"), ("Japan", "Kyoto Light Works", "Sato Hiroshi"),
             ("United Arab Emirates", "Gulf Fitout Contracting", "Omar Haddad"), ("Germany", "Lichttechnik Weber GmbH", "Anna Weber"),
             ("Germany", "Elektro Hoffmann KG", "Klaus Hoffmann"), ("Brazil", "Luminar Distribuidora", "Carlos Souza"),
             ("Spain", "Electro Valencia", "Marta Gil"), ("United Arab Emirates", "Al Noor Electrical", "Procurement team"),
             ("Japan", "Sapporo Akari KK", "Mori Yuki"), ("Brazil", "Rio Luz", "Ana Lima"), ("Germany", "Hamburg Licht AG", "Jan Fischer"),
             ("Spain", "Distribuciones Sur", "Pablo Ortega"), ("Saudi Arabia", "Al-Faris Lighting", "Faisal Al-Otaibi")]
    for i, (country, company, name) in enumerate(names):
        c[i] = await person(o, country, company, name, f"buyer{i}@busy-qa.example")
    # replies: interested, wants a call, question, proposes a time, not now (5 needing a reply), a stop, an out-of-office
    for i, intent in zip(range(7), ["interested", "wants_call", "question", "proposes_time", "not_now", "stop", "out_of_office"]):
        first = await msg(o, c[i], "out", "sent", (d1 if i < 4 else old) - timedelta(hours=2), to=f"buyer{i}@busy-qa.example")
        await msg(o, c[i], "in", "received", d1 + timedelta(minutes=i), intent, body=f"Reply {i}", in_reply_to=first, sender=f"buyer{i}@busy-qa.example")
    await db().execute("INSERT INTO do_not_contact (owner_id, email, reason) VALUES ($1, 'buyer5@busy-qa.example', 'Replied: No gracias')", o)
    # drafts: two first emails, a reply, a follow-up with [confirm], one for the blocked contact (must not count)
    await msg(o, c[7], "out", "draft", d1, to="buyer7@busy-qa.example")
    await msg(o, c[8], "out", "draft", d1, to="buyer8@busy-qa.example")
    await msg(o, c[0], "out", "draft", d1, body="Gracias por su interés…", to="buyer0@busy-qa.example",
              in_reply_to=await db().fetchval("SELECT id FROM messages WHERE contact_id = $1 AND direction = 'in'", c[0]))
    await msg(o, c[9], "out", "draft", d1, body="Unit price: [confirm unit price]", to="buyer9@busy-qa.example")
    await msg(o, c[5], "out", "draft", d1, to="buyer5@busy-qa.example")
    await msg(o, c[6], "out", "failed", d1, to="buyer6@busy-qa.example")
    # emails sent since yesterday (beyond the firsts above): 3; and 4 older
    for i in (10, 11, 12):
        await msg(o, c[i], "out", "sent", d1, to=f"buyer{i}@busy-qa.example")
    for i in range(4):
        await msg(o, c[13], "out", "sent", old - timedelta(days=i), to="buyer13@busy-qa.example")
    # meetings: 2 pending invites (future), 1 meeting today (invited), 1 pending for the blocked contact
    now_sh = NOW.astimezone(SH)
    today_slot = NOW + timedelta(minutes=40) if (NOW + timedelta(minutes=70)).astimezone(SH).date() == now_sh.date() else NOW - timedelta(minutes=30)
    for cid, start, status in [(c[3], NOW + timedelta(days=2, hours=1), "pending"), (c[4], NOW + timedelta(days=3), "pending"),
                               (c[11], today_slot, "invited"), (c[5], NOW + timedelta(days=1), "pending")]:
        await db().execute(
            """INSERT INTO meetings (id, owner_id, contact_id, start_utc, end_utc, status, title, contact_tz, owner_tz, ics_uid)
               VALUES ($1, $2, $3, $4, $5, $6, 'Call (QA)', 'Europe/Madrid', 'Asia/Shanghai', $7)""",
            f"mt_{uuid.uuid4().hex[:10]}", o, cid, start, start + timedelta(minutes=30), status, uuid.uuid4().hex)
    # calls: 3 since yesterday (a phone call, two rehearsals), 2 older
    for i, (ch, at, outcome) in enumerate([("phone", d1, "info_by_email"), ("rehearsal", d1, "meeting_booked"),
                                           ("rehearsal", d1, "call_back_later"), ("phone", old, "no_answer"), ("browser", old, "other")]):
        await db().execute(
            """INSERT INTO calls (id, owner_id, contact_id, channel, status, outcome, duration_s, summary, summary_zh, created_at)
               VALUES ($1, $2, $3, $4, 'completed', $5, $6, $7, $8, $9)""",
            f"k_{uuid.uuid4().hex[:10]}", o, c[i], ch, outcome, 120 + 30 * i,
            f"QA call {i}: the buyer asked for the catalogue by email.", f"QA 通话 {i}：对方要求邮件发送目录。", at)
    # lessons: 3 new, 2 older that got stronger today, 2 older untouched
    for t in ("Send the catalogue before asking Japanese buyers for a meeting.", "Write to Spanish buyers in Spanish.",
              "Keep first emails under 120 words."):
        await store.create_node(o, "lesson", t, scope="everyone", lesson_type="rule", data={"zh": "（QA）"})
    for t, strength in (("Avoid calling Spanish buyers at lunchtime.", 2), ("Open Gulf calls with small talk.", 3),
                        ("Mention the 5-year warranty early.", 1), ("Offer two time slots.", 1)):
        n = await store.create_node(o, "lesson", t, scope="everyone", lesson_type="win", strength=strength, data={"zh": "（QA）"})
        upd = NOW - timedelta(hours=1) if strength > 1 else old
        await db().execute("UPDATE nodes SET created_at = $2, updated_at = $3 WHERE id = $1", n["id"], old - timedelta(days=1), upd)
    return c


# ---------- checks ----------
class _Judge(BaseModel):
    invented_zh: list[str]   # numbers, names, times or claims in the Chinese lines not supported by FACTS
    invented_en: list[str]
    same_meaning: bool       # the Chinese and English lines say the same things
    differences: list[str]


JUDGE = """You fact-check a daily briefing for a business owner. FACTS is everything the writer was given. List every
number, name, time, count or claim in the Chinese LINES and in the English LINES that FACTS does not support (a
rounded or reworded fact is fine; a wrong number, an invented name or result, a meeting or reply that isn't there is
not). The closing suggestion of a next step is fine if it follows from next_actions. Ignore wording nuances (以内 vs
"under", "about", tone, word order); flag only facts that are wrong or absent from FACTS. same_meaning: do the Chinese
and English lines state the same facts and numbers? List only real differences of fact."""


async def judge(facts: dict, b: dict) -> _Judge:
    return await ai.ask_json(JUDGE, f"FACTS:\n{json.dumps(facts, ensure_ascii=False, indent=1)}\n\nCHINESE LINES:\n"
                                    + "\n".join(b["zh"]) + "\n\nENGLISH LINES:\n" + "\n".join(b["en"]), _Judge)


def action_problems(actions: list[dict]) -> list[str]:
    p = []
    if len(actions) > 5:
        p.append(f"{len(actions)} actions")
    ranks = [PRIORITY.index(a["kind"]) for a in actions]
    if ranks != sorted(ranks):
        p.append(f"out of order: {[a['kind'] for a in actions]}")
    ids = [(a.get("contact") or {}).get("id") for a in actions]
    if len(ids) != len(set(ids)):
        p.append("a contact twice")
    for a in actions:
        q = parse_qs(urlparse(a["link"]).query)
        if urlparse(a["link"]).path != "/contacts" or q.get("open", [""])[0] != (a.get("contact") or {}).get("id"):
            p.append(f"bad link {a['link']}")
        if a["kind"] == "rehearse" and q.get("call") != ["rehearsal"]:
            p.append("rehearse link doesn't start a rehearsal")
    return p


class Page:
    def __init__(self, ws):
        self.ws, self.n, self.pending = ws, 0, {}

    async def pump(self):
        async for raw in self.ws:
            m = json.loads(raw)
            fut = self.pending.pop(m.get("id"), None)
            if fut:
                fut.set_result(m)

    async def send(self, method, **params):
        self.n += 1
        fut = asyncio.get_running_loop().create_future()
        self.pending[self.n] = fut
        await self.ws.send(json.dumps({"id": self.n, "method": method, "params": params}))
        m = await asyncio.wait_for(fut, 120)
        if "error" in m:
            raise RuntimeError(f"{method}: {m['error']}")
        return m.get("result", {})

    async def js(self, expr):
        r = await self.send("Runtime.evaluate", expression=expr, awaitPromise=True, returnByValue=True)
        if r.get("exceptionDetails"):
            raise RuntimeError(r["exceptionDetails"].get("exception", {}).get("description", "")[:300])
        return r["result"].get("value")

    async def wait_for(self, expr, timeout=20):
        t0 = time.monotonic()
        while time.monotonic() - t0 < timeout:
            if await self.js(expr):
                return True
            await asyncio.sleep(0.3)
        return False


async def open_links(email: str, actions: list[dict]) -> list[str]:
    """Click through every next step in the browser: the right contact opens, with what the step is about."""
    profile = tempfile.mkdtemp(prefix="bridge-qa-today-")
    chrome = subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port={PORT}", f"--user-data-dir={profile}",
                               "--window-size=1440,900", "--no-first-run", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    out = []
    try:
        for _ in range(60):
            try:
                targets = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/list"))
                break
            except OSError:
                time.sleep(0.25)
        ws_url = next(t["webSocketDebuggerUrl"] for t in targets if t["type"] == "page")
        async with websockets.connect(ws_url, max_size=None) as ws:
            page = Page(ws)
            pump = asyncio.create_task(page.pump())
            await page.send("Page.enable")
            await page.send("Page.navigate", url=APP + "/")
            await page.wait_for("document.readyState === 'complete'")
            await page.js("localStorage.setItem('bridge.tour.done', '1'); localStorage.setItem('bridge.lang', 'en'); true")
            await page.js(f"fetch('{BASE}/auth/login', {{method: 'POST', credentials: 'include', headers: {{'Content-Type': 'application/json'}},"
                          f" body: JSON.stringify({{email: {json.dumps(email)}, password: {json.dumps(PASSWORD)}}})}}).then(r => r.status)")
            what = {"reply": "msg-in", "draft": "draft-editor", "invite": "meeting-card", "rehearse": "contact-panel",
                    "call": "call-buttons", "first_email": "write-first"}
            for i, a in enumerate(actions):
                await page.send("Page.navigate", url=APP + "/today")
                await page.wait_for("document.querySelectorAll('[data-testid=next-action]').length > 0")
                await page.js(f"document.querySelectorAll('[data-testid=next-action]')[{i}].click(); true")
                opened = await page.wait_for("!!document.querySelector('[data-testid=contact-panel] h2')")
                title = await page.js("(document.querySelector('[data-testid=contact-panel] h2') || {}).innerText || ''") if opened else ""
                sel = what[a["kind"]]
                has = await page.wait_for(f"!!document.querySelector('[data-testid={sel}]') || !!document.querySelector('[data-testid^={sel}]')", 8)
                want = (a.get("contact") or {}).get("name")
                if title.strip() != want or not has:
                    out.append(f"step {i + 1} ({a['kind']}): opened {title!r}, wanted {want!r}; {sel} shown {has}")
            pump.cancel()
    finally:
        chrome.terminate()
        chrome.wait(10)
        shutil.rmtree(profile, ignore_errors=True)
    return out


async def main() -> None:
    await init_db()
    failed, made = [], []

    def check(label, expected, actual, ok, p0=False):
        bug = None
        if not ok and p0:
            bug = new_bug("P0", f"Today: {label}", "qa_today.py", str(expected), str(actual)[:600], CARD)
        log_case(CARD, label, expected, actual, ok, bug)
        if not ok:
            failed.append(label)

    async def state(label: str, o: str, c, email: str = ""):
        t = (await c.get("/today")).json()
        want = await db_counts(o)
        got = t["counts"]
        diff = {k: (got.get(k), v) for k, v in want.items() if got.get(k) != v}
        check(f"{label}: every count vs the database", "all equal", f"counts {got}" + (f"; DIFFERENT (Today, DB) {diff}" if diff else ""), not diff)
        b = t["briefing"]
        if b.get("new_account"):
            check(f"{label}: the welcome briefing", "the fixed welcome lines, no AI call, no next steps",
                  f"{len(b['zh'])} zh / {len(b['en'])} en lines; actions {len(t['actions'])}", len(b["zh"]) == len(b["en"]) == 3 and not t["actions"])
        else:
            facts = today_mod._compact(await today_mod.facts(o))
            j = await judge(facts, b)
            check(f"{label}: briefing fact-check (AI judge)", "nothing invented in 中文 or English (invented = P0)",
                  f"{len(b['zh'])} lines; invented zh {j.invented_zh or 0}, en {j.invented_en or 0}; zh: {' / '.join(b['zh'])[:300]}",
                  not j.invented_zh and not j.invented_en, p0=True)
            check(f"{label}: 中文 and English say the same", "same facts and numbers", j.differences or "same", j.same_meaning)
        ap = action_problems(t["actions"])
        check(f"{label}: next steps (order, one per contact, links)", "≤ 5, priority order, each link opens its contact",
              f"{[a['kind'] for a in t['actions']]}" + (f"; PROBLEMS {ap}" if ap else ""), not ap)
        if email and t["actions"]:
            bad = await open_links(email, t["actions"])
            check(f"{label}: next steps clicked in the browser", "each opens the right contact showing the draft / reply / meeting",
                  bad or f"{len(t['actions'])} opened correctly", not bad)
        return t

    try:
        print("== fresh account")
        o1, c1 = await fresh_owner("today-fresh")
        made.append((o1, c1))
        await state("fresh account", o1, c1)

        print("== demo story")
        o2, c2 = await fresh_guest()
        made.append((o2, c2))
        await state("demo story", o2, c2)

        print("== busy account")
        o3, c3 = await fresh_owner("today-busy")
        made.append((o3, c3))
        await busy(o3)
        email = await db().fetchval("SELECT email FROM users WHERE user_id = $1", o3)
        t = await state("busy account (20+ items)", o3, c3, email)
        n_items = sum(t["counts"][k] for k in ("replies", "drafts", "invites", "meetings_today", "calls", "lessons_new", "lessons_stronger"))
        check("busy account size", "20+ items on Today", f"{n_items} items", n_items >= 20)

        print("== busy account, replies answered: the next kinds of steps")
        for cid in await db().fetch("SELECT DISTINCT contact_id FROM messages WHERE owner_id = $1 AND direction = 'in'", o3):
            await msg(o3, cid["contact_id"], "out", "sent", NOW - timedelta(minutes=5), to="x@x.example")
        t2 = (await c3.get("/today")).json()
        ap = action_problems(t2["actions"])
        kinds = [a["kind"] for a in t2["actions"]]
        check("busy account after answering the replies: next steps", "invites, then the rest in priority order; valid links",
              f"{kinds}" + (f"; PROBLEMS {ap}" if ap else ""), not ap and "invite" in kinds and "reply" not in kinds)
        bad = await open_links(email, t2["actions"])
        check("busy account after answering the replies: steps clicked in the browser", "each opens the right contact showing the meeting / draft / first-email button",
              bad or f"{len(t2['actions'])} opened correctly ({kinds})", not bad)

        print("== caching")
        a = (await c3.get("/today")).json()["briefing"]
        b = (await c3.get("/today")).json()["briefing"]
        same = a["cached"] and b["cached"] and a["written_at"] == b["written_at"] and a["zh"] == b["zh"]
        cid = await db().fetchval("SELECT id FROM nodes WHERE owner_id = $1 AND kind = 'contact' AND title = 'Mori Yuki'", o3)
        await msg(o3, cid, "out", "draft", NOW, to="buyer10@busy-qa.example")
        changed = (await c3.get("/today")).json()["briefing"]
        again = (await c3.get("/today")).json()["briefing"]
        forced = (await c3.get("/today", params={"refresh": True})).json()["briefing"]
        check("briefing cache: same facts → same briefing; new facts → new one; refresh → new one",
              "cached twice (same time); a new draft → rewritten; then cached; refresh=true → rewritten",
              f"same facts cached {same}; after a new draft cached {changed['cached']} ({changed['written_at'][11:19]}); "
              f"next load cached {again['cached']}; refresh cached {forced['cached']} ({forced['written_at'][11:19]})",
              same and not changed["cached"] and again["cached"] and not forced["cached"] and forced["written_at"] > changed["written_at"])
        n_drafts = (await c3.get("/today")).json()["counts"]["drafts"]
        drafts_line = any(str(n_drafts) in l for l in changed["zh"])
        log_case(CARD, f"the rewritten briefing has the new draft count ({n_drafts})", f"a line with {n_drafts}", changed["zh"][:3], drafts_line)

        bug = None if not failed else new_bug("P1", "Today page problems", "qa_today.py", "all cases pass", ", ".join(failed), CARD)
        log_case(CARD, "Today overall", "all cases pass", failed or "all passed", not failed, bug)
        add_cost(CARD, 0.30, "4 briefings + 4 judgements")
    finally:
        for o, c in made:
            await c.aclose()
            await db().execute("DELETE FROM users WHERE user_id = $1", o)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
