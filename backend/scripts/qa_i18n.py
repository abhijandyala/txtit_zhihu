"""QA card 7.30: the i18n sweep. A Try-demo visitor in isolated headless Chrome goes through every page, panel, dialog
and a few toasts and errors, in 中文 and then in English, and lists what is in the wrong language.
Needs the QA backend and the frontend dev server on :3001.
  source scripts/qa_env.sh && cd backend && .venv/bin/python -m scripts.qa_i18n [zh|en|both]

中文 mode flags English runs (2+ letters) that are not: a name in this account (companies, contacts, the owner's
company, people), the owner's own profile text, a brand / standard (Bridge, Zhihu, LED, CE, PSE…), an email / URL, or
a buyer's / agent's original words (shown next to their translation). English mode flags Chinese / Japanese that is
not a name or original words. Report: docs/qa/out/i18n/report-<lang>.md; screenshots docs/qa/out/i18n/<lang>/
"""
import asyncio
import base64
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

from scripts.qa_common import BASE, OUT, log_case, new_bug

from core import close_db, db, init_db  # noqa: E402

CARD = "7.30"
APP = "http://localhost:3001"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
DIR = OUT / "i18n"
BRANDS = {"bridge", "zhihu", "zhida", "led", "ai", "ce", "rohs", "pse", "oem", "odm", "fob", "cif", "exw", "enec", "ul", "dlc",
          "eprel", "ip", "ik", "cri", "lm", "w", "k", "obsidian", "resend", "twilio", "openai", "gpt", "utc", "gmt", "id", "pdf",
          "ics", "csv", "url", "api", "llc", "sl", "sa", "kk", "gmbh", "ltda", "co", "ltd", "inc", "srl", "s.l", "dubai", "en",
          "zh", "pcs", "moq", "b2b", "voip", "wechat", "whatsapp", "linkedin", "google", "chrome", "mac", "x"}
EN_RUN = re.compile(r"[A-Za-z][A-Za-z'’\-.]*(?:[ /&,][A-Za-z][A-Za-z'’\-.]*)*")
CJK_RUN = re.compile(r"[一-鿿ぁ-ヿ][一-鿿ぁ-ヿ（）·、，。！？：；“”0-9 ]*")
COLLECT = """(() => { const out = []; const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let n;
  while ((n = w.nextNode())) { const t = n.nodeValue.trim(); const el = n.parentElement; if (!t || !el) continue;
    if (el.closest('script,style,noscript,[data-sonner-toaster] [data-close-button]')) continue;
    if (el.closest('a[href^="http"]')) continue;  // a source's own title (a Zhihu post, a web page): kept as written
    const st = getComputedStyle(el); if (st.display === 'none' || st.visibility === 'hidden') continue;
    const r = el.getBoundingClientRect(); if (!r.width && !r.height) continue; out.push(t); }
  document.querySelectorAll('[placeholder],[title],[aria-label]').forEach(e => ['placeholder', 'title', 'aria-label']
    .forEach(a => { const v = e.getAttribute(a); if (v) out.push(v); }));
  return out; })()"""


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
            return None
        return r["result"].get("value")

    async def wait_for(self, expr, timeout=20):
        t0 = time.monotonic()
        while time.monotonic() - t0 < timeout:
            if await self.js(expr):
                return True
            await asyncio.sleep(0.4)
        return False

    async def go(self, path, settle=2.5):
        await self.send("Page.navigate", url=APP + path)
        await self.wait_for("document.readyState === 'complete'")
        await asyncio.sleep(settle)

    async def shot(self, path):
        res = await self.send("Page.captureScreenshot", format="png")
        path.write_bytes(base64.b64decode(res["data"]))


async def allowed_text(o: str) -> tuple[set, list]:
    """Names in this account (exact strings) and original words (substring match)."""
    names = set()
    for r in await db().fetch("SELECT title, kind, data FROM nodes WHERE owner_id = $1 AND kind IN ('company', 'contact', 'you')", o):
        names.add(r["title"])
        if r["title"].endswith(" team"):  # shown as "<company> 团队" in 中文
            names.add(r["title"][:-5])
        d = r["data"] or {}
        for k in ("website", "email", "city", "role"):
            if isinstance(d.get(k), str):
                names.add(d[k])
    p = await db().fetchrow("SELECT * FROM profiles WHERE owner_id = $1", o)
    if p:
        for k in ("company_name", "company_name_zh", "city", "ideal_buyers", "sender_name"):
            names.add(p[k] or "")
        for k in ("products", "strengths", "target_countries", "languages"):
            names.update(p[k] or [])
    names.add(await db().fetchval("SELECT name FROM users WHERE user_id = $1", o) or "")
    for r in await db().fetch("SELECT goal, result FROM discoveries WHERE owner_id = $1", o):
        names.add(r["goal"])  # what the owner typed
        for c in (r["result"] or {}).get("candidates", []):
            names.update(x for x in (c.get("name"), c.get("website"), c.get("city")) if x)
            k = c.get("contacts") or {}
            names.update(p.get("name", "") for p in k.get("people") or [])
            names.update(e.get("value", "") for e in k.get("emails") or [])
    originals = []
    for r in await db().fetch("SELECT body, subject FROM messages WHERE owner_id = $1", o):
        originals += [r["body"] or "", r["subject"] or ""]
    for r in await db().fetch("SELECT transcript, persona FROM calls WHERE owner_id = $1", o):
        originals += [l.get("text", "") for l in r["transcript"] or []] + [r["persona"] or ""]
    names.add("出海")  # the brand: Bridge 出海
    for r in await db().fetch("SELECT body FROM nodes WHERE owner_id = $1 AND kind = 'interaction'", o):
        originals.append(r["body"] or "")
    for r in await db().fetch("SELECT quote FROM lesson_uses WHERE owner_id = $1", o):
        originals.append(r["quote"] or "")
    names.update({"Yuki Mori", "Sapporo Light Co.", "Hiroshi Sato", "Kyoto Light Works",  # example buyers in placeholders
                  "Me interesa. ¿Podemos hablar el martes a las 11:30?", "Mars/Phobos", "Phobos"})  # a sample buyer reply; the test's own input
    return {n for n in names if n}, [x for x in originals if x]


def leftovers(texts: list[str], lang: str, names: set, originals: list, links: set = frozenset()) -> list[str]:
    blob = "\n".join(originals)
    out = []
    for t in texts:
        if t in names or t.lower().startswith(("http", "mailto")) or "@" in t or re.fullmatch(r"[A-Z][a-z]+/[A-Za-z_/]+", t):
            continue  # names, links, time zone ids
        if any(t in n for n in names if len(t) > 3) or (len(t) > 3 and t.strip("“”\"'") in blob):
            continue
        rest = t
        for n in sorted(names, key=len, reverse=True):
            if len(n) > 2:
                rest = rest.replace(n, " ")
        if lang == "zh":
            cjk = len(re.findall(r"[一-鿿ぁ-ヿ]", rest))
            if cjk and len(re.findall(r"[A-Za-z]", rest)) <= 2 * cjk:  # names and brands inside a Chinese sentence
                continue
            for run in EN_RUN.findall(rest):
                words = [w for w in re.split(r"[ /&,]", run) if w]
                real = [w for w in words if len(w.strip(".'’-")) >= 2 and w.strip(".'’-").lower() not in BRANDS
                        and not re.fullmatch(r"[A-Z0-9]{2,}(?:-[A-Z0-9]+)*", w)]
                if real and not (run in blob):
                    out.append(run if len(run) < 120 else run[:117] + "…")
        else:
            if t in links:  # the title of a Chinese source it links to (Zhihu posts, web pages)
                continue
            for run in CJK_RUN.findall(rest):
                run = run.strip().strip("“”")
                if re.search(r"[ぁ-ヿ]", run):  # Japanese: a buyer's own words or a quoted phrase
                    continue
                if run and run not in blob and run not in {"中文"} and not any(run in n for n in names):
                    out.append(run.strip()[:80])
    return list(dict.fromkeys(out))


async def sweep(page: Page, o: str, lang: str) -> dict:
    """Visit everything; returns {view: [leftovers]}."""
    folder = DIR / lang
    folder.mkdir(parents=True, exist_ok=True)
    names, originals = await allowed_text(o)
    found = {}

    async def view(name: str):
        await asyncio.sleep(0.8)
        texts = await page.js(COLLECT) or []
        links = set(await page.js("[...document.querySelectorAll('a[href^=http]')].map(a => a.innerText.trim())") or [])
        found[name] = leftovers(texts, lang, names, originals, links)
        await page.shot(folder / f"{name}.png")

    async def click(sel, settle=1.5):
        ok = await page.js(f"(() => {{ const e = document.querySelector({json.dumps(sel)}); if (!e) return false; e.click(); return true; }})()")
        await asyncio.sleep(settle)
        return ok

    async def escape():
        for t in ("keyDown", "keyUp"):
            await page.send("Input.dispatchKeyEvent", type=t, key="Escape", code="Escape", windowsVirtualKeyCode=27)
        await asyncio.sleep(0.5)

    await page.js(f"localStorage.setItem('bridge.lang', '{lang}'); true")
    await page.go("/today", settle=4)
    await view("today")
    await page.go("/playbook", settle=6)
    await view("playbook")
    graph = await page.js(f"fetch('{BASE}/playbook/graph', {{credentials: 'include'}}).then(r => r.json())") or {"nodes": []}
    picks = {}
    for n in graph["nodes"]:
        k = n["kind"] if n["kind"] != "lesson" else f"lesson-{n.get('lesson_type')}"
        if k not in picks or (n["kind"] == "lesson" and (n.get("data") or {}).get("source") == "zhihu" and "zhihu" not in picks):
            picks["zhihu" if n["kind"] == "lesson" and (n.get("data") or {}).get("source") == "zhihu" else k] = n
    for k, n in picks.items():  # open each kind's panel through ?glow (selects it)
        await page.go(f"/playbook?glow={n['id']}", settle=4)
        await page.wait_for("!!document.querySelector('[data-testid=node-panel] h2')", 10)
        await view(f"playbook-panel-{k}")
    await page.go("/playbook", settle=4)
    if await click("[data-testid=open-brief]"):
        contact = next((n["title"] for n in graph["nodes"] if n["kind"] == "contact"), "")
        await page.js(f"""(() => {{ const el = document.querySelector('#b-contact');
            Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(el, {json.dumps(contact)});
            el.dispatchEvent(new Event('input', {{bubbles: true}})); return true; }})()""")
        await click("[data-testid=brief-submit]", 0.5)
        await page.wait_for("!!document.querySelector('[data-testid=briefing-result]')", 40)
        await view("dialog-brief")
        await escape()
    if await click("[data-testid=open-add]"):
        await view("dialog-add-conversation")
        await escape()
    if await click("[data-testid=open-seed]"):
        await view("dialog-zhihu-notes")
        await escape()
    await page.go("/discover", settle=3)
    await view("discover")
    if await page.js("(() => { const b = [...document.querySelectorAll('aside button, [data-testid^=history] button, nav ~ div button')].find(x => /\\d/.test(x.innerText)); if (b) { b.click(); return true; } return false; })()"):
        await asyncio.sleep(3)
    await page.wait_for("!!document.querySelector('[data-testid=match-1]')", 15)
    await view("discover-results")
    await page.go("/contacts", settle=3)
    await view("contacts")
    rows = await page.js("document.querySelectorAll('[data-testid=contact-row]').length") or 0
    for i in range(min(rows, 4)):
        await page.go("/contacts", settle=2)
        await page.js(f"document.querySelectorAll('[data-testid=contact-row]')[{i}].click(); true")
        await page.wait_for("!!document.querySelector('[data-testid=contact-panel] h2')", 10)
        await asyncio.sleep(2)
        await page.js("document.querySelectorAll('[data-testid=contact-panel] details').forEach(d => d.open = true); true")
        await view(f"contact-panel-{i + 1}")
    await page.go("/calls", settle=3)
    await page.wait_for("document.querySelectorAll('[data-testid=call-row]').length > 0", 40)
    await view("calls")
    n_calls = await page.js("document.querySelectorAll('[data-testid=call-row]').length") or 0
    for i in range(min(n_calls, 3)):
        await page.js(f"document.querySelectorAll('[data-testid=call-row]')[{i}].click(); true")
        await page.wait_for("!!document.querySelector('[data-testid=call-summary]')", 30)
        await asyncio.sleep(1.5)
        await view(f"call-detail-{i + 1}")
    await page.go("/settings", settle=3)
    await view("settings")
    # a toast and an error
    await page.js("""(() => { const el = document.querySelector('#p-tz');
        Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(el, 'Mars/Phobos');
        el.dispatchEvent(new Event('input', {bubbles: true})); document.querySelector('[data-testid=profile-save]').click(); return true; })()""")
    await page.wait_for("document.querySelectorAll('[data-sonner-toast]').length > 0", 10)
    await view("toast-error-settings")
    await page.go("/nowhere-qa", settle=2)
    await view("page-not-found")
    return found


async def main() -> None:
    which = next((a for a in sys.argv[1:] if a in ("zh", "en", "both")), "both")
    explore = "explore" in sys.argv  # just the report, nothing logged
    await init_db()
    DIR.mkdir(parents=True, exist_ok=True)
    profile = tempfile.mkdtemp(prefix="bridge-qa-i18n-")
    chrome = subprocess.Popen([CHROME, "--headless=new", "--remote-debugging-port=9351", f"--user-data-dir={profile}",
                               "--window-size=1440,900", "--no-first-run", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    o = None
    totals = {}
    try:
        for _ in range(60):
            try:
                targets = json.load(urllib.request.urlopen("http://127.0.0.1:9351/json/list"))
                break
            except OSError:
                time.sleep(0.25)
        async with websockets.connect(next(t["webSocketDebuggerUrl"] for t in targets if t["type"] == "page"), max_size=None) as ws:
            page = Page(ws)
            pump = asyncio.create_task(page.pump())
            await page.send("Page.enable")
            await page.send("Emulation.setDeviceMetricsOverride", width=1440, height=900, deviceScaleFactor=1, mobile=False)
            await page.go("/")
            await page.js("localStorage.setItem('bridge.tour.done', '1'); true")
            me = await page.js(f"fetch('{BASE}/auth/demo', {{method: 'POST', credentials: 'include'}}).then(r => r.json())")
            o = me["user_id"]
            for lang in (["zh", "en"] if which == "both" else [which]):
                found = await sweep(page, o, lang)
                total = sum(len(v) for v in found.values())
                totals[lang] = total
                lines = [f"# i18n sweep: {'中文' if lang == 'zh' else 'English'} mode ({total} leftovers)", ""]
                for v, items in found.items():
                    lines.append(f"## {v} ({len(items)})")
                    lines += [f"- `{x}`" for x in items] or ["- none"]
                    lines.append("")
                (DIR / f"report-{lang}.md").write_text("\n".join(lines), encoding="utf-8")
                print(f"{lang}: {total} leftovers over {len(found)} views → docs/qa/out/i18n/report-{lang}.md")
            pump.cancel()
        for lang, total in ({} if explore else totals).items():
            bug = None if total == 0 else new_bug("P2", f"Wrong-language text left in {'中文' if lang == 'zh' else 'English'} mode",
                                                  "qa_i18n.py", "none", f"{total} (docs/qa/out/i18n/report-{lang}.md)", CARD)
            log_case(CARD, f"i18n sweep, {'中文' if lang == 'zh' else 'English'} mode (every page, panel, dialog, a toast, an error)",
                     "no wrong-language text except names, original words and brands", f"{total} leftovers (report-{lang}.md)", total == 0, bug)
    finally:
        chrome.terminate()
        chrome.wait(10)
        shutil.rmtree(profile, ignore_errors=True)
        if o:
            await db().execute("DELETE FROM users WHERE user_id = $1", o)
        await close_db()


import websockets  # noqa: E402

if __name__ == "__main__":
    asyncio.run(main())
