"""QA card 7.29: a brand-new real account, start to first rehearsal, in isolated headless Chrome profiles (your own
browser is not touched). Needs the QA backend and the frontend dev server on :3001.
  source scripts/qa_env.sh && cd backend && .venv/bin/python -m scripts.qa_onboarding

  1. register on the landing page → the empty Today with Getting Started
  2. every page's empty state (Today, Discover, Contacts, Calls, Playbook) in English, then in 中文: friendly, with a
     next step (a link or button)
  3. the company profile: every field validated by the server (and the error names the field, in the page's
     language); a valid profile saved through the form → the "Your company" hub node appears
  4. first search → save the top match → its first email drafted → a rehearsal that ends with a summary
  5. language: switched to 中文 in browser A, signed out, signed in on browser B (a separate Chrome profile): 中文;
     and a sign-up made after picking 中文 on the landing page keeps 中文 for the account
Screenshots: docs/qa/out/onboarding/
"""
import asyncio
import base64
import json
import re
import shutil
import subprocess
import tempfile
import time
import urllib.request
import uuid

import httpx
import websockets

from scripts.qa_common import BASE, OUT, PASSWORD, add_cost, log_case, new_bug

from core import close_db, db, init_db  # noqa: E402

CARD = "7.29"
APP = "http://localhost:3001"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
SHOTS = OUT / "onboarding"
CJK = re.compile(r"[一-鿿]")


class Browser:
    """One isolated Chrome profile with one page."""

    def __init__(self, port: int):
        self.port, self.n, self.pending = port, 0, {}

    async def __aenter__(self):
        self.dir = tempfile.mkdtemp(prefix="bridge-qa-onboard-")
        self.proc = subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port={self.port}", f"--user-data-dir={self.dir}",
                                      "--window-size=1440,900", "--no-first-run", "--lang=en-US", "about:blank"],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(60):
            try:
                targets = json.load(urllib.request.urlopen(f"http://127.0.0.1:{self.port}/json/list"))
                break
            except OSError:
                time.sleep(0.25)
        self.ws = await websockets.connect(next(t["webSocketDebuggerUrl"] for t in targets if t["type"] == "page"), max_size=None)
        self.pump_task = asyncio.create_task(self.pump())
        await self.send("Page.enable")
        await self.send("Network.enable")
        await self.send("Emulation.setDeviceMetricsOverride", width=1440, height=900, deviceScaleFactor=1, mobile=False)
        return self

    async def __aexit__(self, *exc):
        self.pump_task.cancel()
        await self.ws.close()
        self.proc.terminate()
        self.proc.wait(10)
        shutil.rmtree(self.dir, ignore_errors=True)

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
        m = await asyncio.wait_for(fut, 180)
        if "error" in m:
            raise RuntimeError(f"{method}: {m['error']}")
        return m.get("result", {})

    async def js(self, expr):
        r = await self.send("Runtime.evaluate", expression=expr, awaitPromise=True, returnByValue=True)
        if r.get("exceptionDetails"):
            raise RuntimeError(f"JS: {expr[:80]}… {r['exceptionDetails'].get('exception', {}).get('description', '')[:200]}")
        return r["result"].get("value")

    async def wait_for(self, expr, timeout=30):
        t0 = time.monotonic()
        while time.monotonic() - t0 < timeout:
            try:
                if await self.js(expr):
                    return True
            except RuntimeError:
                pass
            await asyncio.sleep(0.4)
        return False

    async def go(self, path, settle=1.5):
        await self.send("Page.navigate", url=APP + path)
        await self.wait_for("document.readyState === 'complete'")
        await asyncio.sleep(settle)

    async def click(self, sel):
        await self.js(f"document.querySelector({json.dumps(sel)}).click(); true")

    async def fill(self, sel, value):
        await self.js(f"""(() => {{ const el = document.querySelector({json.dumps(sel)});
            const proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
            Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, {json.dumps(value)});
            el.dispatchEvent(new Event('input', {{bubbles: true}})); return true; }})()""")

    async def text(self, sel="body"):
        return await self.js(f"(document.querySelector({json.dumps(sel)}) || {{}}).innerText || ''")

    async def toast(self, before: str = "", timeout=15):
        """The newest toast's text, once one appears that differs from `before` (toasts are left to the page)."""
        q = "([...document.querySelectorAll('[data-sonner-toast]')].map(e => e.innerText).shift() || '')"
        await self.wait_for(f"{q} && {q} !== {json.dumps(before)}", timeout)
        return await self.js(q)

    async def shot(self, name):
        res = await self.send("Page.captureScreenshot", format="png")
        (SHOTS / f"{name}.png").write_bytes(base64.b64decode(res["data"]))

    async def cookie(self):
        return next((c["value"] for c in (await self.send("Network.getCookies", urls=[BASE]))["cookies"] if c["name"] == "session_token"), "")


EMPTY = {  # page: (English text, Chinese text, selector of its next step)
    "/contacts": ("No contacts yet", "还没有联系人", "a[href='/discover']"),
    "/calls": ("No calls yet", "还没有通话", "a[href='/contacts']"),
    "/playbook": ("Start your playbook", "开始建立你的经验库", "[data-testid=empty-add-zhihu]"),
    "/discover": ("Try one of the examples", "试试上面的示例", "[data-testid=goal-input]"),
    "/today": ("Get started in three steps", "三步开始使用", "[data-testid=start-1]"),
}


async def register(b: Browser, email: str, lang: str) -> None:
    await b.go("/")
    await b.click(f"[data-testid=landing-lang-{lang}]")
    await b.js("localStorage.setItem('bridge.tour.done', '1'); true")
    await b.click("[data-testid=header-login-button]")  # the sign-in form lives in a dialog on the new landing page
    await b.wait_for("!!document.querySelector('[data-testid=toggle-mode]')", 10)
    await b.click("[data-testid=toggle-mode]")
    await asyncio.sleep(0.3)
    await b.fill("#name", "QA Onboarding")
    await b.fill("#email", email)
    await b.fill("#password", PASSWORD)
    await b.click("[data-testid=email-submit]")
    await b.wait_for("location.pathname === '/today'", 20)


async def main() -> None:
    await init_db()
    SHOTS.mkdir(parents=True, exist_ok=True)
    failed, users = [], []

    def check(label, expected, actual, ok):
        log_case(CARD, label, expected, actual, ok)
        if not ok:
            failed.append(label)

    email = f"qa-onboard-{uuid.uuid4().hex[:8]}@example.com"
    try:
        async with Browser(9341) as a:
            print("== 1 register → empty Today")
            await register(a, email, "en")
            users.append(await db().fetchval("SELECT user_id FROM users WHERE email = $1", email))
            ok = await a.wait_for("!!document.querySelector('[data-testid=getting-started]')", 20)
            await a.shot("today-new-en")
            gs = await a.text("[data-testid=getting-started]")
            check("register → Today", "lands on Today with Getting Started (3 steps, the first one linking to Settings)",
                  f"path {await a.js('location.pathname')}; getting started {ok}: {gs[:90]!r}",
                  ok and await a.js("document.querySelector('[data-testid=start-1]').getAttribute('href') === '/settings'"))

            print("== 2 empty states, English then 中文")
            c = httpx.AsyncClient(base_url=BASE, timeout=120, cookies={"session_token": await a.cookie()})
            for lang in ("en", "zh"):
                if lang == "zh":
                    await a.click("[data-testid=lang-zh]")
                    await asyncio.sleep(1)
                bad = []
                for path, (en, zh, nxt) in EMPTY.items():
                    await a.go(path, settle=2)
                    body = await a.text()
                    want = en if lang == "en" else zh
                    has_next = await a.js(f"!!document.querySelector({json.dumps(nxt)})")
                    if (want and want not in body) or not has_next or (lang == "zh" and not CJK.search(body)):
                        bad.append(f"{path}: text {'ok' if not want or want in body else 'missing'}, next step {has_next}")
                    await a.shot(f"empty-{path.strip('/')}-{lang}")
                check(f"empty states in {'English' if lang == 'en' else '中文'}: Today, Discover, Contacts, Calls, Playbook",
                      "a friendly line and a next step on each", bad or "all five", not bad)
            saved_lang = (await c.get("/profile")).json()["ui_language"]
            check("switching to 中文 is saved to the account", "profile ui_language = zh", saved_lang, saved_lang == "zh")

            print("== 3 company profile")
            good = {"company_name": "QA Onboarding Lighting", "company_name_zh": "QA 入门照明", "city": "Ningbo, China",
                    "products": ["LED panel lights", "LED downlights"], "strengths": ["CE and RoHS certified", "3-year warranty"],
                    "ideal_buyers": "Lighting distributors who supply hotels", "target_countries": ["Spain"], "languages": ["Chinese", "English"],
                    "timezone": "Asia/Shanghai", "work_start": "09:00", "work_end": "21:00", "sender_name": "Wang Fang", "owner_email": "",
                    "daily_briefing": True, "ui_language": "zh"}
            bad_values = {"company_name": "   ", "company_name_zh": "名" * 81, "city": "c" * 121, "ideal_buyers": "b" * 1001,
                          "sender_name": "s" * 121, "owner_email": "not an email", "timezone": "Mars/Phobos", "work_start": "9am",
                          "work_end": "08:00", "ui_language": "fr"}
            refused = []
            for field, value in bad_values.items():
                r = await c.put("/profile", json={**good, field: value})
                loc = (r.json().get("detail") or [{}])[0].get("loc", []) if r.status_code == 422 else []
                if r.status_code != 422 or field not in loc:
                    refused.append(f"{field}: {r.status_code} {str(r.json())[:80]}")
            check(f"profile validation by the server, {len(bad_values)} fields", "each bad value refused (422) naming its field",
                  refused or "all refused", not refused)
            await a.go("/settings", settle=2)
            await a.fill("#p-name", "   ")
            await a.fill("#p-tz", "Asia/Shanghai")
            await a.click("[data-testid=profile-save]")
            t1 = await a.toast()
            await a.fill("#p-name", "QA Onboarding Lighting")
            await a.fill("#p-tz", "Mars/Phobos")
            await a.click("[data-testid=profile-save]")
            t2 = await a.toast(t1)
            await a.shot("settings-error-zh")
            check("the form shows the server's refusal, naming the field in 中文", "公司名称…required; 时区…Unknown time zone",
                  [t1, t2], "公司" in t1 and "时区" in t2)
            for sel, value in [("#p-name", good["company_name"]), ("#p-zh", good["company_name_zh"]), ("#p-city", good["city"]),
                               ("#p-products", "\n".join(good["products"])), ("#p-strengths", "\n".join(good["strengths"])),
                               ("#p-buyers", good["ideal_buyers"]), ("#p-countries", "Spain"), ("#p-langs", "Chinese, English"),
                               ("#p-sender", good["sender_name"]), ("#p-tz", "Asia/Shanghai")]:
                await a.fill(sel, value)
            await a.click("[data-testid=profile-save]")
            t3 = await a.toast(t2)
            prof = (await c.get("/profile")).json()
            hub = [n for n in (await c.get("/playbook/graph")).json()["nodes"] if n["kind"] == "you"]
            check("a valid profile through the form", "saved (toast), lists split, language still 中文, the hub node appears",
                  f"toast {t3!r}; products {prof['products']}; ui_language {prof['ui_language']}; hub {[h['title'] for h in hub]}",
                  prof["company_name"] == good["company_name"] and prof["products"] == good["products"] and prof["ui_language"] == "zh"
                  and hub and hub[0]["title"] == good["company_name"])

            print("== 4 first search → save → draft → rehearsal")
            await a.go("/discover", settle=2)
            await a.fill("[data-testid=goal-input]", "Lighting distributors in Spain that supply hotels")
            await a.js("document.querySelector('[data-testid=goal-input]').form.requestSubmit(); true")
            found = await a.wait_for("!!document.querySelector('[data-testid=save-1]')", 420)
            await a.shot("discover-results")
            contacts = []
            if found:
                await a.click("[data-testid=save-1]")
                for _ in range(40):  # the button greys out while saving; wait for the contact itself
                    contacts = [n for n in (await c.get("/playbook/graph")).json()["nodes"] if n["kind"] == "contact"]
                    if contacts:
                        break
                    await asyncio.sleep(1)
                await asyncio.sleep(1)
                await a.shot("discover-saved")
            check("first search and save", "matches appear; the top one saved as a contact", f"matches {found}; contacts {[n['title'] for n in contacts]}",
                  found and len(contacts) >= 1)
            drafted = rehearsed = False
            summary = ""
            if contacts:
                cid = contacts[0]["id"]
                await a.go(f"/contacts?open={cid}", settle=2)
                await a.wait_for("!!document.querySelector('[data-testid=contact-panel]')", 20)
                if await a.js("!!document.querySelector('[data-testid=write-first]')"):
                    await a.click("[data-testid=write-first]")
                drafted = await a.wait_for("!!document.querySelector('[data-testid=draft-editor]')", 120)
                await a.shot("first-draft")
                await a.click("[data-testid=call-rehearse]")
                started = await a.wait_for("!!document.querySelector('[data-testid=live-call]')", 20)
                t0 = time.monotonic()
                call = {}
                while started and time.monotonic() - t0 < 420:
                    calls = (await c.get("/calls", params={"contact_id": cid})).json()["calls"]
                    call = calls[0] if calls else {}
                    if call.get("processed_at") or call.get("status") == "failed":
                        break
                    await asyncio.sleep(5)
                rehearsed = bool(call.get("processed_at")) and call.get("status") == "completed"
                await asyncio.sleep(3)
                summary = await a.text("[data-testid=live-call]")
                await a.shot("first-rehearsal")
            check("first draft", "the draft editor opens with the first email", drafted, drafted)
            check("first rehearsal", "starts, finishes, summary saved", f"rehearsed {rehearsed}; screen: {summary[:120]!r}", rehearsed)
            await a.go("/today", settle=3)
            gs_gone = not await a.js("!!document.querySelector('[data-testid=getting-started]')")
            briefing_ok = await a.wait_for("!!document.querySelector('[data-testid=briefing-zh]') || !!document.querySelector('[data-testid=briefing] li')", 60)
            await a.shot("today-after-zh")
            check("Today after the first steps (中文)", "Getting Started gone, a real briefing", f"getting started gone {gs_gone}; briefing {briefing_ok}",
                  gs_gone and briefing_ok)
            await c.aclose()
            await a.click("[data-testid=sign-out]")
            await a.wait_for("location.pathname === '/' || !!document.querySelector('[data-testid=landing-page]')", 15)

        print("== 5 language follows the account to another browser")
        async with Browser(9342) as b:
            await b.go("/")
            await b.js("localStorage.setItem('bridge.tour.done', '1'); true")
            start_lang = await b.js("document.documentElement.lang")
            await b.click("[data-testid=header-login-button]")
            await b.wait_for("!!document.querySelector('#email')", 10)
            await b.fill("#email", email)
            await b.fill("#password", PASSWORD)
            await b.click("[data-testid=email-submit]")
            await b.wait_for("location.pathname === '/today'", 20)
            zh = await b.wait_for("document.documentElement.lang === 'zh-CN'", 15)
            nav = await b.text("nav") or await b.text("[data-testid=nav-today]")
            await b.shot("browser-b-zh")
            check("sign in on another browser (a separate Chrome profile, English by default)", "the app switches to 中文",
                  f"before sign-in {start_lang}; after {await b.js('document.documentElement.lang')}; nav {nav[:40]!r}", zh and CJK.search(nav or ""))

        async with Browser(9343) as c3:
            email3 = f"qa-onboard-zh-{uuid.uuid4().hex[:6]}@example.com"
            await register(c3, email3, "zh")
            users.append(await db().fetchval("SELECT user_id FROM users WHERE email = $1", email3))
            lang3 = await db().fetchval("SELECT ui_language FROM profiles WHERE owner_id = $1", users[-1])
            check("sign up after picking 中文 on the landing page", "the new account's language is 中文", lang3, lang3 == "zh")

        bug = None if not failed else new_bug("P1", "Onboarding problems", "qa_onboarding.py", "every step works", ", ".join(failed), CARD)
        log_case(CARD, "a new owner from sign-up to a first rehearsal (screenshots docs/qa/out/onboarding/)", "all steps work without help",
                 failed or "all passed", not failed, bug)
        add_cost(CARD, 0.9, "1 discovery, 1 draft, 1 rehearsal + processing, a briefing")
    finally:
        if users:
            await db().execute("DELETE FROM users WHERE user_id = ANY($1::text[])", [u for u in users if u])
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
