"""Landing page screenshots (both languages) for the Booked-style landing; based on the document screenshots script, taken in headless Chrome over the DevTools protocol.
Run from the repo root with the backend's venv:  backend/.venv/bin/python scripts/submission_shots.py [APP_URL] [API_URL]
  defaults: http://localhost:3001 and http://localhost:8010/api (on the live site both are https://DOMAIN)
Makes docs/submission/screenshots/{today-zh,learning-moment,playbook,live-call,calls}.png from a fresh Try-demo visit.
One practice call (rehearsal) with an AI buyer is started for the live-call shot.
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

import websockets

APP = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:3001").rstrip("/")
API = (sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8010/api").rstrip("/")
OUT = Path(__file__).resolve().parent.parent / "frontend/public/landing"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
PORT = 9333
W, H, SCALE = 1440, 900, 1


class Page:
    def __init__(self, ws):
        self.ws, self.n, self.pending = ws, 0, {}

    async def pump(self):
        async for raw in self.ws:
            msg = json.loads(raw)
            fut = self.pending.pop(msg.get("id"), None)
            if fut:
                fut.set_result(msg)

    async def send(self, method, **params):
        self.n += 1
        fut = asyncio.get_running_loop().create_future()
        self.pending[self.n] = fut
        await self.ws.send(json.dumps({"id": self.n, "method": method, "params": params}))
        msg = await asyncio.wait_for(fut, 120)
        if "error" in msg:
            raise RuntimeError(f"{method}: {msg['error']}")
        return msg.get("result", {})

    async def js(self, expr):
        r = await self.send("Runtime.evaluate", expression=expr, awaitPromise=True, returnByValue=True)
        if r.get("exceptionDetails"):
            raise RuntimeError(f"JS failed: {expr[:80]}… {r['exceptionDetails'].get('exception', {}).get('description', '')[:300]}")
        return r["result"].get("value")

    async def wait_for(self, expr, timeout=30):
        t0 = time.monotonic()
        while time.monotonic() - t0 < timeout:
            if await self.js(expr):
                return
            await asyncio.sleep(0.5)
        raise TimeoutError(expr)

    async def go(self, path, settle=2.5):
        await self.send("Page.navigate", url=APP + path)
        await self.wait_for("document.readyState === 'complete'")
        await asyncio.sleep(settle)

    async def shot(self, name, selector=None, pad=16):
        clip = None
        if selector:
            await self.js(f"document.querySelector('{selector}').scrollIntoView({{block: 'center'}})")
            await asyncio.sleep(0.6)
            r = await self.js(f"(() => {{ const b = document.querySelector('{selector}').getBoundingClientRect();"
                              f" return [b.x + scrollX, b.y + scrollY, b.width, b.height]; }})()")
            clip = {"x": max(0, r[0] - pad), "y": max(0, r[1] - pad), "width": r[2] + 2 * pad, "height": r[3] + 2 * pad, "scale": 1}
        res = await self.send("Page.captureScreenshot", format="jpeg", quality=82, **({"clip": clip} if clip else {}))
        path = OUT / f"{name}.jpg"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(base64.b64decode(res["data"]))
        print(f"  {path.name}: {path.stat().st_size // 1024} KB")



async def visit(page, lang):
    print(f"== {lang}")
    await page.send("Network.clearBrowserCookies")
    await page.go("/")
    await page.js(f"localStorage.clear(); localStorage.setItem('bridge.tour.done', '1'); localStorage.setItem('bridge.lang', '{lang}'); true")
    await page.go("/")
    await page.js("document.querySelector('[data-testid=try-demo-button]').click(); true")
    await page.wait_for("location.pathname === '/today'")
    await page.wait_for("!!document.querySelector('[data-testid=learning-moments]')")
    await asyncio.sleep(2)
    await page.shot(f"{lang}/today")
    api = lambda p: page.js(f"fetch('{API}{p}', {{credentials: 'include'}}).then(r => r.json())")
    hist = await api("/discover")
    items = hist if isinstance(hist, list) else next((v for v in hist.values() if isinstance(v, list)), [])
    jp = next((h for h in items if "Japan" in (h.get("goal") or "") or "日本" in (h.get("goal") or "")), items[0] if items else None)
    if jp:
        await page.go(f"/discover?id={jp['id']}", settle=4)
        await page.shot(f"{lang}/discover")
    graph = await api("/playbook/graph")
    saltoki = next(n for n in graph["nodes"] if n["kind"] == "contact" and "Saltoki" in n["title"])
    await page.go(f"/contacts?open={saltoki['id']}", settle=3)
    await page.shot(f"{lang}/thread")
    await page.go("/playbook", settle=8)
    await page.shot(f"{lang}/playbook")
    kasai = next(n for n in graph["nodes"] if n["kind"] == "contact" and "葛西" in n["title"])
    await page.go(f"/contacts?open={kasai['id']}&call=rehearsal", settle=1)
    await page.wait_for("!!document.querySelector('[data-testid=live-call]')", 30)
    await asyncio.sleep(40)
    await page.shot(f"{lang}/call")
    t0 = time.monotonic()
    while time.monotonic() - t0 < 240:
        calls = (await api("/calls"))["calls"]
        newest = max(calls, key=lambda c: c["created_at"])
        if newest.get("processed_at") or newest["status"] == "failed":
            break
        await asyncio.sleep(5)
    await asyncio.sleep(3)
    await page.js("(() => { const el = [...document.querySelectorAll('[data-testid=live-call] *')].find(e => /Lessons it applied|用上的经验|它用上了/.test(e.textContent) && e.children.length < 3); if (el) el.scrollIntoView({block: 'start'}); return true; })()")
    await asyncio.sleep(1)
    await page.shot(f"{lang}/after")


async def main():
    OUT.mkdir(parents=True, exist_ok=True)
    profile = tempfile.mkdtemp(prefix="txtit-landing-shots-")
    chrome = subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port={PORT}", f"--user-data-dir={profile}",
                               f"--window-size={W},{H}", "--hide-scrollbars", "--no-first-run", "--mute-audio",
                               "--use-fake-ui-for-media-stream", "about:blank"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(40):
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
            await page.send("Network.enable")
            await page.send("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=SCALE, mobile=False)
            for lang in (sys.argv[3:] or ["en", "zh"]):
                await visit(page, lang)
            pump.cancel()
    finally:
        chrome.terminate()
        chrome.wait(10)
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    asyncio.run(main())
