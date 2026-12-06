"""QA card 7.26: learning moments, the "it learned" story. Needs the QA backend and the frontend dev server on :3001;
drives an isolated headless Chrome (your own browser is not touched).
  source scripts/qa_env.sh && cd backend && .venv/bin/python -m scripts.qa_moments

A fresh Try-demo visitor (the demo story) is opened in Chrome, in 中文.
  1. every moment (Today and Playbook): a real lesson, a real teaching conversation, a real later call that applied
     it; the taught quote is the teaching conversation's exact words and the applied quote an exact agent line
  2. in 中文 the lesson, the taught quote and the applied quote are all Chinese on the page
  3. the glow link opens the Playbook with the lesson selected, its timeline open and both nodes glowing
  4. a brand-new rehearsal with a moment's contact: after it is processed, one refresh of Today shows a moment for it
Screenshots: docs/qa/out/moments/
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

import httpx
import websockets
from pydantic import BaseModel

from scripts.qa_common import BASE, OUT, add_cost, log_case, new_bug

import ai  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from playbook.usage import buyer_lines  # noqa: E402

CARD = "7.26"
APP = "http://localhost:3001"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
PORT = 9335
SHOTS = OUT / "moments"
CJK = re.compile(r"[一-鿿]")
ws_norm = lambda s: re.sub(r"\s+", " ", s or "").strip()  # noqa: E731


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
        msg = await asyncio.wait_for(fut, 180)
        if "error" in msg:
            raise RuntimeError(f"{method}: {msg['error']}")
        return msg.get("result", {})

    async def js(self, expr):
        r = await self.send("Runtime.evaluate", expression=expr, awaitPromise=True, returnByValue=True)
        if r.get("exceptionDetails"):
            raise RuntimeError(f"JS failed: {expr[:90]}… {r['exceptionDetails'].get('exception', {}).get('description', '')[:300]}")
        return r["result"].get("value")

    async def wait_for(self, expr, timeout=30):
        t0 = time.monotonic()
        while time.monotonic() - t0 < timeout:
            if await self.js(expr):
                return
            await asyncio.sleep(0.3)
        raise TimeoutError(expr)

    async def go(self, path, settle=1.5):
        await self.send("Page.navigate", url=APP + path)
        await self.wait_for("document.readyState === 'complete'")
        await asyncio.sleep(settle)

    async def shot(self, name):
        res = await self.send("Page.captureScreenshot", format="png")
        (SHOTS / f"{name}.png").write_bytes(base64.b64decode(res["data"]))


class _Shows(BaseModel):
    shows: bool
    reason: str


async def verify(o: str, m: dict) -> list[str]:
    """What's wrong with one moment, from the database."""
    p = []
    lesson = await db().fetchrow("SELECT kind, title FROM nodes WHERE owner_id = $1 AND id = $2", o, m["lesson"]["id"])
    if not lesson or lesson["kind"] != "lesson" or lesson["title"] != m["lesson"]["text"]:
        p.append("lesson not found")
    t = m["taught"]
    if t.get("source") != "zhihu":
        inter = await db().fetchrow("SELECT kind, body, created_at FROM nodes WHERE owner_id = $1 AND id = $2", o, t.get("interaction_id"))
        if not inter or inter["kind"] != "interaction":
            p.append("teaching conversation not found")
        elif not any(ws_norm(t["quote"]).lower() in ws_norm(line).lower() for line in buyer_lines(inter["body"] or "")):
            p.append(f"taught quote is not something the buyer said: {t['quote'][:60]!r}")
        else:
            v = await ai.ask_json("Does the buyer's QUOTE show the moment that taught this sales LESSON (the situation it "
                                  "reacts to)? Greetings or unrelated lines do not.", f"LESSON: {m['lesson']['text']}\nQUOTE: {t['quote']}", _Shows)
            if not v.shows:
                p.append(f"taught quote doesn't show the lesson: {t['quote'][:60]!r} ({v.reason[:80]})")
    a = m["applied"]
    call = await db().fetchrow("SELECT transcript, created_at FROM calls WHERE owner_id = $1 AND id = $2", o, a["call_id"])
    use = await db().fetchval("SELECT applied FROM lesson_uses WHERE owner_id = $1 AND lesson_id = $2 AND ref_id = $3", o, m["lesson"]["id"], a["call_id"])
    if not call:
        p.append("applying call not found")
    else:
        agent = [ws_norm(l["text"]) for l in (call["transcript"] or []) if l.get("who") == "agent"]
        if not any(ws_norm(a["quote"]) in line for line in agent):
            p.append(f"applied quote is not the agent's words: {a['quote'][:60]!r}")
        else:
            v = await ai.ask_json("Do the agent's words in QUOTE show it acting on this sales LESSON (all of it or a clear part of it)?", f"LESSON: {m['lesson']['text']}\nQUOTE: {a['quote']}", _Shows)
            if not v.shows:
                p.append(f"applied quote doesn't show the lesson: {a['quote'][:60]!r} ({v.reason[:80]})")
        if t.get("at") and t["at"] >= a["at"]:
            p.append("applied before it was taught")
    if use is not True:
        p.append("no applied use recorded")
    for label, text in (("lesson", m["lesson"].get("zh")), ("taught quote", t.get("quote_zh")), ("applied quote", a.get("quote_zh"))):
        if not CJK.search(text or ""):
            p.append(f"{label} has no Chinese")
    if not (t.get("quote_en") or t.get("source") == "zhihu") or not a.get("quote_en"):
        p.append("an English quote is missing")
    return p


async def main() -> None:
    await init_db()
    SHOTS.mkdir(parents=True, exist_ok=True)
    failed = []

    def check(label, expected, actual, ok):
        log_case(CARD, label, expected, actual, ok)
        if not ok:
            failed.append(label)

    profile = tempfile.mkdtemp(prefix="bridge-qa-moments-")
    chrome = subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port={PORT}", f"--user-data-dir={profile}",
                               "--window-size=1440,900", "--hide-scrollbars", "--no-first-run", "about:blank"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    o, c = None, None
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
            await page.send("Network.enable")
            await page.send("Emulation.setDeviceMetricsOverride", width=1440, height=900, deviceScaleFactor=1, mobile=False)
            await page.go("/")
            await page.js("localStorage.setItem('bridge.tour.done', '1'); localStorage.setItem('bridge.lang', 'zh'); true")
            me = await page.js(f"fetch('{BASE}/auth/demo', {{method: 'POST', credentials: 'include'}}).then(r => r.json())")
            o = me["user_id"]
            cookie = next(x["value"] for x in (await page.send("Network.getCookies", urls=[BASE]))["cookies"] if x["name"] == "session_token")
            c = httpx.AsyncClient(base_url=BASE, timeout=120, cookies={"session_token": cookie})

            print("== 1-2 every moment, in 中文")
            await page.go("/today", settle=3)
            await page.wait_for("!!document.querySelector('[data-testid=learning-moment]')", 40)
            await page.shot("today-zh")
            today = (await c.get("/today")).json()
            ms = today.get("moments") or []
            more = (await c.get("/playbook/moments", params={"limit": 10})).json()["moments"]
            cards = await page.js("[...document.querySelectorAll('[data-testid=learning-moment]')].map(e => ({text: e.innerText,"
                                  " taught: (e.querySelector('[data-testid=moment-taught-quote]') || {}).innerText || '',"
                                  " applied: (e.querySelector('[data-testid=moment-applied-quote]') || {}).innerText || ''}))")
            all_ok = True
            for i, m in enumerate(more):
                probs = await verify(o, m)
                all_ok &= not probs
                log_case(CARD, f"moment {i + 1}: {m['lesson']['text'][:70]}", "real lesson, teaching conversation and applying call; exact quotes; Chinese + English",
                         f"taught {m['taught'].get('company') or m['taught'].get('source')} {m['taught']['quote'][:90]!r} → applied "
                         f"{m['applied'].get('company')} {m['applied']['quote'][:90]!r}" + (f"; PROBLEMS {probs}" if probs else ""), not probs)
            if not all_ok or not more:
                failed.append("moment data")
            shown_ok = len(cards) == len(ms) and all(
                ws_norm(m["lesson"]["zh"]) in ws_norm(card["text"]) and ws_norm(m["taught"]["quote_zh"]) in ws_norm(card["taught"])
                and ws_norm(m["applied"]["quote_zh"]) in ws_norm(card["applied"]) for m, card in zip(ms, cards))
            check("Today in 中文: lesson, taught quote and applied quote", "all three in Chinese on every moment card",
                  [f"{card['taught'][:40]!r} → {card['applied'][:40]!r}" for card in cards], shown_ok and len(cards) > 0)

            print("== 3 glow and story")
            first = ms[0]
            await page.js("document.querySelector('[data-testid=moment-glow]').click(); true")
            await page.wait_for("location.pathname === '/playbook'", 10)
            await page.wait_for("!!document.querySelector('[data-testid=lesson-timeline]')", 20)
            await asyncio.sleep(1)
            title = await page.js("document.querySelector('[data-testid=node-panel] h2').innerText")
            glowing = await page.js("(window.__playbookGraph || {}).highlight || []")
            tl = await page.js("[...document.querySelectorAll('[data-testid^=tl-]')].map(e => e.dataset.testid.slice(3))")
            await page.shot("glow-story")
            want = {first["lesson"]["id"], first["taught"].get("interaction_id")} - {None}
            check("the moment's link: glow + story", "Playbook opens on the lesson (Chinese title), its timeline shows taught → used, the lesson and its conversation glow",
                  f"panel {title!r}; timeline {tl}; glowing {len(set(glowing) & want)}/{len(want)}",
                  title.strip() == first["lesson"]["zh"].strip() and "taught" in tl and "used" in tl and want <= set(glowing))
            compact = await page.js("(document.querySelector('[data-testid=playbook-moment] [data-testid=learning-moments]') || {}).innerText || ''")
            check("the Playbook's moment line (中文)", "the newest moment's lesson in Chinese", compact[:120],
                  ws_norm(more[0]["lesson"]["zh"])[:20] in ws_norm(compact))

            print("== 4 a fresh rehearsal")
            contact = first["applied"]["contact_id"]
            tries, new, now_ms, applied, d, on_page, probs = 0, [], [], [], {}, False, ["no moment"]
            while tries < 3 and not new:  # a rehearsal doesn't always apply a lesson; try up to 3
                tries += 1
                r = await c.post("/calls/rehearse", json={"contact_id": contact})
                r.raise_for_status()
                call_id = r.json()["id"]
                t0 = time.monotonic()
                while time.monotonic() - t0 < 600:
                    try:
                        d = (await c.get(f"/calls/{call_id}")).json()
                    except httpx.TransportError:
                        await asyncio.sleep(1)
                        continue
                    if d.get("processed_at") or d.get("status") == "failed":
                        break
                    await asyncio.sleep(4)
                applied = await db().fetch("SELECT lesson_id, quote FROM lesson_uses WHERE owner_id = $1 AND ref_id = $2 AND applied", o, call_id)
                await page.go("/today", settle=3)  # the one refresh
                await page.wait_for("!!document.querySelector('[data-testid=learning-moment]')", 40)
                now_ms = (await c.get("/today")).json().get("moments") or []
                new = [m for m in now_ms if m["applied"]["call_id"] == call_id]
                print(f"   rehearsal {tries}: {d.get('status')}, {len(applied)} lessons applied, moment {bool(new)}")
            if new:
                page_text = await page.js("document.querySelector('[data-testid=learning-moments]').innerText")
                on_page = ws_norm(new[0]["applied"]["quote_zh"]) in ws_norm(page_text)
                probs = await verify(o, new[0])
            await page.shot("today-after-rehearsal")
            check("a brand-new rehearsal that applied a lesson", "after one refresh, Today's first moment is this call, accurate and in Chinese",
                  f"{tries} rehearsal(s); the last {d.get('status')}, {len(applied)} lessons applied; moment for it {bool(new)}, "
                  f"first {bool(new) and now_ms[0]['applied']['call_id'] == call_id}, on the page {on_page}" + (f"; problems {probs}" if probs else ""),
                  bool(new) and now_ms[0]["applied"]["call_id"] == call_id and on_page and not probs)
            pump.cancel()
        bug = None if not failed else new_bug("P2", "Learning moments not accurate or not bilingual", "qa_moments.py", "every check passes", ", ".join(failed), CARD)
        log_case(CARD, "learning moments overall (screenshots in docs/qa/out/moments/)", "every moment accurate and fully bilingual",
                 failed or "all passed", not failed, bug)
        add_cost(CARD, 0.45, "1 rehearsal + processing, quote translations")
    finally:
        chrome.terminate()
        chrome.wait(10)
        shutil.rmtree(profile, ignore_errors=True)
        if c:
            await c.aclose()
        if o:
            await db().execute("DELETE FROM users WHERE user_id = $1", o)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
