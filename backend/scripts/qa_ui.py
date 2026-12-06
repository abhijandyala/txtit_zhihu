"""QA card 7.31: the UI sweep. A Try-demo visitor in isolated headless Chrome (needs the QA backend and the frontend
dev server on :3001).  source scripts/qa_env.sh && cd backend && .venv/bin/python -m scripts.qa_ui

  1. every page (Today, Playbook, Discover with results, Contacts + a contact, Calls + a call, Settings) at 1440, 1280,
     1024, 768 and 390 wide: no sideways scrolling, nothing sticking out of the window; on 390 the menu opens and works
  2. states: loading (a slow network) shows a spinner, and with the API blocked every page shows a clear error (not a
     blank page or an endless spinner)
  3. keyboard: Tab moves top to bottom with a visible focus ring; a dialog opens with Enter, keeps focus inside,
     closes with Escape and gives focus back
  4. every button / link / field has a name; badges have enough contrast (WCAG AA: 4.5:1)
  5. zero console errors or warnings while signed in
Screenshots: docs/qa/out/ui/<width>/<page>.png ; findings: docs/qa/out/ui/report.md
"""
import asyncio
import base64
import json
import shutil
import subprocess
import tempfile
import time
import sys
import urllib.request

import websockets

from scripts.qa_common import BASE, OUT, log_case, new_bug

from core import close_db, db, init_db  # noqa: E402

CARD = "7.31"
APP = "http://localhost:3001"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
DIR = OUT / "ui"
WIDTHS = [1440, 1280, 1024, 768, 390]
EXPLORE = "explore" in sys.argv  # report only, nothing logged


class Page:
    def __init__(self, ws):
        self.ws, self.n, self.pending, self.console = ws, 0, {}, []

    async def pump(self):
        async for raw in self.ws:
            m = json.loads(raw)
            if "id" in m:
                fut = self.pending.pop(m["id"], None)
                if fut:
                    fut.set_result(m)
                continue
            method, p = m.get("method"), m.get("params", {})
            if method == "Runtime.consoleAPICalled" and p.get("type") in ("error", "warning", "assert"):
                text = " ".join(str(a.get("value", a.get("description", ""))) for a in p.get("args", []))
                self.console.append((p["type"], text[:300]))
            elif method == "Runtime.exceptionThrown":
                self.console.append(("exception", p["exceptionDetails"].get("exception", {}).get("description", "")[:300]))
            elif method == "Log.entryAdded" and p["entry"]["level"] in ("error", "warning"):
                e = p["entry"]
                self.console.append((e["level"], f"{e.get('source')}: {e.get('text', '')[:200]} {e.get('url', '')[:120]}"))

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
        return None if r.get("exceptionDetails") else r["result"].get("value")

    async def wait_for(self, expr, timeout=20):
        t0 = time.monotonic()
        while time.monotonic() - t0 < timeout:
            if await self.js(expr):
                return True
            await asyncio.sleep(0.3)
        return False

    async def go(self, path, settle=2.5):
        await self.send("Page.navigate", url=APP + path)
        await self.wait_for("document.readyState === 'complete'")
        await asyncio.sleep(settle)

    async def size(self, w, h=900):
        await self.send("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=w < 768)

    async def shot(self, path, full=False):
        kw = {"captureBeyondViewport": True} if full else {}
        res = await self.send("Page.captureScreenshot", format="png", **kw)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(base64.b64decode(res["data"]))

    async def key(self, key, code=None, vk=0, shift=False):
        mods = 8 if shift else 0
        text = {"Enter": "\r"}.get(key)
        for t in ("keyDown", "keyUp"):
            extra = {"text": text} if text and t == "keyDown" else {}
            await self.send("Input.dispatchKeyEvent", type=t, key=key, code=code or key, windowsVirtualKeyCode=vk, modifiers=mods, **extra)
        await asyncio.sleep(0.15)


OVERFLOW = """(() => { const W = innerWidth; const out = [];
  if (document.documentElement.scrollWidth > W + 1) out.push('page scrolls sideways: ' + document.documentElement.scrollWidth + 'px');
  for (const el of document.querySelectorAll('body *')) {
    const r = el.getBoundingClientRect(); if (!r.width || !r.height) continue;
    const st = getComputedStyle(el); if (st.visibility === 'hidden' || st.position === 'fixed') continue;
    let clipped = false;
    for (let p = el.parentElement; p; p = p.parentElement) { const o = getComputedStyle(p);
      if (/(hidden|auto|scroll|clip)/.test(o.overflowX + o.overflow)) { clipped = true; break; } }
    if (!clipped && (r.right > W + 2 || r.left < -2)) out.push((el.dataset.testid || el.tagName.toLowerCase()) + ' ' + Math.round(r.left) + '→' + Math.round(r.right));
    if (out.length > 6) break; }
  return out; })()"""

LABELS = """(() => { const out = [];
  document.querySelectorAll('button, a[href], input:not([type=hidden]), select, textarea, [role=button]').forEach(el => {
    const r = el.getBoundingClientRect(); if (!r.width || !r.height) return;
    const name = (el.getAttribute('aria-label') || el.getAttribute('title') || el.innerText || el.value || el.getAttribute('placeholder') || '').trim()
      || (el.id && document.querySelector(`label[for="${el.id}"]`)?.innerText.trim()) || el.closest('label')?.innerText.trim()
      || el.getAttribute('aria-labelledby');
    if (!name) out.push(el.tagName.toLowerCase() + (el.dataset.testid ? '[' + el.dataset.testid + ']' : '') + ' ' + el.outerHTML.slice(0, 90));
  });
  return out.slice(0, 15); })()"""

CONTRAST = """(() => { const parse = c => (c.match(/[\\d.]+/g) || []).map(Number);
  const lum = ([r, g, b]) => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
  const bgOf = el => { for (let e = el; e; e = e.parentElement) { const c = parse(getComputedStyle(e).backgroundColor);
    if (c.length >= 3 && (c.length < 4 || c[3] > 0.5)) return c; } return [255, 255, 255]; };
  const out = [];
  document.querySelectorAll('span, a, button, p').forEach(el => {
    const st = getComputedStyle(el); const r = el.getBoundingClientRect();
    if (!r.width || !el.innerText.trim() || el.innerText.length > 40 || el.children.length > 2) return;
    const own = parse(st.backgroundColor); if (!(own.length >= 3 && (own.length < 4 || own[3] > 0.5))) return;  // badges: own background
    if (!/rounded/.test(el.className)) return;
    const fg = parse(st.color), bg = bgOf(el); const a = lum(fg), b = lum(bg);
    const ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
    const big = parseFloat(st.fontSize) >= 18.66 || (parseFloat(st.fontSize) >= 14 && Number(st.fontWeight) >= 700);
    if (ratio < (big ? 3 : 4.5)) out.push(`${el.innerText.trim().slice(0, 24)} ${ratio.toFixed(2)}:1 (${st.color} on ${getComputedStyle(el).backgroundColor})`);
  });
  return [...new Set(out)].slice(0, 20); })()"""


async def open_page(page: Page, name: str) -> None:
    """Go to a page and open its detail view where it has one."""
    path = {"today": "/today", "playbook": "/playbook", "discover": "/discover", "contacts": "/contacts", "contact": "/contacts",
            "calls": "/calls", "call": "/calls", "settings": "/settings"}[name]
    await page.go(path, settle=3)
    if name == "discover":
        await page.js("(() => { const b = [...document.querySelectorAll('button')].find(x => /\\d/.test(x.innerText) && x.closest('aside, [class*=border-r]')); if (b) b.click(); return true; })()")
        await page.wait_for("!!document.querySelector('[data-testid=match-1]')", 15)
    if name == "contact":
        await page.wait_for("document.querySelectorAll('[data-testid=contact-row]').length > 0", 15)
        await page.js("document.querySelector('[data-testid=contact-row]').click(); true")
        await page.wait_for("!!document.querySelector('[data-testid=contact-panel] h2')", 15)
    if name == "call":
        await page.wait_for("document.querySelectorAll('[data-testid=call-row]').length > 0", 30)
        await page.js("document.querySelector('[data-testid=call-row]').click(); true")
        await page.wait_for("!!document.querySelector('[data-testid=call-summary]')", 20)
    await asyncio.sleep(1)


PAGES = ["today", "playbook", "discover", "contacts", "contact", "calls", "call", "settings"]


async def main() -> None:
    await init_db()
    DIR.mkdir(parents=True, exist_ok=True)
    profile = tempfile.mkdtemp(prefix="bridge-qa-ui-")
    chrome = subprocess.Popen([CHROME, "--headless=new", "--remote-debugging-port=9361", f"--user-data-dir={profile}",
                               "--window-size=1440,900", "--no-first-run", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    o, report, failed = None, [], []

    def check(label, expected, actual, ok):
        if not EXPLORE:
            log_case(CARD, label, expected, actual, ok)
        print(("  ✅ " if ok else "  ❌ ") + label + ": " + str(actual)[:600])
        report.append(f"- {'✅' if ok else '❌'} **{label}**: {actual}")
        if not ok:
            failed.append(label)

    try:
        for _ in range(60):
            try:
                targets = json.load(urllib.request.urlopen("http://127.0.0.1:9361/json/list"))
                break
            except OSError:
                time.sleep(0.25)
        async with websockets.connect(next(t["webSocketDebuggerUrl"] for t in targets if t["type"] == "page"), max_size=None) as ws:
            page = Page(ws)
            pump = asyncio.create_task(page.pump())
            for d in ("Page", "Runtime", "Log", "Network"):
                await page.send(f"{d}.enable")
            await page.size(1440)
            await page.go("/")
            await page.js("localStorage.setItem('bridge.tour.done', '1'); localStorage.setItem('bridge.lang', 'en'); true")
            me = await page.js(f"fetch('{BASE}/auth/demo', {{method: 'POST', credentials: 'include'}}).then(r => r.json())")
            o = me["user_id"]
            page.console.clear()  # the landing page's sign-in checks don't count

            print("== 1 sizes")
            console_by_page: dict[str, list] = {}
            for w in WIDTHS:
                await page.size(w)
                problems = {}
                for name in PAGES:
                    n0 = len(page.console)
                    await open_page(page, name)
                    console_by_page.setdefault(name, []).extend(page.console[n0:])
                    over = await page.js(OVERFLOW) or []
                    if over:
                        problems[name] = over
                    await page.shot(DIR / str(w) / f"{name}.png", full=w == 390)
                if w == 390:  # the menu on a phone
                    await page.go("/today", settle=2)
                    has_menu = await page.js("!!document.querySelector('[data-testid=menu-open]')")
                    nav_hidden = await page.js("(() => { const s = document.querySelector('[data-testid=sidebar]'); return !s || s.getBoundingClientRect().width === 0 || getComputedStyle(s).display === 'none'; })()")
                    went = False
                    if has_menu:
                        await page.js("document.querySelector('[data-testid=menu-open]').click(); true")
                        await asyncio.sleep(0.6)
                        await page.shot(DIR / "390" / "menu-open.png")
                        await page.js("document.querySelector('[data-testid=mobile-menu] [data-testid=nav-calls]').click(); true")
                        went = await page.wait_for("location.pathname === '/calls'", 8)
                        closed = await page.wait_for("!document.querySelector('[data-testid=mobile-menu]')", 5)
                        print(f"    menu: navigated {went}, closed {closed}")
                        went = went and closed
                    check("390 wide: the menu", "the sidebar folds into a menu button; it opens, navigates and closes",
                          f"menu button {has_menu}, sidebar folded {nav_hidden}, navigates and closes {went}", has_menu and nav_hidden and went)
                check(f"every page at {w} wide", "nothing sticks out or scrolls sideways", problems or "clean", not problems)

            print("== 2 loading and error states")
            await page.size(1440)
            await page.go("/today", settle=3)
            await page.send("Network.emulateNetworkConditions", offline=False, latency=2500, downloadThroughput=-1, uploadThroughput=-1)
            spin = {}
            for name in ["playbook", "discover", "contacts", "calls", "settings", "today"]:  # moving inside the app
                await page.js(f"document.querySelector('[data-testid=nav-{name}]').click(); true")
                await asyncio.sleep(0.8)
                spin[name] = await page.js("!!document.querySelector('.animate-spin')") or bool(await page.js(
                    "/(Loading|loading|加载)/.test(document.querySelector('main').innerText)"))
                if name == "today":
                    await page.shot(DIR / "states" / "loading-today.png")
                await asyncio.sleep(3.5)
            await page.send("Network.emulateNetworkConditions", offline=False, latency=0, downloadThroughput=-1, uploadThroughput=-1)
            check("loading (2.5 s network delay, moving between pages)", "a spinner while waiting on every page", spin, all(spin.values()))
            n0 = len(page.console)
            features = ["*/api/today*", "*/api/playbook*", "*/api/discover*", "*/api/outreach*", "*/api/calls*", "*/api/profile*", "*/api/demo*"]
            await page.send("Network.setBlockedURLs", urls=features)  # the features down, sign-in still answering
            errs = {}
            for name, path in [("today", "/today"), ("playbook", "/playbook"), ("discover", "/discover"), ("contacts", "/contacts"),
                               ("calls", "/calls"), ("settings", "/settings")]:
                await page.go(path, settle=7)
                text = (await page.js("document.querySelector('main') ? document.querySelector('main').innerText + ' ' + [...document.querySelectorAll('[data-sonner-toast]')].map(e => e.innerText).join(' ') : document.body.innerText") or "")[:3000]
                spinning = await page.js("!!document.querySelector('main .animate-spin')")
                said = any(k in text for k in ("Can't reach", "can't reach", "couldn't", "Couldn't", "Something went wrong", "server", "try again", "Try again"))
                errs[name] = "clear message" if said and not spinning else ("endless spinner" if spinning else f"no message: {text[:100]!r}")
                await page.shot(DIR / "states" / f"api-down-{name}.png")
            await page.send("Network.setBlockedURLs", urls=["*localhost:8010/api/*"])  # the whole server down
            await page.go("/today", settle=6)
            down = await page.js("!!document.querySelector('[data-testid=server-down]')")
            on_landing = await page.js("location.pathname === '/'")
            await page.shot(DIR / "states" / "server-down.png")
            await page.send("Network.setBlockedURLs", urls=[])
            await page.js("document.querySelector('[data-testid=server-retry]') && document.querySelector('[data-testid=server-retry]').click(); true")
            back = await page.wait_for("!!document.querySelector('[data-testid=page-today]')", 15)
            blocked_console = page.console[n0:]
            del page.console[n0:]  # blocked requests are expected to log failures
            check("features down (API blocked, sign-in up): every page", "a clear error, no blank page or endless spinner", errs,
                  all(v == "clear message" for v in errs.values()))
            check("the whole server down", "a 'can't reach the server' screen with Try again (not the sign-in page); Try again recovers",
                  f"server-down screen {down}, sent to sign-in {on_landing}, recovered {back}", down and not on_landing and back)

            print("== 3 keyboard")
            await page.go("/playbook", settle=4)
            await page.js("document.activeElement && document.activeElement.blur(); document.body.focus(); true")
            order = []
            for _ in range(14):
                await page.key("Tab", vk=9)
                order.append(await page.js("(() => { const e = document.activeElement; const r = e.getBoundingClientRect(); const st = getComputedStyle(e);"
                                           " return {t: (e.dataset.testid || e.innerText || e.getAttribute('aria-label') || e.tagName).slice(0, 24), y: Math.round(r.top), x: Math.round(r.left),"
                                           " ring: st.outlineStyle !== 'none' && st.outlineWidth !== '0px' || /rgb/.test(st.boxShadow)}; })()"))
            no_ring = [x["t"] for x in order if x and not x["ring"]]
            check("Tab through the Playbook page", "a sensible order (sidebar, then the page top to bottom) and a visible focus ring on each",
                  f"{[x['t'] for x in order if x]}; without a visible ring: {no_ring or 'none'}", not no_ring)
            await page.js("document.querySelector('[data-testid=open-brief]').focus(); true")
            await page.key("Enter", vk=13)
            opened = await page.wait_for("!!document.querySelector('[data-testid=brief-dialog]')", 5)
            inside = []
            for _ in range(8):
                await page.key("Tab", vk=9)
                inside.append(await page.js("!!document.activeElement.closest('[data-testid=brief-dialog]')"))
            await page.key("Escape", vk=27)
            await asyncio.sleep(0.5)
            closed = await page.js("!document.querySelector('[data-testid=brief-dialog]')")
            back = await page.js("document.activeElement?.dataset?.testid")
            check("a dialog by keyboard (Brief me)", "Enter opens it, Tab stays inside, Escape closes it, focus returns to the button",
                  f"opened {opened}, focus stayed inside {all(inside)}, closed {closed}, focus back on {back}",
                  opened and all(inside) and closed and back == "open-brief")

            print("== 4 labels and contrast")
            unlabeled, low = {}, {}
            for name in PAGES:
                await open_page(page, name)
                u = await page.js(LABELS) or []
                c = await page.js(CONTRAST) or []
                if u:
                    unlabeled[name] = u
                if c:
                    low[name] = c
            check("every button, link and field has a name", "none without one", unlabeled or "all named", not unlabeled)
            check("badge contrast (WCAG AA 4.5:1 for small text)", "none below", low or "all pass", not low)

            print("== 5 console")
            noisy = {k: list(dict.fromkeys(f"{a}: {b}" for a, b in v))[:6] for k, v in console_by_page.items() if v}
            noisy_all = page.console[:]
            check("console while signed in (every page, every width, keyboard, labels)", "zero errors or warnings",
                  noisy or (list(dict.fromkeys(f"{a}: {b}" for a, b in noisy_all))[:8] or "none"), not noisy and not noisy_all)
            report.append(f"\n(API-blocked runs logged {len(blocked_console)} expected network errors; not counted.)")
            pump.cancel()
        (DIR / "report.md").write_text("# UI sweep (card 7.31)\n\n" + "\n".join(report) + "\n", encoding="utf-8")
        if EXPLORE:
            return
        bug = None if not failed else new_bug("P2", "UI sweep problems", "qa_ui.py", "all checks pass", ", ".join(failed), CARD)
        log_case(CARD, "UI sweep overall (screenshots docs/qa/out/ui/)", "all pass", failed or "all passed", not failed, bug)
    finally:
        chrome.terminate()
        chrome.wait(10)
        shutil.rmtree(profile, ignore_errors=True)
        if o:
            await db().execute("DELETE FROM users WHERE user_id = $1", o)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
