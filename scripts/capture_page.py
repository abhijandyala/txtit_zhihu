"""Capture a web page for design work: rendered HTML, all CSS rules, section boxes, and screenshots at every scroll
position in short bursts (to catch animations). Used to copy the Booked landing layout precisely.
  backend/.venv/bin/python scripts/capture_page.py URL OUT_DIR [--width 1440] [--height 900] [--lang en|zh]
"""
import argparse
import asyncio
import base64
import json
import shutil
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

import websockets

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


class Page:
    def __init__(self, ws):
        self.ws, self.n, self.pending = ws, 0, {}

    async def pump(self):
        async for raw in self.ws:
            m = json.loads(raw)
            if "id" in m and m["id"] in self.pending:
                self.pending.pop(m["id"]).set_result(m)

    async def send(self, method, **params):
        self.n += 1
        fut = asyncio.get_running_loop().create_future()
        self.pending[self.n] = fut
        await self.ws.send(json.dumps({"id": self.n, "method": method, "params": params}))
        return (await asyncio.wait_for(fut, 120)).get("result", {})

    async def js(self, expr):
        r = await self.send("Runtime.evaluate", expression=expr, awaitPromise=True, returnByValue=True)
        return r.get("result", {}).get("value")

    async def shot(self, path):
        r = await self.send("Page.captureScreenshot", format="jpeg", quality=85)
        Path(path).write_bytes(base64.b64decode(r["data"]))


SECTIONS_JS = """(() => [...document.querySelectorAll('section, header, footer, nav, main > div')].map((el, i) => {
  const b = el.getBoundingClientRect(), cs = getComputedStyle(el);
  return {i, tag: el.tagName, id: el.id, cls: (el.className && el.className.baseVal === undefined ? el.className : '').slice(0, 300),
          top: Math.round(b.top + scrollY), height: Math.round(b.height), width: Math.round(b.width), bg: cs.backgroundColor,
          padding: cs.padding, text: el.innerText.slice(0, 120).replace(/\\n/g, ' | ')};
}))()"""

TYPE_JS = """(() => [...document.querySelectorAll('h1,h2,h3,p,a,button,span,li,small')].filter(e => e.children.length === 0 && e.innerText.trim())
  .slice(0, 400).map(e => { const cs = getComputedStyle(e), b = e.getBoundingClientRect();
  return {tag: e.tagName, text: e.innerText.trim().slice(0, 60), top: Math.round(b.top + scrollY), left: Math.round(b.left), w: Math.round(b.width),
          size: cs.fontSize, weight: cs.fontWeight, lh: cs.lineHeight, ls: cs.letterSpacing, color: cs.color, family: cs.fontFamily.slice(0, 40),
          transform: cs.textTransform}; }))()"""


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("out")
    ap.add_argument("--width", type=int, default=1440)
    ap.add_argument("--height", type=int, default=900)
    ap.add_argument("--lang", default="")
    ap.add_argument("--bursts", type=int, default=3)
    a = ap.parse_args()
    out = Path(a.out)
    (out / "shots").mkdir(parents=True, exist_ok=True)
    profile = tempfile.mkdtemp(prefix="capture-")
    port = 9444
    chrome = subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port={port}", f"--user-data-dir={profile}",
                               f"--window-size={a.width},{a.height}", "--hide-scrollbars", "--no-first-run", "--mute-audio", "about:blank"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(40):
            try:
                targets = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list"))
                break
            except OSError:
                time.sleep(0.25)
        async with websockets.connect(next(t["webSocketDebuggerUrl"] for t in targets if t["type"] == "page"), max_size=None) as ws:
            p = Page(ws)
            pump = asyncio.create_task(p.pump())
            await p.send("Page.enable")
            await p.send("Emulation.setDeviceMetricsOverride", width=a.width, height=a.height, deviceScaleFactor=1, mobile=False)
            await p.send("Page.navigate", url=a.url)
            await asyncio.sleep(3)
            if a.lang:
                await p.js(f"localStorage.setItem('bridge.lang', '{a.lang}'); location.reload(); true")
                await asyncio.sleep(3)
            await p.js("document.documentElement.style.scrollBehavior = 'auto'; true")
            (out / "page.html").write_text(await p.js("document.documentElement.outerHTML"))
            css = await p.js("[...document.styleSheets].map(s => { try { return [...s.cssRules].map(r => r.cssText).join('\\n'); } catch (e) { return '/* ' + s.href + ' */'; } }).join('\\n')")
            (out / "page.css").write_text(css or "")
            (out / "sections.json").write_text(json.dumps(await p.js(SECTIONS_JS), indent=1, ensure_ascii=False))
            (out / "type.json").write_text(json.dumps(await p.js(TYPE_JS), indent=1, ensure_ascii=False))
            height = await p.js("document.documentElement.scrollHeight")
            step = int(a.height * 0.8)
            n = 0
            for y in range(0, height, step):
                await p.js(f"window.scrollTo(0, {y}); true")
                for k in range(a.bursts):
                    await asyncio.sleep(0.7)
                    await p.shot(out / "shots" / f"y{y:05d}_{k}.jpg")
                    n += 1
            print(f"{a.url}: {height}px tall, {n} screenshots, html {len((out / 'page.html').read_text()) // 1024} KB, css {len(css or '') // 1024} KB")
            pump.cancel()
    finally:
        chrome.terminate()
        chrome.wait(10)
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    asyncio.run(main())
