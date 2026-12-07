"""B-roll for the demo video: smooth 1920x1080 60 fps clips of the live app, recorded with CDP screencast in headless Chromium.
Run from the repo root:  backend/.venv/bin/python scripts/broll_record.py [clip names...]   (default: all)
Writes docs/video/broll/<clip>.mp4 and contact-sheet.jpg. Never clicks send / invite / call buttons (hover only).
One practice call with an AI buyer is used by the 'rehearsal' clip.
"""
import asyncio
import base64
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from playwright.async_api import async_playwright

APP = "https://txtit.up.railway.app"
API = APP + "/api"
OUT = Path(__file__).resolve().parent.parent / "docs/video/broll"
W, H = 1920, 1080

CURSOR_JS = r"""
(() => {
  if (window.__cur) return;
  const make = () => {
    if (document.getElementById('__cur')) return;
    const d = document.createElement('div');
    d.id = '__cur';
    d.innerHTML = `<svg width="22" height="28" viewBox="0 0 22 28" xmlns="http://www.w3.org/2000/svg">
      <path d="M2 1.5 L2 22 L7.2 17.2 L10.6 25.2 L14 23.8 L10.7 16 L17.8 16 Z" fill="#27292D" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/></svg>`;
    Object.assign(d.style, {position: 'fixed', left: '0', top: '0', zIndex: 2147483647, pointerEvents: 'none',
      transform: `translate(${window.__cx}px, ${window.__cy}px)`, filter: 'drop-shadow(0 2px 3px rgba(0,0,0,.28))',
      willChange: 'transform'});
    document.documentElement.appendChild(d);
  };
  window.__cx = window.__cx ?? 1500; window.__cy = window.__cy ?? 700;
  const ease = t => 1 - Math.pow(1 - t, 3);
  const inout = t => t < .5 ? 4*t*t*t : 1 - Math.pow(-2*t + 2, 3) / 2;
  window.__cur = {
    set(x, y) { window.__cx = x; window.__cy = y; make(); document.getElementById('__cur').style.transform = `translate(${x}px, ${y}px)`; },
    to(x, y, ms) {
      make();
      const el = document.getElementById('__cur'), x0 = window.__cx, y0 = window.__cy, t0 = performance.now();
      return new Promise(res => {
        const step = now => {
          const p = Math.min(1, (now - t0) / ms), e = ease(p);
          window.__cx = x0 + (x - x0) * e; window.__cy = y0 + (y - y0) * e;
          el.style.transform = `translate(${window.__cx}px, ${window.__cy}px)`;
          p < 1 ? requestAnimationFrame(step) : res();
        };
        requestAnimationFrame(step);
      });
    },
  };
  const scrollParent = el => {
    for (let n = el; n && n !== document.body; n = n.parentElement) {
      const s = getComputedStyle(n);
      if (/(auto|scroll)/.test(s.overflowY) && n.scrollHeight > n.clientHeight + 2) return n;
    }
    return document.scrollingElement;
  };
  window.__scroller = scrollParent;
  window.__scrollBy = (sel, dy, ms) => {
    const el = sel ? scrollParent(document.querySelector(sel)) : document.scrollingElement;
    return window.__scrollTo(el, el.scrollTop + dy, ms);
  };
  window.__scrollTo = (el, to, ms) => {
    el.style.scrollBehavior = 'auto'; document.documentElement.style.scrollBehavior = 'auto';
    to = Math.max(0, Math.min(to, el.scrollHeight - el.clientHeight));
    const from = el.scrollTop, t0 = performance.now();
    return new Promise(res => {
      const step = now => {
        const p = Math.min(1, (now - t0) / ms);
        el.scrollTop = from + (to - from) * inout(p);
        p < 1 ? requestAnimationFrame(step) : res();
      };
      requestAnimationFrame(step);
    });
  };
  window.__scrollToEl = (sel, offset, ms) => {
    const t = document.querySelector(sel); if (!t) return false;
    const el = scrollParent(t);
    const top = el === document.scrollingElement ? 0 : el.getBoundingClientRect().top;
    return window.__scrollTo(el, el.scrollTop + t.getBoundingClientRect().top - top - offset, ms);
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', make); else make();
})();
"""


class Rec:
    """CDP screencast -> per-frame timestamps -> constant 60 fps H.264."""

    def __init__(self, page, name):
        self.page, self.name, self.frames = page, name, []

    async def __aenter__(self):
        self.cdp = await self.page.context.new_cdp_session(self.page)
        self.dir = Path(tempfile.mkdtemp(prefix=f"broll-{self.name}-"))

        async def on_frame(ev):
            ts = ev["metadata"].get("timestamp") or time.time()
            path = self.dir / f"f{len(self.frames):05d}.jpg"
            path.write_bytes(base64.b64decode(ev["data"]))
            self.frames.append((ts, path))
            try:
                await self.cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]})
            except Exception:
                pass

        self.cdp.on("Page.screencastFrame", lambda ev: asyncio.ensure_future(on_frame(ev)))
        await self.cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 95, "maxWidth": W, "maxHeight": H, "everyNthFrame": 1})
        # nudge a repaint so the first frame arrives immediately
        await self.page.evaluate("window.__cur && window.__cur.set(window.__cx, window.__cy + 0.01)")
        await asyncio.sleep(0.8)  # hold still at the start
        return self

    async def __aexit__(self, *exc):
        await asyncio.sleep(0.9)  # hold still at the end
        await self.page.evaluate("window.__cur && window.__cur.set(window.__cx, window.__cy)")
        await asyncio.sleep(0.1)
        t_end = time.time()
        await self.cdp.send("Page.stopScreencast")
        await asyncio.sleep(0.3)
        await self.cdp.detach()
        if exc[0] is None or len(self.frames) > 30:
            self.encode(t_end)
        shutil.rmtree(self.dir, ignore_errors=True)

    def encode(self, t_end):
        fr = sorted(self.frames)
        if not fr:
            print(f"  {self.name}: no frames")
            return
        lines = []
        for i, (ts, p) in enumerate(fr):
            nxt = fr[i + 1][0] if i + 1 < len(fr) else max(t_end, ts + 0.5)
            lines.append(f"file '{p}'\nduration {max(nxt - ts, 1 / 120):.5f}")
        lines.append(f"file '{fr[-1][1]}'")
        lst = self.dir / "list.txt"
        lst.write_text("\n".join(lines) + "\n")
        out = OUT / f"{self.name}.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                        "-vf", f"scale={W}:{H}:flags=lanczos,fps=60", "-fps_mode", "cfr", "-r", "60",
                        "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p",
                        "-movflags", "+faststart", str(out)], check=True)
        gaps = [b[0] - a[0] for a, b in zip(fr, fr[1:])]
        print(f"  {self.name}.mp4: {len(fr)} frames over {fr[-1][0] - fr[0][0]:.1f}s, max gap {max(gaps or [0]):.2f}s")


async def glide(page, x, y, ms=600):
    await page.evaluate("([x, y, ms]) => window.__cur.to(x, y, ms)", [x, y, ms])
    await page.mouse.move(x, y)


async def glide_to(page, loc, ms=650, dx=0.5, dy=0.5):
    b = await loc.bounding_box()
    x, y = b["x"] + b["width"] * dx, b["y"] + b["height"] * dy
    await glide(page, x, y, ms)
    return x, y


async def scroll_to(page, sel, offset=120, ms=1400):
    await page.evaluate("([s, o, ms]) => window.__scrollToEl(s, o, ms)", [sel, offset, ms])


async def scroll_by(page, sel, dy, ms=1600):
    await page.evaluate("([s, dy, ms]) => window.__scrollBy(s, dy, ms)", [sel, dy, ms])


async def jump_to(page, sel, offset=120):
    await page.evaluate("([s, o]) => window.__scrollToEl(s, o, 1)", [sel, offset])
    await asyncio.sleep(0.3)


async def go(page, path, wait_sel=None, settle=2.0):
    await page.goto(APP + path, wait_until="networkidle", timeout=60000)
    if wait_sel:
        await page.wait_for_selector(wait_sel, timeout=45000)
    await asyncio.sleep(settle)


# ---------------- landing clips ----------------

async def clip_hero(page):
    await go(page, "/", "[data-testid=rotating-language]", 1.5)
    await page.evaluate("window.scrollTo(0,0); window.__cur.set(1180, 760)")
    async with Rec(page, "hero"):
        await glide(page, 1320, 640, 2600)
        await asyncio.sleep(1.2)
        await glide(page, 1060, 700, 2600)
        await asyncio.sleep(2.2)


async def clip_learning(page):
    await go(page, "/", "[data-testid=learning]", 1.0)
    await page.evaluate("window.__cur.set(1750, 980)")
    sec = "[data-testid=learning]"
    # start a little above so the scroll-in is part of the shot
    await jump_to(page, sec, 700)
    async with Rec(page, "learning"):
        await scroll_to(page, sec, 40, 1800)
        await asyncio.sleep(0.6)
        # centre the film if it is taller than the heading area
        box = await page.locator(sec).bounding_box()
        if box and box["height"] > H:
            await page.evaluate("([s]) => { const e = document.querySelector(s); const f = e.querySelector('[data-testid=story-stage], [data-testid=product-film], video, canvas') || e; return window.__scrollToEl(s, 40, 1) }", [sec])
        await asyncio.sleep(24)


async def clip_safe(page):
    await go(page, "/", "[data-testid=landing-promise]", 1.0)
    await page.evaluate("window.__cur.set(1650, 900)")
    await jump_to(page, "[data-testid=landing-promise]", 900)
    async with Rec(page, "safe"):
        await scroll_to(page, "[data-testid=landing-promise]", 300, 2200)
        await asyncio.sleep(1.0)
        items = page.locator("[data-testid=landing-promise] li")
        n = await items.count()
        for i in range(min(n, 4)):
            await glide_to(page, items.nth(i), 700, dx=0.15)
            await asyncio.sleep(0.9)
        await asyncio.sleep(1.0)


async def clip_cta(page):
    await go(page, "/", "[data-testid=final-cta]", 1.0)
    await page.evaluate("window.__cur.set(1500, 950)")
    await jump_to(page, "[data-testid=final-cta]", 900)
    async with Rec(page, "cta"):
        await page.evaluate("window.__scrollTo(document.scrollingElement, document.scrollingElement.scrollHeight, 2600)")
        await asyncio.sleep(0.8)
        btn = page.locator("[data-testid=final-cta-button]")
        if await btn.count():
            await glide_to(page, btn.first, 800)
            await asyncio.sleep(1.6)
        logo = page.locator("[data-testid=footer] [data-testid=brand-logo]")
        if await logo.count():
            await glide_to(page, logo.first, 800)
        await asyncio.sleep(1.5)


# ---------------- app clips ----------------

async def sign_in(page):
    await go(page, "/", "[data-testid=try-demo-button]", 0.5)
    await page.evaluate("localStorage.setItem('bridge.tour.done', '1'); localStorage.setItem('bridge.lang', 'en')")
    await page.click("[data-testid=try-demo-button]")
    await page.wait_for_url("**/today", timeout=60000)
    await page.wait_for_selector("[data-testid=page-today]", timeout=45000)
    await asyncio.sleep(2)


async def clip_today_zh(page):
    await page.evaluate("localStorage.setItem('bridge.lang', 'zh')")
    await go(page, "/today", "[data-testid=page-today]", 3.0)
    await page.evaluate("window.__cur.set(1500, 620)")
    main = "[data-testid=page-today]"
    async with Rec(page, "today_zh"):
        await asyncio.sleep(0.6)
        for sel in ["[data-testid=getting-started]", "[data-testid=today-stats]", "[data-testid=briefing]"]:
            if await page.locator(sel).count():
                await scroll_to(page, sel, 110, 1700)
                await asyncio.sleep(0.4)
                await glide_to(page, page.locator(sel).first, 700, dx=0.35, dy=0.3)
                await asyncio.sleep(1.4)
        await scroll_by(page, main, 500, 1800)
        await asyncio.sleep(1.0)
    await page.evaluate("localStorage.setItem('bridge.lang', 'en')")


async def open_japan(page):
    await go(page, "/discover", "[data-testid=page-discover]", 2.5)
    b = page.locator("[data-testid=page-discover] button", has_text="Japan")
    if await b.count():
        await b.first.click()
        await page.wait_for_selector("[data-testid=match-1]", timeout=30000)
        await asyncio.sleep(2.5)
    return b


async def clip_zhihu(page):
    await open_japan(page)
    if not await page.locator("[data-testid=zhihu-lens]").count():
        print("  zhihu: no lens on Discover")
        return False
    await jump_to(page, "[data-testid=zhihu-lens]", 90)
    await page.evaluate("window.__cur.set(1450, 820)")
    async with Rec(page, "zhihu"):
        links = page.locator("[data-testid=zhihu-lens] li a")
        n = await links.count()
        rows = page.locator("[data-testid=zhihu-lens] li")
        for i in range(min(await rows.count(), 4)):
            target = links.nth(i) if i < n else rows.nth(i)
            b = await target.bounding_box()
            if b and b["y"] + b["height"] > H - 120:
                await scroll_by(page, "[data-testid=zhihu-lens]", b["y"] - 300, 1500)
                await asyncio.sleep(0.3)
            await glide_to(page, target, 700)
            await asyncio.sleep(1.3)
        await asyncio.sleep(0.6)


async def clip_discover(page):
    await go(page, "/discover", "[data-testid=page-discover]", 4.0)
    b = page.locator("[data-testid=page-discover] button", has_text="Japan")
    if not await b.count():
        print("  discover: no Japan search")
        return False
    await page.evaluate("window.__cur.set(900, 500)")
    async with Rec(page, "discover"):
        await glide_to(page, b.first, 800, dx=0.4)
        await asyncio.sleep(0.3)
        await b.first.click()
        await page.wait_for_selector("[data-testid=match-1]", timeout=30000)
        await asyncio.sleep(1.5)
        card = page.locator("article[data-testid^=match-]", has_text="Ishigaki")
        card = card.first if await card.count() else page.locator("[data-testid=match-1]").first
        bb = await card.bounding_box()
        await scroll_by(page, "[data-testid=match-1]", bb["y"] - 90, 1800)
        await asyncio.sleep(0.5)
        await glide_to(page, card, 750, dx=0.2, dy=0.12)
        await asyncio.sleep(1.2)
        why = card.locator("h4").first
        await glide_to(page, why, 750, dx=0.3)
        await asyncio.sleep(1.6)
        c = card.locator("[data-testid^=contacts-]")
        if await c.count():
            bb = await c.first.bounding_box()
            if bb and bb["y"] + bb["height"] > H - 80:
                await scroll_by(page, "[data-testid=match-1]", bb["y"] + bb["height"] - H + 200, 1400)
            await glide_to(page, c.first, 750, dx=0.25, dy=0.4)
            await asyncio.sleep(2.0)


async def get_graph(page):
    return await page.evaluate(f"fetch('{API}/playbook/graph', {{credentials: 'include'}}).then(r => r.json())")


async def clip_playbook(page):
    await go(page, "/playbook", "[data-testid=playbook-graph] canvas", 9.0)
    # find the force-graph instance through React's fiber (the dev-only window hook is not in production)
    pts = await page.evaluate("""() => {
      const box = document.querySelector('[data-testid=playbook-graph]');
      const key = Object.keys(box).find(k => k.startsWith('__reactFiber'));
      let f = box[key], fg = null;
      const walk = n => { for (; n; n = n.sibling) { if (n.ref && n.ref.current && n.ref.current.graph2ScreenCoords) { fg = n.ref.current; return; } walk(n.child); if (fg) return; } };
      let nodes = null;
      const walk2 = n => { for (; n; n = n.sibling) { if (n.ref && n.ref.current && n.ref.current.graph2ScreenCoords) { fg = n.ref.current; nodes = n.memoizedProps.graphData.nodes; return; } walk2(n.child); if (fg) return; } };
      walk2(f.child);
      if (!fg) return null;
      const r = box.getBoundingClientRect();
      return nodes.map(n => { const p = fg.graph2ScreenCoords(n.x, n.y); return {id: n.id, kind: n.kind, title: n.title, x: p.x + r.left, y: p.y + r.top}; })
        .filter(p => p.x > r.left + 40 && p.x < r.right - 40 && p.y > r.top + 40 && p.y < r.bottom - 40);
    }""")
    if not pts:
        print("  playbook: graph instance not found")
        return False
    kinds = {}
    for p in pts:
        kinds.setdefault(p["kind"], []).append(p)
    print("  playbook kinds:", {k: len(v) for k, v in kinds.items()})
    lessons = kinds.get("lesson") or kinds.get("insight") or []
    others = [p for p in pts if p not in lessons]
    cx, cy = 960, 540
    others.sort(key=lambda p: (p["x"] - cx) ** 2 + (p["y"] - cy) ** 2)
    lessons.sort(key=lambda p: (p["x"] - cx) ** 2 + (p["y"] - cy) ** 2)
    hover = (others[:2] + lessons[1:2]) if lessons else others[:3]
    await page.evaluate("window.__cur.set(1500, 800)")
    async with Rec(page, "playbook"):
        for p in hover:
            await glide(page, p["x"], p["y"], 750)
            await asyncio.sleep(1.4)
        target = lessons[0] if lessons else others[3]
        await glide(page, target["x"], target["y"], 750)
        await asyncio.sleep(0.6)
        await page.mouse.click(target["x"], target["y"])
        await asyncio.sleep(1.5)
        panel = page.locator("[data-testid=node-panel]")
        if await panel.count():
            await glide_to(page, panel.first, 900, dx=0.4, dy=0.35)
            await asyncio.sleep(0.6)
            await scroll_by(page, "[data-testid=node-panel] p", 380, 2000)
        await asyncio.sleep(1.8)


async def open_contact(page, name):
    await go(page, "/contacts", "[data-testid=page-contacts]", 2.5)
    row = page.locator("[data-testid=contact-row]", has_text=name)
    if not await row.count():
        row = page.locator("[data-testid=contact-row-compact]", has_text=name)
    return row


async def clip_email(page):
    row = await open_contact(page, "Saltoki")
    if not await row.count():
        print("  email: Saltoki not found")
        return False
    await page.evaluate("window.__cur.set(1300, 700)")
    async with Rec(page, "email"):
        await glide_to(page, row.first, 800, dx=0.25)
        await asyncio.sleep(0.4)
        await row.first.click()
        await page.wait_for_selector("[data-testid=contact-panel]", timeout=20000)
        await asyncio.sleep(1.4)
        draft = page.locator("[data-testid=draft-editor]")
        if await draft.count():
            await scroll_to(page, "[data-testid=draft-editor]", 140, 1400)
            await asyncio.sleep(0.5)
            await glide_to(page, page.locator("[data-testid=draft-body]").first, 700, dx=0.4, dy=0.3)
            await asyncio.sleep(1.4)
            zh = draft.locator("button", has_text="中文")
            if await zh.count():
                await glide_to(page, zh.first, 650)
                await asyncio.sleep(0.25)
                await zh.first.click()
                await asyncio.sleep(1.8)
            send = page.locator("[data-testid=approve-send]")
            if await send.count():
                b = await send.first.bounding_box()
                if b and b["y"] > H - 140:
                    await scroll_by(page, "[data-testid=draft-editor]", b["y"] - 600, 1300)
                await glide_to(page, send.first, 800)  # hover only, never click
                await asyncio.sleep(1.8)
        reply = page.locator("[data-testid=msg-in]")
        if await reply.count():
            await scroll_to(page, "[data-testid=msg-in]", 200, 1600)
            await asyncio.sleep(0.4)
            chip = page.locator("[data-testid=msg-in] [data-testid=intent-chip]")
            await glide_to(page, chip.first if await chip.count() else reply.first, 800)
            await asyncio.sleep(2.0)


async def clip_meeting(page):
    if not await page.locator("[data-testid=meeting-card]").count():
        row = await open_contact(page, "Saltoki")
        await row.first.click()
        await page.wait_for_selector("[data-testid=contact-panel]", timeout=20000)
        await asyncio.sleep(1.5)
    if not await page.locator("[data-testid=meeting-card]").count():
        print("  meeting: no meeting card")
        return False
    await jump_to(page, "[data-testid=meeting-card]", 700)
    await page.evaluate("window.__cur.set(1400, 900)")
    async with Rec(page, "meeting"):
        await scroll_to(page, "[data-testid=meeting-card]", 260, 1600)
        await asyncio.sleep(0.6)
        card = page.locator("[data-testid=meeting-card]").first
        await glide_to(page, card, 800, dx=0.3, dy=0.35)
        await asyncio.sleep(1.6)
        await glide_to(page, card, 800, dx=0.65, dy=0.55)
        await asyncio.sleep(2.0)


async def clip_rehearsal(page):
    graph = await get_graph(page)
    jp = next((n for n in graph["nodes"] if n["kind"] == "contact" and "葛西" in n["title"]), None)
    if not jp:
        print("  rehearsal: 葛西 not found")
        return False
    await go(page, "/contacts", "[data-testid=page-contacts]", 2.0)
    row = page.locator("[data-testid=contact-row]", has_text="葛西")
    await page.evaluate("window.__cur.set(1300, 600)")
    async with Rec(page, "rehearsal"):
        if await row.count():
            await glide_to(page, row.first, 800, dx=0.25)
            await asyncio.sleep(0.3)
            await row.first.click()
            await page.wait_for_selector("[data-testid=call-rehearse]", timeout=20000)
            await asyncio.sleep(1.0)
            btn = page.locator("[data-testid=call-rehearse]").first
            await glide_to(page, btn, 750)
            await asyncio.sleep(0.4)
            await btn.click()
        else:
            await go(page, f"/contacts?open={jp['id']}&call=rehearsal", None, 0.5)
        await page.wait_for_selector("[data-testid=live-call]", timeout=30000)
        await glide(page, 1700, 900, 1200)
        t0 = time.monotonic()
        while time.monotonic() - t0 < 46:
            # keep the newest line in view
            await page.evaluate("""() => { const l = [...document.querySelectorAll('[data-testid=line-translation]')].pop();
              if (l) { const s = window.__scroller(l); const r = l.getBoundingClientRect(); const top = s === document.scrollingElement ? 0 : s.getBoundingClientRect().top;
                const over = r.bottom - (top + s.clientHeight) + 60; if (over > 0) window.__scrollTo(s, s.scrollTop + over, 700); } }""")
            await asyncio.sleep(1.0)
    end = page.locator("[data-testid=call-end]")
    if await end.count():
        await end.first.click()  # ends the practice call (AI buyer, no phone)
        await asyncio.sleep(2)


async def clip_calls(page):
    await go(page, "/calls", "[data-testid=page-calls]", 3.0)
    rows = page.locator("[data-testid=call-row]")
    if not await rows.count():
        print("  calls: no rows")
        return False
    # prefer a finished call with a summary: try rows until one shows call-summary
    await page.evaluate("window.__cur.set(1400, 700)")
    best = 0
    for i in range(min(await rows.count(), 6)):
        await rows.nth(i).click()
        await asyncio.sleep(2.0)
        t = await page.inner_text("[data-testid=call-detail]") if await page.locator("[data-testid=call-detail]").count() else ""
        ok = await page.locator("[data-testid=call-summary]").count() and "confirm" in t.lower()
        print(f"  call row {i}: summary={bool(ok)} {t[:60]!r}")
        if ok:
            best = i
            break
    await go(page, "/calls", "[data-testid=page-calls]", 2.5)
    rows = page.locator("[data-testid=call-row]")
    async with Rec(page, "calls"):
        pick = rows.nth(best)
        await glide_to(page, pick, 800, dx=0.3)
        await asyncio.sleep(0.4)
        await pick.click()
        await page.wait_for_selector("[data-testid=call-detail]", timeout=20000)
        await asyncio.sleep(1.6)
        for sel in ["[data-testid=call-transcript]", "[data-testid=call-summary]", "text=You need to confirm", "[data-testid=follow-up-note]"]:
            loc = page.locator(sel)
            if await loc.count():
                css = sel if sel.startswith("[") else None
                if css:
                    await scroll_to(page, css, 160, 1500)
                else:
                    await loc.first.scroll_into_view_if_needed()
                await asyncio.sleep(0.4)
                await glide_to(page, loc.first, 750, dx=0.3, dy=0.2)
                await asyncio.sleep(1.4)
        await asyncio.sleep(0.6)


LANDING = {"hero": clip_hero, "learning": clip_learning, "safe": clip_safe, "cta": clip_cta}
APPCLIPS = {"zhihu": clip_zhihu, "playbook": clip_playbook, "discover": clip_discover, "today_zh": clip_today_zh,
            "email": clip_email, "meeting": clip_meeting, "rehearsal": clip_rehearsal, "calls": clip_calls}
ORDER = ["hero", "learning", "zhihu", "playbook", "discover", "today_zh", "email", "meeting", "rehearsal", "calls", "safe", "cta"]


def contact_sheet():
    files = [OUT / f"{n}.mp4" for n in ORDER if (OUT / f"{n}.mp4").exists()]
    tmp = Path(tempfile.mkdtemp())
    thumbs = []
    for i, f in enumerate(files):
        d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)],
                                 capture_output=True, text=True).stdout.strip() or 1)
        t = tmp / f"{i:02d}.jpg"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{d / 2:.2f}", "-i", str(f), "-frames:v", "1",
                        "-vf", f"scale=640:360,drawtext=text='{f.stem}':x=12:y=12:fontsize=26:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=6",
                        str(t)], check=False)
        if not t.exists():
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{d / 2:.2f}", "-i", str(f), "-frames:v", "1",
                            "-vf", "scale=640:360", str(t)], check=True)
        thumbs.append(t)
    if not thumbs:
        return
    cols = 3
    rows = (len(thumbs) + cols - 1) // cols
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "1", "-i", str(tmp / "%02d.jpg"),
                    "-vf", f"tile={cols}x{rows}:padding=8:color=white", "-frames:v", "1", "-q:v", "3",
                    str(OUT / "contact-sheet.jpg")], check=True)
    shutil.rmtree(tmp, ignore_errors=True)
    print("contact-sheet.jpg")


async def main():
    want = sys.argv[1:] or ORDER
    if want == ["sheet"]:
        return contact_sheet()
    OUT.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=["--hide-scrollbars", "--mute-audio", "--use-fake-ui-for-media-stream",
                                                               "--use-fake-device-for-media-stream", "--force-color-profile=srgb"])
        ctx = await browser.new_context(viewport={"width": W, "height": H}, device_scale_factor=1, locale="en-US",
                                        permissions=["microphone"], color_scheme="light")
        await ctx.add_init_script(CURSOR_JS)
        page = await ctx.new_page()
        for name in [n for n in ORDER if n in want and n in LANDING]:
            print(name)
            try:
                await LANDING[name](page)
            except Exception as e:
                print(f"  {name} FAILED: {e}")
        app = [n for n in ORDER if n in want and n in APPCLIPS]
        if app:
            await sign_in(page)
            for name in app:
                print(name)
                try:
                    await APPCLIPS[name](page)
                except Exception as e:
                    print(f"  {name} FAILED: {e}")
        await browser.close()
    contact_sheet()


if __name__ == "__main__":
    asyncio.run(main())
