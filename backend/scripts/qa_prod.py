"""QA card 7.35: the production stack (docker-compose.prod.yml) through Caddy in headless Chrome.
Run from backend/ with the stack up:  .venv/bin/python -m scripts.qa_prod [https://bridge.localhost:8443] [--after-restart]

  1. first load (landing page) size; Try demo → Today on throttled networks: "Slow 3G" speed (400 kbps) with 300 ms
     latency (a judge in China reaching a Singapore server; target under 10 s), and Chrome's full Slow 3G (2 s latency)
  2. every page, a contact panel, a call's summary, a rehearsal (UI), a browser call (fake microphone, UI), through
     HTTPS: no CSP violation, no console error, and no request to any other domain
  3. --after-restart: the visitor from before the restart is still signed in with their data; /api/health loops alive
Results: docs/qa/log.md; screenshots docs/qa/out/prod/
"""
import asyncio
import base64
import json
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

import websockets

from scripts.qa_common import OUT, log_case, new_bug

CARD = "7.35"
BASE = next((a for a in sys.argv[1:] if a.startswith("https://")), "https://bridge.localhost:8443").rstrip("/")
HOST = urlsplit(BASE).hostname
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
SHOTS = OUT / "prod"
STATE = OUT / "prod" / "visitor.json"
failed: list[str] = []


def check(label, expected, actual, ok):
    log_case(CARD, label, expected, actual, ok)
    if not ok:
        failed.append(label)


class Page:
    def __init__(self, ws):
        self.ws, self.n, self.pending = ws, 0, {}
        self.console, self.hosts, self.bytes = [], set(), 0

    async def pump(self):
        async for raw in self.ws:
            m = json.loads(raw)
            if "id" in m:
                fut = self.pending.pop(m["id"], None)
                if fut:
                    fut.set_result(m)
                continue
            p = m.get("params", {})
            meth = m.get("method")
            if meth == "Runtime.consoleAPICalled" and p.get("type") in ("error", "warning"):
                self.console.append(" ".join(str(a.get("value", a.get("description", ""))) for a in p.get("args", []))[:240])
            elif meth == "Log.entryAdded" and p["entry"]["level"] in ("error", "warning"):
                self.console.append(f"{p['entry'].get('source')}: {p['entry'].get('text', '')[:240]}")
            elif meth == "Runtime.exceptionThrown":
                self.console.append("exception: " + p["exceptionDetails"].get("exception", {}).get("description", "")[:200])
            elif meth == "Network.requestWillBeSent":
                u = urlsplit(p["request"]["url"])
                if u.scheme in ("http", "https", "ws", "wss"):
                    self.hosts.add(u.hostname)
            elif meth == "Network.webSocketCreated":
                self.hosts.add(urlsplit(p["url"]).hostname)
            elif meth == "Network.loadingFinished":
                self.bytes += int(p.get("encodedDataLength", 0))

    async def send(self, method, **params):
        self.n += 1
        fut = asyncio.get_running_loop().create_future()
        self.pending[self.n] = fut
        await self.ws.send(json.dumps({"id": self.n, "method": method, "params": params}))
        m = await asyncio.wait_for(fut, 180)
        return m.get("result", {})

    async def js(self, expr):
        r = await self.send("Runtime.evaluate", expression=expr, awaitPromise=True, returnByValue=True)
        return None if r.get("exceptionDetails") else r.get("result", {}).get("value")

    async def wait_for(self, expr, timeout=30, step=0.2):
        t0 = time.monotonic()
        while time.monotonic() - t0 < timeout:
            if await self.js(expr):
                return time.monotonic() - t0
            await asyncio.sleep(step)
        return None

    async def go(self, path, settle=2.5):
        await self.send("Page.navigate", url=BASE + path)
        await self.wait_for("document.readyState === 'complete'", 60)
        await asyncio.sleep(settle)

    async def shot(self, name):
        SHOTS.mkdir(parents=True, exist_ok=True)
        r = await self.send("Page.captureScreenshot", format="png")
        (SHOTS / f"{name}.png").write_bytes(base64.b64decode(r["data"]))


async def browser(port: int):
    d = tempfile.mkdtemp(prefix="bridge-qa-prod-")
    proc = subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port={port}", f"--user-data-dir={d}",
                             "--ignore-certificate-errors", "--window-size=1440,900", "--no-first-run",
                             "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", "--autoplay-policy=no-user-gesture-required",
                             "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        try:
            targets = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list"))
            break
        except OSError:
            time.sleep(0.25)
    ws = await websockets.connect(next(t["webSocketDebuggerUrl"] for t in targets if t["type"] == "page"), max_size=None)
    page = Page(ws)
    page.task = asyncio.create_task(page.pump())
    for dom in ("Page", "Runtime", "Log", "Network"):
        await page.send(f"{dom}.enable")
    await page.send("Network.setCacheDisabled", cacheDisabled=True)
    return proc, d, ws, page


async def close(proc, d, ws, page):
    page.task.cancel()
    await ws.close()
    proc.terminate()
    proc.wait(10)
    shutil.rmtree(d, ignore_errors=True)


async def try_demo_timed(page: Page, label: str, latency: int, kbps: int) -> float:
    await page.go("/", settle=1)
    await page.js("localStorage.setItem('bridge.tour.done', '1'); localStorage.setItem('bridge.lang', 'zh'); true")
    await page.send("Network.emulateNetworkConditions", offline=False, latency=latency,
                    downloadThroughput=kbps * 1000 / 8, uploadThroughput=kbps * 1000 / 8)
    t0 = time.monotonic()  # the landing page over the slow network (cache off: everything downloads again)
    await page.send("Page.navigate", url=BASE + "/")
    await page.wait_for("!!document.querySelector('[data-testid=try-demo-button]')", 180, 0.1)
    landed = time.monotonic() - t0
    await page.js("document.querySelector('[data-testid=try-demo-button]').click(); true")
    t1 = time.monotonic()
    ok = await page.wait_for("location.pathname === '/today' && !!document.querySelector('[data-testid=briefing] li')", 120)
    took = time.monotonic() - t1
    await page.send("Network.emulateNetworkConditions", offline=False, latency=0, downloadThroughput=-1, uploadThroughput=-1)
    await page.shot(f"today-{label.split()[0].lower()}")
    print(f"   {label}: landing {landed:.1f} s, Try demo → Today {took:.1f} s ({'ok' if ok is not None else 'not reached'})")
    return landed, (took if ok is not None else 999)


async def main() -> None:
    after = "--after-restart" in sys.argv
    proc, d, ws, page = await browser(9381)
    try:
        if after:
            visitor = json.loads(STATE.read_text())
            await page.send("Network.setCookie", name="session_token", value=visitor["cookie"], domain=HOST, path="/", secure=True, httpOnly=True)
            await page.go("/today", settle=4)
            me = await page.js("fetch('/api/auth/me').then(r => r.json())")
            n = await page.js("fetch('/api/playbook/graph').then(r => r.json()).then(g => g.nodes.length)")
            health = await page.js("fetch('/api/health').then(r => r.json())")
            check("after restarting the stack", "the same visitor still signed in, nothing lost (calls can still add lessons after the count); every background loop running",
                  f"user {me and me.get('user_id')} (was {visitor['user_id']}); playbook nodes {n} (was {visitor['nodes']}); health {health}",
                  bool(me) and me.get("user_id") == visitor["user_id"] and n >= visitor["nodes"] and health and all(health.get("loops", {}).values()))
            return

        print("== 1 first load and Try demo on slow networks")
        page.bytes = 0
        await page.go("/", settle=3)
        first = page.bytes
        check("first load (the landing page: HTML, JS, CSS, fonts, images)", "under 1.5 MB", f"{first / 1024:.0f} KB", first < 1.5 * 1024 * 1024)
        l1, t1 = await try_demo_timed(page, "Slow 3G speed + 300 ms latency", 300, 400)
        l2, t2 = await try_demo_timed(page, "Chrome Slow 3G (2 s latency)", 2000, 400)
        check("Try demo → Today (中文) on a slow line from China", "under 10 s at Slow 3G speed with 300 ms latency",
              f"Slow 3G speed + 300 ms: landing page usable after {l1:.1f} s, Try demo → Today {t1:.1f} s; full Slow 3G (2 s latency): landing {l2:.1f} s, Try demo → Today {t2:.1f} s",
              t1 < 10)

        if "--speed-only" in sys.argv:
            return
        print("== 2 every page, a rehearsal, a browser call")
        page.console.clear()
        await page.js("localStorage.setItem('bridge.lang', 'en'); true")
        for path in ["/today", "/playbook", "/discover", "/contacts", "/calls", "/settings"]:
            await page.go(path, settle=4)
            await page.shot(path.strip("/"))
        graph = await page.js("fetch('/api/playbook/graph').then(r => r.json())")
        contact = next(n for n in graph["nodes"] if n["kind"] == "contact")
        await page.go(f"/contacts?open={contact['id']}&call=rehearsal", settle=2)
        started = await page.wait_for("!!document.querySelector('[data-testid=live-call]')", 30)
        ended = await page.wait_for("/(ended|结束|Summary|summary)/.test((document.querySelector('[data-testid=live-call]') || {}).innerText || '')", 300, 2)
        await page.shot("rehearsal")
        await page.js("(document.querySelector('[data-testid=call-close]') || {click(){}}).click(); true")
        await asyncio.sleep(2)
        await page.go(f"/contacts?open={contact['id']}&call=browser", settle=2)
        b_started = await page.wait_for("!!document.querySelector('[data-testid=live-call]')", 30)
        heard = await page.wait_for("/Bridge/.test(document.querySelector('[data-testid=live-call]').innerText) && document.querySelectorAll('[data-testid=live-call] [data-testid^=line-], [data-testid=live-call] p').length > 2", 60, 1)
        await asyncio.sleep(8)
        await page.shot("browser-call")
        await page.js("(document.querySelector('[data-testid=call-end]') || {click(){}}).click(); true")
        await asyncio.sleep(6)
        calls = await page.js("fetch('/api/calls').then(r => r.json()).then(d => d.calls.slice(0, 2).map(c => [c.channel, c.status]))")
        await page.go("/calls", settle=4)
        csp = [c for c in page.console if "Content Security Policy" in c or "Refused to" in c]
        errors = [c for c in page.console if c not in csp]
        check("every page, a rehearsal and a browser call through Caddy (HTTPS)", "both calls run; no CSP violation; no console error",
              f"rehearsal started {started is not None}, ended {ended is not None}; browser call started {b_started is not None}, agent heard {heard is not None}; "
              f"calls {calls}; CSP violations {csp or 0}; console {errors[:5] or 0}",
              started is not None and ended is not None and b_started is not None and heard is not None and not csp and not errors)
        others = sorted(h for h in page.hosts if h and h != HOST)
        check("requests to other domains (network log of everything above)", "none: only the app's own host", others or f"only {HOST}", not others)

        me = await page.js("fetch('/api/auth/me').then(r => r.json())")
        graph = await page.js("fetch('/api/playbook/graph').then(r => r.json())")  # counted after the calls
        cookie = next(c["value"] for c in (await page.send("Network.getCookies", urls=[BASE]))["cookies"] if c["name"] == "session_token")
        STATE.write_text(json.dumps({"user_id": me["user_id"], "cookie": cookie, "nodes": len(graph["nodes"])}))
    finally:
        await close(proc, d, ws, page)
    if not after:
        print("saved the visitor for --after-restart")
    if failed:
        new_bug("P1", "Production stack problems", "qa_prod.py", "every check passes", ", ".join(failed), CARD)


if __name__ == "__main__":
    asyncio.run(main())
