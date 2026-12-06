"""QA card 7.25: the Playbook page with a big web. Needs the QA backend (scripts/qa_backend.sh) and the frontend dev
server on :3001; drives an isolated headless Chrome over the DevTools protocol (your own browser is not touched).
  source scripts/qa_env.sh && cd backend && .venv/bin/python -m scripts.qa_playbook

  1. a new account gets a generated playbook of 300+ nodes (6 countries, 60 companies, ~90 contacts, 70 conversations,
     100 lessons, lesson uses), Japanese / Chinese names included
  2. the graph: load time, frame rate while zooming and dragging, the hub fixed in the middle
  3. the kind chips' counts against the database; the kind, country and mood filters
  4. the node panel for every kind; a lesson's timeline (taught → confirmed → used) and its link to the conversation
  5. Export to Obsidian through the button: every [[link]] resolves, Chinese / Japanese file names survive unzipping
  6. Brief me (a known contact and a new one) matches the API; Add a conversation (a sample) teaches the playbook
Screenshots: docs/qa/out/playbook/
"""
import asyncio
import base64
import json
import random
import re
import shutil
import subprocess
import tempfile
import time
import urllib.request
import uuid
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import websockets

from scripts.qa_common import BASE, OUT, PASSWORD, add_cost, fresh_owner, log_case, new_bug

import ai  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from playbook import store  # noqa: E402

CARD = "7.25"
APP = "http://localhost:3001"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
PORT = 9334
W, H = 1440, 900
SHOTS = OUT / "playbook"
rnd = random.Random(725)

COUNTRIES = {"Spain": "西班牙", "Japan": "日本", "United Arab Emirates": "阿联酋", "Germany": "德国", "Brazil": "巴西", "Saudi Arabia": "沙特阿拉伯"}
COMPANIES = {
    "Spain": ["Iluminación Levante SL", "Luz Norte SA", "Electro Valencia", "Distribuciones Sur", "Lumen Ibérica",
              "Hoteles Luz Madrid", "Material Eléctrico Bilbao", "Proyectos Lumínicos Málaga", "Electro Sevilla", "Luminarias Galicia"],
    "Japan": ["東海照明株式会社", "大阪ルミナ商事", "Kyoto Light Works", "Sapporo Akari KK", "Nagoya Denki", "株式会社ひかり電材",
              "Kobe Lights", "Sendai Light", "Fukuoka Shomei", "横浜ライティング"],
    "United Arab Emirates": ["Gulf Fitout Contracting", "Al Noor Electrical Trading", "Marina Electric", "Desert Light LLC",
                             "Abu Dhabi Hospitality Interiors", "Sharjah Lighting Supply", "Emirates Lumina", "Jumeirah Fitout",
                             "Ajman Electricals", "Dubai Hotel Projects"],
    "Germany": ["Lichttechnik Weber GmbH", "Elektro Hoffmann KG", "Münchner Lichtvertrieb", "Hamburg Licht AG", "Kölner Elektro",
                "Berliner Leuchten", "Frankfurt Lighting", "Stuttgart Licht", "Dresden Elektro", "Leipzig Leuchten"],
    "Brazil": ["Luminar Distribuidora Ltda", "Iluminação Paulista", "Rio Luz", "Curitiba Elétrica", "Bahia Iluminação",
               "Minas Luz", "Porto Alegre Elétrica", "Recife Lumens", "Brasília Luz", "Santos Elétrica"],
    "Saudi Arabia": ["Al-Faris Lighting Co.", "Riyadh Electric", "Jeddah Lumina", "Dammam Lighting", "Makkah Hospitality Fitout",
                     "Al Khobar Electric", "Najd Lighting", "Red Sea Projects Supply", "Tabuk Electrical", "Qassim Light"],
}
PEOPLE = {"Spain": ["Lucía Martín", "Javier Ruiz", "Marta Gil", "Pablo Ortega"], "Japan": ["山田 太郎", "田中 健二", "佐藤 浩", "森 由紀"],
          "United Arab Emirates": ["Omar Haddad", "Fatima Al Mansoori", "Rashid Khan"], "Germany": ["Anna Weber", "Klaus Hoffmann", "Stefan Bauer"],
          "Brazil": ["Carlos Souza", "Ana Lima", "Bruno Costa"], "Saudi Arabia": ["Faisal Al-Otaibi", "Khalid Al-Harbi", "Noura Al-Saud"]}
LESSON_TEMPLATES = [
    ("rule", "Send the catalogue and specification sheets to {c} buyers before asking for a meeting.", "先给{z}买家发目录和规格书，再提出会面。"),
    ("win", "Open calls with {c} buyers with a minute of friendly small talk before business.", "与{z}买家通话先寒暄一分钟再谈生意。"),
    ("rule", "Keep first emails to {c} buyers under 120 words with one clear question.", "给{z}买家的首封邮件控制在120词内，只问一个问题。"),
    ("win", "Mention the 5-year warranty early with {c} distributors who compare suppliers.", "与比较供应商的{z}经销商尽早提到5年质保。"),
    ("rule", "Avoid calling {c} buyers at lunchtime; suggest a morning slot instead.", "避免在午餐时间给{z}买家打电话，改约上午。"),
    ("win", "Offer the warm 2700K panels first to {c} buyers who supply hotels.", "对供货酒店的{z}买家优先介绍2700K暖光面板。"),
    ("rule", "Write to {c} buyers in their own language, not English.", "用{z}买家的母语写信，而不是英语。"),
    ("rule", "Tell {c} buyers who ask for references that the owner will reply by email.", "{z}买家索要案例时，告知老板会邮件回复。"),
]
MOODS = ["warm", "friendly", "excited", "formal", "neutral", "rushed", "hesitant", "skeptical", "annoyed"]
GROUP = {"warm": "positive", "friendly": "positive", "excited": "positive", "formal": "neutral", "neutral": "neutral",
         "rushed": "negative", "hesitant": "negative", "skeptical": "negative", "annoyed": "negative"}


# ---------- 1. the generated playbook ----------
async def generate(o: str) -> dict:
    contacts, interactions, lessons = [], [], []
    for country, names in COMPANIES.items():
        await store.ensure_people(o, country=country)
        c = await store.find_by_title(o, "country", country)
        await store.update_node(o, c["id"], data={**(c["data"] or {}), "zh": COUNTRIES[country]})
        for i, company in enumerate(names):
            for j in range(1 + (i % 2)):
                person = PEOPLE[country][(i + j) % len(PEOPLE[country])] + ("" if i < len(PEOPLE[country]) else f" {i}{j}")
                p = await store.ensure_people(o, country=country, company=company, contact=person)
                contacts.append((country, p["contact"]["id"], p["company"]["id"]))
    for k in range(70):
        country = list(COUNTRIES)[k % 6]
        mine = [x for x in contacts if x[0] == country]
        _, cid, _ = mine[(k // 6) % len(mine)]
        mood = MOODS[k % len(MOODS)]
        it = await store.create_node(o, "interaction", f"{'Call' if k % 2 else 'Email'} with buyer {k}", body=f"(generated transcript {k})",
                                     mood=mood, data={"summary": f"Generated conversation {k} in {country}.", "channel": "call" if k % 2 else "email"})
        await store.add_link(o, it["id"], cid, "about")
        interactions.append((country, it["id"], cid))
    texts, specs = [], []
    for k in range(100):
        country = list(COUNTRIES)[k % 6]
        kind, en, zh = LESSON_TEMPLATES[k % len(LESSON_TEMPLATES)]
        scope = ["country", "country", "company", "person", "everyone"][k % 5]
        text = en.format(c=country if scope != "everyone" else "all") + ("" if k < 48 else f" (variant {k})")
        texts.append(text)
        specs.append((country, kind, scope, text, zh.format(z=COUNTRIES[country])))
    vecs = await ai.embed(texts)
    by_country = {c: [x for x in interactions if x[0] == c] for c in COUNTRIES}
    for (country, kind, scope, text, zh), vec in zip(specs, vecs):
        teach = rnd.choice(by_country[country])
        strength = rnd.choice([1, 1, 2, 3, 4])
        conf = rnd.sample([x for x in by_country[country] if x != teach], min(strength - 1, len(by_country[country]) - 1))
        ev = [{"interaction": teach[1], "why": "(generated)", "effect": "taught"}] + [
            {"interaction": x[1], "why": "(generated)", "effect": "confirms"} for x in conf]
        mood = rnd.choice(MOODS)
        n = await store.create_node(o, "lesson", text, body="(generated)", mood=mood, scope=scope, lesson_type=kind,
                                    strength=strength, embedding=vec, data={"zh": zh, "why": "(generated)", "evidence": ev})
        await store.add_link(o, teach[1], n["id"], "taught")
        for x in conf:
            await store.add_link(o, x[1], n["id"], "confirms")
        target = {"country": (await store.find_by_title(o, "country", country))["id"],
                  "company": next(c[2] for c in contacts if c[1] == teach[2]), "person": teach[2]}.get(scope)
        if target:
            await store.add_link(o, n["id"], target, "applies_to")
        lessons.append({"id": n["id"], "country": country, "teach": teach, "conf": conf, "strength": strength})
    # the timeline lesson: taught 10 days ago, confirmed 5 days ago, used yesterday
    star = next(l for l in lessons if l["strength"] >= 2 and l["country"] == "Japan")
    now = datetime.now(timezone.utc)
    await db().execute("UPDATE nodes SET created_at = $2 WHERE id = $1", star["teach"][1], now - timedelta(days=10))
    await db().execute("UPDATE nodes SET created_at = $2 WHERE id = $1", star["conf"][0][1], now - timedelta(days=5))
    for i, l in enumerate(lessons[:12]):
        await db().execute("""INSERT INTO lesson_uses (owner_id, lesson_id, kind, ref_id, contact_id, interaction_id, applied, quote, quote_en, used_at)
                              VALUES ($1, $2, $3, $4, $5, $6, true, $7, $7, $8)""",
                           o, l["id"], "call" if i % 2 else "email", f"ref_{i}", l["teach"][2], l["teach"][1],
                           "We can send the catalogue and the spec sheets first.", now - timedelta(days=1))
    await db().execute("""INSERT INTO lesson_uses (owner_id, lesson_id, kind, ref_id, contact_id, interaction_id, applied, quote, quote_en, used_at)
                          VALUES ($1, $2, 'call', 'ref_star', $3, $4, true, $5, $5, $6) ON CONFLICT DO NOTHING""",
                       o, star["id"], star["teach"][2], star["conf"][0][1], "Shall I email the catalogue and test reports first?", now - timedelta(days=1))
    return {"star": star, "lessons": lessons}


# ---------- the browser ----------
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

    async def wait_for(self, expr, timeout=30, step=0.1):
        t0 = time.monotonic()
        while time.monotonic() - t0 < timeout:
            if await self.js(expr):
                return time.monotonic() - t0
            await asyncio.sleep(step)
        raise TimeoutError(expr)

    async def go(self, path):
        await self.send("Page.navigate", url=APP + path)
        await self.wait_for("document.readyState === 'complete'")

    async def shot(self, name):
        res = await self.send("Page.captureScreenshot", format="png")
        (SHOTS / f"{name}.png").write_bytes(base64.b64decode(res["data"]))

    async def mouse(self, kind, x, y, **kw):
        await self.send("Input.dispatchMouseEvent", type=kind, x=x, y=y, **kw)

    async def click(self, selector):
        await self.js(f"document.querySelector({json.dumps(selector)}).click(); true")

    async def set_value(self, selector, value):
        await self.js(f"""(() => {{ const el = document.querySelector({json.dumps(selector)});
            if (el.tagName === 'SELECT') {{ const k = Object.keys(el).find(k => k.startsWith('__reactProps'));
              el[k].onChange({{target: {{value: {json.dumps(value)}}}}}); return true; }}
            Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(el, {json.dumps(value)});
            el.dispatchEvent(new Event('input', {{bubbles: true}})); return true; }})()""")


G = "window.__playbookGraph"


async def fps_during(page: Page, action) -> float:
    await page.js("window.__frames = 0; window.__counting = true; (function f(){ if (!window.__counting) return; window.__frames++; requestAnimationFrame(f); })(); true")
    t0 = time.monotonic()
    await action()
    dt = time.monotonic() - t0
    frames = await page.js("window.__counting = false; window.__frames")
    return frames / dt


async def canvas_box(page: Page) -> list:
    return await page.js("(() => { const b = document.querySelector('[data-testid=playbook-graph] canvas').getBoundingClientRect(); return [b.x, b.y, b.width, b.height]; })()")


async def screen_of(page: Page, node_id: str) -> list:
    return await page.js(f"(() => {{ const g = {G}; const n = g.data.nodes.find(n => n.id === {json.dumps(node_id)});"
                         f" const p = g.fg.graph2ScreenCoords(n.x, n.y); return [p.x, p.y]; }})()")


async def click_node(page: Page, node_id: str) -> None:
    await page.js(f"(() => {{ const g = {G}; const n = g.data.nodes.find(n => n.id === {json.dumps(node_id)}); g.fg.centerAt(n.x, n.y, 0); g.fg.zoom(3, 0); return true; }})()")
    await asyncio.sleep(0.6)
    bx = await canvas_box(page)
    x, y = await screen_of(page, node_id)
    await page.mouse("mouseMoved", bx[0] + x, bx[1] + y)
    await asyncio.sleep(0.3)
    await page.mouse("mousePressed", bx[0] + x, bx[1] + y, button="left", clickCount=1, buttons=1)
    await page.mouse("mouseReleased", bx[0] + x, bx[1] + y, button="left", clickCount=1)
    await asyncio.sleep(0.3)


async def browser_checks(o: str, gen: dict, c) -> list[str]:
    failed = []
    SHOTS.mkdir(parents=True, exist_ok=True)
    dl = OUT / "playbook" / "download"
    shutil.rmtree(dl, ignore_errors=True)
    dl.mkdir(parents=True)

    def check(label, expected, actual, ok):
        log_case(CARD, label, expected, actual, ok)
        if not ok:
            failed.append(label)

    profile = tempfile.mkdtemp(prefix="bridge-qa-playbook-")
    chrome = subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port={PORT}", f"--user-data-dir={profile}",
                               f"--window-size={W},{H}", "--hide-scrollbars", "--no-first-run", "about:blank"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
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
            await page.send("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=1, mobile=False)
            await page.send("Browser.setDownloadBehavior", behavior="allow", downloadPath=str(dl))
            await page.go("/")
            email = await db().fetchval("SELECT email FROM users WHERE user_id = $1", o)
            status = await page.js(f"fetch('{BASE}/auth/login', {{method: 'POST', credentials: 'include', headers: {{'Content-Type': 'application/json'}},"
                                   f" body: JSON.stringify({{email: {json.dumps(email)}, password: {json.dumps(PASSWORD)}}})}}).then(r => r.status)")
            await page.js("localStorage.setItem('bridge.tour.done', '1'); localStorage.setItem('bridge.lang', 'en'); true")
            if status != 200:
                raise RuntimeError(f"login failed: {status}")

            print("== graph: load, frame rate, hub")
            graph = (await c.get("/playbook/graph")).json()
            n_nodes = len(graph["nodes"])
            t_api = time.monotonic()
            await c.get("/playbook/graph")
            api_s = time.monotonic() - t_api
            loads = []
            for _ in range(3):
                await page.send("Page.navigate", url=APP + "/playbook")
                await page.wait_for(f"!!({G} && {G}.data.nodes.length >= {n_nodes} && document.querySelector('[data-testid=playbook-graph] canvas'))", 30, 0.05)
                loads.append(await page.js("performance.now() / 1000"))
            load_s = sorted(loads)[1]
            check(f"the graph with {n_nodes} nodes / {len(graph['links'])} links: load", "on screen in under 2 s (dev build; median of 3)",
                  f"{load_s:.2f} s from navigation to the web drawn (API {api_s:.2f} s); runs {[round(x, 2) for x in loads]}", load_s < 2 and n_nodes >= 300)
            await asyncio.sleep(6)
            await page.shot("graph-300")
            hub = await page.js(f"(() => {{ const g = {G}; const n = g.data.nodes.find(n => n.kind === 'you'); const p = g.fg.graph2ScreenCoords(n.x, n.y);"
                                f" const b = g.fg.getGraphBbox(); return {{x: n.x, y: n.y, sx: p.x, sy: p.y, bx: (b.x[0] + b.x[1]) / 2, by: (b.y[0] + b.y[1]) / 2,"
                                f" w: b.x[1] - b.x[0], h: b.y[1] - b.y[0]}}; }})()")
            bx = await canvas_box(page)
            off = (abs(hub["sx"] - bx[2] / 2) / bx[2], abs(hub["sy"] - bx[3] / 2) / bx[3])
            check("the hub ('Your company') after the layout settles", "fixed at the web's centre and near the middle of the view (within 15%)",
                  f"hub at ({hub['x']:.0f}, {hub['y']:.0f}); web centre ({hub['bx']:.0f}, {hub['by']:.0f}) of a {hub['w']:.0f}×{hub['h']:.0f} web; "
                  f"off the view centre by {off[0]:.0%} / {off[1]:.0%}",
                  hub["x"] == 0 and hub["y"] == 0 and max(off) < 0.15)
            cx, cy = bx[0] + bx[2] / 2, bx[1] + bx[3] / 2
            z0 = await page.js(f"{G}.fg.zoom()")

            zooms = []

            async def zoom():
                await page.mouse("mouseMoved", cx, cy)
                await asyncio.sleep(0.2)
                for i in range(24):
                    await page.mouse("mouseWheel", cx, cy, deltaX=0, deltaY=-80 if i < 12 else 80)
                    await asyncio.sleep(1 / 12)
                    if i == 11:
                        zooms.append(await page.js(f"{G}.fg.zoom()"))
            fz = await fps_during(page, zoom)
            z1 = zooms[0] if zooms else z0
            target = next(n["id"] for n in graph["nodes"] if n["kind"] == "company")
            await page.js(f"(() => {{ const g = {G}; const n = g.data.nodes.find(n => n.id === {json.dumps(target)}); g.fg.centerAt(n.x, n.y, 0); g.fg.zoom(2.5, 0); return true; }})()")
            await asyncio.sleep(0.8)
            sx, sy = await screen_of(page, target)
            before = await page.js(f"(() => {{ const n = {G}.data.nodes.find(n => n.id === {json.dumps(target)}); return [n.x, n.y]; }})()")

            async def drag():
                await page.mouse("mouseMoved", bx[0] + sx, bx[1] + sy)
                await asyncio.sleep(0.3)  # the graph finds the hovered node on the next frames
                await page.mouse("mousePressed", bx[0] + sx, bx[1] + sy, button="left", clickCount=1, buttons=1)
                for i in range(30):
                    await page.mouse("mouseMoved", bx[0] + sx + 6 * i, bx[1] + sy + 3 * i, button="left", buttons=1)
                    await asyncio.sleep(1 / 20)
                await page.mouse("mouseReleased", bx[0] + sx + 180, bx[1] + sy + 90, button="left", clickCount=1)
            fd = await fps_during(page, drag)
            await asyncio.sleep(5)  # the layout settles again after the drag
            z_after = await page.js(f"{G}.fg.zoom()")
            after = await page.js(f"(() => {{ const n = {G}.data.nodes.find(n => n.id === {json.dumps(target)}); return [n.x, n.y]; }})()")
            hub2 = await page.js(f"(() => {{ const n = {G}.data.nodes.find(n => n.kind === 'you'); return [n.x, n.y]; }})()")
            moved = abs(after[0] - before[0]) + abs(after[1] - before[1])
            check("zoom (wheel) and drag a node with 300+ nodes", "≥ 30 frames a second; the zoom changes; the node moves; the hub stays put; the view keeps the zoom",
                  f"zoom {fz:.0f} fps ({z0:.2f} → {z1:.2f}), drag {fd:.0f} fps, zoom after the layout settles {z_after:.2f} (was 2.50), node moved {moved:.0f} units, hub {hub2}",
                  fz >= 30 and fd >= 30 and z1 > z0 * 1.2 and moved > 20 and hub2 == [0, 0] and abs(z_after - 2.5) < 0.05)
            await page.shot("graph-after-drag")

            print("== chips and filters")
            db_counts = {r["k"]: r["n"] for r in await db().fetch(
                "SELECT CASE WHEN kind = 'lesson' THEN coalesce(lesson_type, 'rule') ELSE kind END AS k, count(*) AS n FROM nodes WHERE owner_id = $1 GROUP BY 1", o)}
            chips = await page.js("Object.fromEntries([...document.querySelectorAll('[data-testid^=filter-]')].filter(b => b.tagName === 'BUTTON')"
                                  ".map(b => [b.dataset.testid.slice(7), parseInt((b.innerText.match(/(\\d+)\\s*$/) || [0, 0])[1])]))")
            check("kind chips vs the database", "every chip's count = the database", f"chips {chips}; database {db_counts}",
                  all(chips.get(k, 0) == db_counts.get(k, 0) for k in set(chips) | set(db_counts)))
            await page.click("[data-testid=filter-interaction]")
            await asyncio.sleep(0.5)
            no_conv = await page.js(f"{G}.data.nodes.every(n => n.kind !== 'interaction')")
            await page.click("[data-testid=filter-interaction]")
            await asyncio.sleep(0.5)
            back = await page.js(f"{G}.data.nodes.length")
            check("kind filter: hide conversations, show them again", "none drawn, then all back", f"hidden {no_conv}; back to {back} nodes",
                  no_conv and back == n_nodes)
            jp = await store.find_by_title(o, "country", "Japan")
            await page.set_value("[data-testid=filter-by-country]", jp["id"])
            await asyncio.sleep(1)
            vis = await page.js(f"{G}.data.nodes.map(n => [n.id, n.kind])")
            ids = {i for i, _ in vis}
            jp_people = {r["src"] for r in await db().fetch("SELECT src FROM links WHERE owner_id = $1 AND kind = 'in_country' AND dst = $2", o, jp["id"])}
            others = {r["id"] for r in await db().fetch(
                """SELECT n.id FROM nodes n JOIN links l ON l.src = n.id AND l.kind = 'in_country' WHERE n.owner_id = $1 AND l.dst <> $2""", o, jp["id"])}
            countries_vis = [k for _, k in vis if k == "country"]
            check("country filter: Japan", "all of Japan's companies and contacts; none from other countries; one country",
                  f"{len(vis)} nodes; Japan's companies+contacts shown {len(jp_people & ids)}/{len(jp_people)}; others shown {len(others & ids)}; countries {len(countries_vis)}",
                  jp_people <= ids and not (others & ids) and len(countries_vis) == 1)
            await page.shot("filter-japan")
            await page.set_value("[data-testid=filter-by-country]", "")
            await page.set_value("[data-testid=filter-mood]", "negative")
            await asyncio.sleep(1)
            moods = await page.js(f"{G}.data.nodes.filter(n => n.kind === 'lesson' || n.kind === 'interaction').map(n => n.mood)")
            neg_db = await db().fetchval("SELECT count(*) FROM nodes WHERE owner_id = $1 AND kind IN ('lesson', 'interaction') AND mood = ANY($2::text[])",
                                         o, [m for m, g in GROUP.items() if g == "negative"])
            others_kept = await page.js(f"{G}.data.nodes.filter(n => n.kind === 'company').length")
            check("mood filter: negative", "only rushed / hesitant / skeptical / annoyed lessons and conversations (count = database); companies kept",
                  f"{len(moods)} shown (database {neg_db}), moods {sorted(set(moods))}, companies {others_kept}",
                  len(moods) == neg_db and all(GROUP.get(m) == "negative" for m in moods) and others_kept == 60)
            await page.set_value("[data-testid=filter-mood]", "")
            await asyncio.sleep(5)  # a filter change re-frames the web once the layout settles

            print("== node panel for every kind")
            star = gen["star"]
            picks = {"you": next(n for n in graph["nodes"] if n["kind"] == "you"), "country": jp,
                     "company": next(n for n in graph["nodes"] if n["title"] == "東海照明株式会社"),
                     "contact": next(n for n in graph["nodes"] if n["title"] == "山田 太郎"),
                     "lesson": await store.get_node(o, star["id"]), "interaction": await store.get_node(o, star["teach"][1])}
            seen = {}
            for kind, node in picks.items():
                want = node["title"] if kind != "you" else None
                zh = (node.get("data") or {}).get("zh") or ""
                await click_node(page, node["id"])
                h2 = "(document.querySelector('[data-testid=node-panel] h2') || {}).innerText"
                try:  # wait for this node's title, not the previous node's panel
                    await page.wait_for(f"!!{h2}" if want is None else f"[{json.dumps(want)}, {json.dumps(zh)}].includes(({h2} || '').trim())", 8)
                except TimeoutError:
                    pass
                title = await page.js(f"{h2} || null")
                if kind == "you":  # the panel opened, the graph box shrank: the zoom must stay where the user put it
                    await asyncio.sleep(1.5)
                    kept = await page.js(f"{G}.fg.zoom()")
                    hx, hy = await screen_of(page, node["id"])
                    cb = await canvas_box(page)
                    check("opening the side panel keeps the user's zoom", "zoom stays 3, the clicked node stays in the middle",
                          f"zoom {kept:.2f}; node at {hx / cb[2]:.0%} / {hy / cb[3]:.0%} of the view",
                          abs(kept - 3) < 0.05 and abs(hx / cb[2] - 0.5) < 0.1 and abs(hy / cb[3] - 0.5) < 0.1)
                seen[kind] = title
                if kind == "lesson":
                    await page.shot("panel-lesson")
                ok = bool(title) and (want is None or title.strip() == want or title.strip() == (node.get("data") or {}).get("zh"))
                if not ok:
                    failed.append(f"panel {kind}")
            log_case(CARD, "node panel opens for every kind (clicked on the canvas)", "the clicked node's title in the panel",
                     seen, all(f"panel {k}" not in failed for k in picks))
            await click_node(page, star["id"])
            await page.wait_for("!!document.querySelector('[data-testid=lesson-timeline]')", 10)
            tl = await page.js("[...document.querySelectorAll('[data-testid^=tl-]')].map(e => e.dataset.testid.slice(3))")
            await page.js("document.querySelector('[data-testid=tl-taught] button').click(); true")
            await asyncio.sleep(1.2)
            jumped = await page.js("document.querySelector('[data-testid=node-panel] h2').innerText")
            check("a lesson's timeline and its link to the conversation", "taught → confirmed (×n) → used, oldest first; 'taught' opens the conversation",
                  f"timeline {tl}; clicking 'taught' opened {jumped!r}",
                  tl and tl[0] == "taught" and "confirmed" in tl and tl[-1] == "used" and jumped == picks["interaction"]["title"])
            await page.shot("panel-conversation")

            print("== export through the button")
            await page.click("[data-testid=export-obsidian]")
            zip_path = None
            for _ in range(60):
                done = [p for p in dl.glob("*.zip")]
                if done:
                    zip_path = done[0]
                    break
                await asyncio.sleep(0.5)
            if not zip_path:
                check("Export to Obsidian (button)", "a .zip downloads", "nothing downloaded", False)
            else:
                z = zipfile.ZipFile(zip_path)
                names = [i.filename for i in z.infolist()]
                notes = {Path(n).stem: n for n in names if n.endswith(".md")}
                unresolved = []
                for n in names:
                    if n.endswith(".md"):
                        for link in re.findall(r"\[\[([^\]]+)\]\]", z.read(n).decode("utf-8")):
                            if link.split("|")[0].split("#")[0] not in notes:
                                unresolved.append(link)
                utf8 = all(i.flag_bits & 0x800 for i in z.infolist() if not i.filename.isascii())
                cjk = [n for n in names if re.search(r"[一-鿿ぁ-ヿ]", n)]
                out = Path(tempfile.mkdtemp(prefix="bridge-vault-"))
                subprocess.run(["ditto", "-x", "-k", str(zip_path), str(out)], check=True)
                on_disk = [p.name for p in out.rglob("*.md") if re.search(r"[一-鿿ぁ-ヿ]", p.name)]
                n_notes = sum(1 for n in names if n.endswith(".md"))
                check("Export to Obsidian (button): the zip", "one note per node (+ index); every [[link]] resolves; CJK names flagged UTF-8 and intact after unzipping",
                      f"{zip_path.name}: {n_notes} notes for {n_nodes} nodes, links unresolved {len(unresolved)} {unresolved[:3]}, UTF-8 flag {utf8}, "
                      f"CJK names {len(cjk)} in the zip / {len(on_disk)} on disk (e.g. {on_disk[:3]})",
                      n_notes == n_nodes + 1 and not unresolved and utf8 and cjk and len(on_disk) == len([n for n in cjk if n.endswith('.md')]))
                shutil.rmtree(out, ignore_errors=True)

            print("== Brief me")
            await page.click("[data-testid=open-brief]")
            await page.wait_for("!!document.querySelector('#b-contact')", 10)
            await page.set_value("#b-contact", "山田 太郎")
            await page.click("[data-testid=brief-submit]")
            await page.wait_for("!!document.querySelector('[data-testid=briefing-result]')", 60)
            shown = await page.js("document.querySelector('[data-testid=briefing-result]').innerText")
            yid = picks["contact"]["id"]
            api_b = (await c.get("/playbook/briefing", params={"contact_id": yid})).json()
            missing = [l["text"] for l in api_b["lessons"] if l["text"] not in shown]
            foreign = await db().fetchval(
                """SELECT count(*) FROM nodes n JOIN links l ON l.src = n.id AND l.kind = 'applies_to'
                   WHERE n.id = ANY($1::text[]) AND n.scope = 'country' AND l.dst <> $2""", api_b["lesson_ids"], jp["id"])
            await page.shot("brief-known")
            check("Brief me: a known contact (山田 太郎)", "the dialog lists the API's lessons; no other country's lessons",
                  f"{len(api_b['lessons'])} lessons, missing in the dialog {len(missing)}, other countries' {foreign}; scopes {[l['scope'] for l in api_b['lessons']]}",
                  api_b["lessons"] and not missing and foreign == 0)
            await page.send("Input.dispatchKeyEvent", type="keyDown", key="Escape", code="Escape", windowsVirtualKeyCode=27)
            await page.send("Input.dispatchKeyEvent", type="keyUp", key="Escape", code="Escape", windowsVirtualKeyCode=27)
            await asyncio.sleep(0.6)
            await page.click("[data-testid=open-brief]")
            await page.wait_for("!!document.querySelector('#b-contact')", 10)
            await page.set_value("#b-contact", "Hana Kimura")
            await page.set_value("#b-company", "Okinawa Akari KK")
            await page.set_value("#b-country", "Japan")
            await page.click("[data-testid=brief-submit]")
            await page.wait_for("!!document.querySelector('[data-testid=briefing-result]')", 60)
            shown2 = await page.js("document.querySelector('[data-testid=briefing-result]').innerText")
            created = await store.find_by_title(o, "contact", "Hana Kimura")
            check("Brief me: a new contact in Japan", "the contact is added, Japan's country lessons are listed",
                  f"added {bool(created)}; dialog: {shown2[:120]!r}", bool(created) and "Hana Kimura" in shown2 and "Japan" in shown2)
            await page.send("Input.dispatchKeyEvent", type="keyDown", key="Escape", code="Escape", windowsVirtualKeyCode=27)
            await asyncio.sleep(0.6)

            print("== Add a conversation")
            before_i = await db().fetchval("SELECT count(*) FROM nodes WHERE owner_id = $1 AND kind = 'interaction'", o)
            await page.click("[data-testid=open-add]")
            await page.wait_for("!!document.querySelector('[data-testid=add-conversation-dialog]')", 10)
            sample = await page.js("(document.querySelector('[data-testid^=sample-]') || {}).dataset?.testid || ''")
            await page.click(f"[data-testid={sample}]")
            await asyncio.sleep(0.4)
            await page.click("[data-testid=learn-submit]")
            t0 = time.monotonic()
            while time.monotonic() - t0 < 120:
                after_i = await db().fetchval("SELECT count(*) FROM nodes WHERE owner_id = $1 AND kind = 'interaction'", o)
                if after_i > before_i:
                    break
                await asyncio.sleep(1)
            await asyncio.sleep(4)
            newest = await db().fetchrow("SELECT id, title FROM nodes WHERE owner_id = $1 AND kind = 'interaction' ORDER BY created_at DESC LIMIT 1", o)
            taught = await db().fetchval("SELECT count(*) FROM links WHERE owner_id = $1 AND src = $2 AND kind IN ('taught', 'confirms', 'contradicts')", o, newest["id"])
            drawn = await page.js(f"{G}.data.nodes.some(n => n.id === {json.dumps(newest['id'])})")
            await page.shot("add-conversation")
            check(f"Add a conversation ({sample})", "saved, lessons taught or confirmed, the graph redraws with it",
                  f"conversations {before_i} → {after_i}; '{newest['title']}' taught/confirmed {taught} lessons; drawn {drawn}",
                  after_i == before_i + 1 and taught >= 1 and drawn)
            pump.cancel()
    finally:
        chrome.terminate()
        chrome.wait(10)
        shutil.rmtree(profile, ignore_errors=True)
    return failed


async def main() -> None:
    await init_db()
    o, c = await fresh_owner("playbook")
    try:
        print("== generating the playbook")
        gen = await generate(o)
        n = await db().fetchval("SELECT count(*) FROM nodes WHERE owner_id = $1", o)
        log_case(CARD, "generated playbook", "300+ nodes", f"{n} nodes before the hub", n >= 300)
        failed = await browser_checks(o, gen, c)
        bug = None if not failed else new_bug("P2", "Playbook page problems", "qa_playbook.py", "all checks pass", ", ".join(failed), CARD)
        log_case(CARD, "playbook page overall (screenshots in docs/qa/out/playbook/)", "all checked", failed or "all passed", not failed, bug)
        add_cost(CARD, 0.05, "100 lesson embeddings, briefings, 1 sample conversation")
    finally:
        await c.aclose()
        await db().execute("DELETE FROM users WHERE user_id = $1", o)
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
