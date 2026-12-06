"""QA card 7.5: the judge path, in a fresh headless Chrome, in 中文 and English, timed, with a screenshot per step.
Run from the repo root with the backend venv:
  backend/.venv/bin/python scripts/qa_judge_path.py [APP_URL]       (default http://localhost:3001)
Writes docs/qa/out/judge-path/<lang>/NN-<step>.png and prints the timings:
  - landing page loaded
  - Try demo pressed -> Today with the learning moment visible (the "30-second path", machine time)
  - each of the 4 tour steps (Next), checking the step's title and that its page is on screen
"""
import asyncio
import json
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import websockets

sys.path.insert(0, str(Path(__file__).resolve().parent))
from submission_shots import CHROME, Page  # noqa: E402

import submission_shots  # noqa: E402

APP = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:3001").rstrip("/")
submission_shots.APP = APP
OUT = Path(__file__).resolve().parent.parent / "docs/qa/out/judge-path"
PORT = 9334
W, H = 1440, 900
TOUR = {
    "zh": ["每日简报", "学到了，也用上了", "每位买家一条完整记录", "看它打电话"],
    "en": ["Your morning briefing", "It learned, then used it", "One thread per buyer", "Watch it call"],
}
STEP_PAGE = ["/today", "/playbook", "/contacts", "/contacts"]


async def walk(page: Page, lang: str) -> dict:
    out = OUT / lang
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    submission_shots.OUT = out  # Page.shot() saves into submission_shots.OUT
    page_shot = page.shot
    res = {"lang": lang, "steps": []}
    await page.send("Network.clearBrowserCookies")
    await page.go("/", settle=0.2)
    await page.js(f"localStorage.clear(); localStorage.setItem('bridge.lang', '{lang}'); true")
    t0 = time.monotonic()
    await page.go("/", settle=0)
    await page.wait_for("!!document.querySelector('[data-testid=try-demo-button]')")
    res["landing_s"] = round(time.monotonic() - t0, 2)
    await page_shot("01-landing")
    t1 = time.monotonic()
    await page.js("document.querySelector('[data-testid=try-demo-button]').click(); true")
    await page.wait_for("location.pathname === '/today' && !!document.querySelector('[data-testid=learning-moment]')", 30)
    res["try_demo_to_learning_moment_s"] = round(time.monotonic() - t1, 2)
    res["landing_to_learning_moment_s"] = round(time.monotonic() - t0, 2)
    await page.wait_for("!!document.querySelector('[data-testid=tour-card]')", 10)
    await asyncio.sleep(0.8)
    for i, title in enumerate(TOUR[lang]):
        await page.wait_for(f"(document.querySelector('[data-testid=tour-card]')?.innerText || '').includes({json.dumps(title)})", 15)
        await asyncio.sleep(1.2 if i else 0.3)
        path = await page.js("location.pathname")
        await page_shot(f"{i + 2:02}-tour-{i + 1}")
        res["steps"].append({"step": i + 1, "title": title, "path": path, "ok": path == STEP_PAGE[i]})
        await page.js("document.querySelector('[data-testid=tour-next]').click(); true")
    await asyncio.sleep(1)
    res["tour_closed"] = await page.js("!document.querySelector('[data-testid=tour-card]')")
    for i, p in enumerate(["/today", "/playbook", "/discover", "/contacts", "/calls", "/settings"]):
        await page.go(p, settle=2.5 if p != "/playbook" else 5)
        await page_shot(f"{i + 6:02}-page{p.replace('/', '-')}")
    res["console_errors"] = await page.js("window.__qaErrors || []")
    return res


async def main() -> None:
    profile = tempfile.mkdtemp(prefix="bridge-judge-")
    chrome = subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port={PORT}", f"--user-data-dir={profile}",
                               f"--window-size={W},{H}", "--hide-scrollbars", "--no-first-run", "about:blank"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    results = []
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
            await page.send("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=1, mobile=False)
            for lang in ("zh", "en"):
                r = await walk(page, lang)
                results.append(r)
                print(json.dumps(r, ensure_ascii=False))
            pump.cancel()
    finally:
        chrome.terminate()
        chrome.wait(10)
        shutil.rmtree(profile, ignore_errors=True)
    (OUT / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    asyncio.run(main())
