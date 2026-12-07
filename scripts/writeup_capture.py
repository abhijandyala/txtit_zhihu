"""Chinese-UI stills (2x) and short screencast clips of the live app, for the write-up (docs/submission/writeup-v2/raw).
Guest "Try demo" account only. Never clicks send / approve / invite / phone call. At most one practice call (AI buyer).
Usage: backend/.venv/bin/python scripts/writeup_capture.py [stills] [clips] [rehearsal]"""
import asyncio
import sys
import time
from pathlib import Path

from playwright.async_api import async_playwright

sys.path.insert(0, str(Path(__file__).parent))
import broll_record as br  # noqa: E402  (cursor, screencast recorder, smooth scroll helpers)

RAW = Path(__file__).resolve().parent.parent / "docs/submission/writeup-v2/raw"
VW, VH = 1600, 900
br.OUT, br.W, br.H = RAW, VW, VH
APP = br.APP


async def shot(page, name):
    await page.evaluate("document.getElementById('__cur') && (document.getElementById('__cur').style.display='none')")
    await page.screenshot(path=str(RAW / f"{name}.png"))
    await page.evaluate("document.getElementById('__cur') && (document.getElementById('__cur').style.display='')")
    print("  still", name)


async def go(page, path, sel=None, settle=2.0):
    await page.goto(APP + path, wait_until="networkidle", timeout=60000)
    if sel:
        await page.wait_for_selector(sel, timeout=45000)
    await asyncio.sleep(settle)


async def landing(page, want):
    await go(page, "/", "[data-testid=try-demo-button]", 1.0)
    await page.click("[data-testid=landing-lang-zh]")
    await asyncio.sleep(1.5)
    if "stills" in want:
        await shot(page, "hero")
    if "clips" in want:  # the learning film, in Chinese
        await page.evaluate("document.getElementById('learning').scrollIntoView(); window.scrollBy(0, 150)")
        await page.evaluate("window.__cur.set(1500, 820)")
        async with br.Rec(page, "learning_zh"):
            await asyncio.sleep(24)


async def sign_in(page):
    await page.evaluate("localStorage.setItem('bridge.tour.done', '1'); localStorage.setItem('bridge.lang', 'zh')")
    await page.click("[data-testid=try-demo-button]")
    await page.wait_for_url("**/today", timeout=60000)
    await page.wait_for_selector("[data-testid=page-today]", timeout=45000)
    await page.evaluate("localStorage.setItem('bridge.lang', 'zh')")
    await asyncio.sleep(2)


async def japan(page):
    await go(page, "/discover", "[data-testid=page-discover]", 2.5)
    b = page.locator("[data-testid=page-discover] button").filter(has_text="日本")
    if not await b.count():
        b = page.locator("[data-testid=page-discover] button").filter(has_text="Japan")
    if await b.count():
        await b.first.click()
        await page.wait_for_selector("[data-testid=match-1]", timeout=30000)
        await asyncio.sleep(3)


async def app_stills(page, want):
    await go(page, "/today", "[data-testid=page-today]", 3.0)
    await shot(page, "today")

    await japan(page)
    await shot(page, "discover")
    if await page.locator("[data-testid=zhihu-lens]").count():
        await br.jump_to(page, "[data-testid=zhihu-lens]", 70)
        await asyncio.sleep(1)
        await shot(page, "zhihu")
        if "clips" in want:
            await br.jump_to(page, "[data-testid=zhihu-lens]", 250)
            await page.evaluate("window.__cur.set(1300, 700)")
            async with br.Rec(page, "zhihu_zh"):
                rows = page.locator("[data-testid=zhihu-lens] li")
                for i in range(min(await rows.count(), 3)):
                    b = await rows.nth(i).bounding_box()
                    if b and b["y"] + b["height"] > VH - 100:
                        await br.scroll_by(page, "[data-testid=zhihu-lens]", b["y"] - 260, 1300)
                        await asyncio.sleep(0.3)
                    await br.glide_to(page, rows.nth(i), 650, dx=0.3, dy=0.4)
                    await asyncio.sleep(1.3)
    card = page.locator("[data-testid=match-1]")
    if await card.count():
        await br.jump_to(page, "[data-testid=match-1]", 60)
        await asyncio.sleep(1)
        await shot(page, "match")

    # playbook: open a lesson that cites Zhihu
    await go(page, "/playbook", "[data-testid=playbook-graph] canvas", 9.0)
    await shot(page, "playbook")
    graph = await br.get_graph(page)
    lessons = [n for n in graph["nodes"] if n["kind"] in ("lesson", "insight", "rule")]
    zh = [n for n in lessons if "zhihu" in str(n).lower() or "知乎" in str(n)]
    target = (zh or lessons or [None])[0]
    if target:
        await go(page, f"/playbook?node={target['id']}", "[data-testid=playbook-graph] canvas", 6.0)
        if not await page.locator("[data-testid=node-panel]").count():
            pts = await page.evaluate("""(id) => {
              const box = document.querySelector('[data-testid=playbook-graph]');
              const key = Object.keys(box).find(k => k.startsWith('__reactFiber'));
              let fg = null, nodes = null;
              const walk = n => { for (; n; n = n.sibling) { if (n.ref && n.ref.current && n.ref.current.graph2ScreenCoords) { fg = n.ref.current; nodes = n.memoizedProps.graphData.nodes; return; } walk(n.child); if (fg) return; } };
              walk(box[key].child);
              if (!fg) return null;
              const r = box.getBoundingClientRect(); const n = nodes.find(x => x.id === id); if (!n) return null;
              const p = fg.graph2ScreenCoords(n.x, n.y); return {x: p.x + r.left, y: p.y + r.top};
            }""", target["id"])
            if pts:
                await page.mouse.click(pts["x"], pts["y"])
                await asyncio.sleep(2)
        if await page.locator("[data-testid=node-panel]").count():
            await shot(page, "lesson")

    # email draft with the Chinese view (view toggle only; never send)
    await go(page, "/contacts", "[data-testid=page-contacts]", 2.5)
    row = page.locator("[data-testid=contact-row]", has_text="Saltoki")
    if not await row.count():
        row = page.locator("[data-testid=contact-row-compact]", has_text="Saltoki")
    if await row.count():
        await row.first.click()
        await page.wait_for_selector("[data-testid=contact-panel]", timeout=20000)
        await asyncio.sleep(1.5)
        if await page.locator("[data-testid=draft-editor]").count():
            await br.jump_to(page, "[data-testid=draft-editor]", 90)
            await asyncio.sleep(1)
            await shot(page, "email")
        if await page.locator("[data-testid=meeting-card]").count():
            await br.jump_to(page, "[data-testid=meeting-card]", 200)
            await asyncio.sleep(1)
            await shot(page, "meeting")

    # a finished call with transcript + translation + summary
    await go(page, "/calls", "[data-testid=page-calls]", 3.0)
    rows = page.locator("[data-testid=call-row]")
    for i in range(min(await rows.count(), 6)):
        await rows.nth(i).click()
        await asyncio.sleep(2.0)
        if await page.locator("[data-testid=call-summary]").count():
            break
    if await page.locator("[data-testid=call-detail]").count():
        await shot(page, "call_detail")
        if await page.locator("[data-testid=call-transcript]").count():
            await br.jump_to(page, "[data-testid=call-transcript]", 80)
            await asyncio.sleep(1)
            await shot(page, "call_transcript")


async def lesson(page):
    """Open a Zhihu-sourced lesson in the playbook by clicking its node (positions read from the graph instance)."""
    await go(page, "/playbook", "[data-testid=playbook-graph] canvas", 9.0)
    graph = await br.get_graph(page)
    ids = [n["id"] for n in graph["nodes"] if n["kind"] in ("lesson", "insight", "rule") and ("zhihu" in str(n).lower() or "知乎" in str(n))]
    ids += [n["id"] for n in graph["nodes"] if n["kind"] in ("lesson", "insight", "rule")]
    pts = await page.evaluate("""() => {
      const box = document.querySelector('[data-testid=playbook-graph]');
      const key = Object.keys(box).find(k => k.startsWith('__reactFiber'));
      let fg = null, nodes = null;
      const walk = n => { for (; n; n = n.sibling) { if (n.ref && n.ref.current && n.ref.current.graph2ScreenCoords) { fg = n.ref.current; nodes = n.memoizedProps.graphData.nodes; return; } walk(n.child); if (fg) return; } };
      walk(box[key].child);
      if (!fg) return null;
      const r = box.getBoundingClientRect();
      return nodes.map(n => { const p = fg.graph2ScreenCoords(n.x, n.y); return {id: n.id, x: p.x + r.left, y: p.y + r.top}; })
        .filter(p => p.x > r.left + 30 && p.x < r.right - 30 && p.y > r.top + 30 && p.y < r.bottom - 30);
    }""")
    if not pts:
        print("  lesson: graph not found")
        return
    where = {p["id"]: p for p in pts}
    for i in ids:
        if i in where:
            await page.mouse.click(where[i]["x"], where[i]["y"])
            await asyncio.sleep(2.0)
            if await page.locator("[data-testid=node-panel]").count():
                txt = await page.inner_text("[data-testid=node-panel]")
                await shot(page, "lesson")
                print("  lesson panel:", txt[:80].replace("\n", " "))
                if "知乎" in txt:
                    return


async def rehearsal(page):
    await go(page, "/contacts", "[data-testid=page-contacts]", 2.0)
    row = page.locator("[data-testid=contact-row]", has_text="葛西")
    if not await row.count():
        print("  rehearsal: contact not found")
        return
    await row.first.click()
    await page.wait_for_selector("[data-testid=call-rehearse]", timeout=20000)
    await asyncio.sleep(1.0)
    await page.evaluate("window.__cur.set(1450, 760)")
    await page.locator("[data-testid=call-rehearse]").first.click()  # practice call with an AI buyer (no phone)
    await page.wait_for_selector("[data-testid=live-call]", timeout=30000)
    async with br.Rec(page, "rehearsal_zh"):
        t0 = time.monotonic()
        snapped = 0
        while time.monotonic() - t0 < 40:
            await page.evaluate("""() => { const l = [...document.querySelectorAll('[data-testid=line-translation]')].pop();
              if (l) { const s = window.__scroller(l); const r = l.getBoundingClientRect(); const top = s === document.scrollingElement ? 0 : s.getBoundingClientRect().top;
                const over = r.bottom - (top + s.clientHeight) + 60; if (over > 0) window.__scrollTo(s, s.scrollTop + over, 700); } }""")
            n = await page.locator("[data-testid=line-translation]").count()
            if n >= 3 and not snapped:
                await shot(page, "live_call")
                snapped = 1
            await asyncio.sleep(1.0)
    if not snapped:
        await shot(page, "live_call")
    end = page.locator("[data-testid=call-end]")
    if await end.count():
        await end.first.click()  # ends the practice call
        await asyncio.sleep(2)


async def main():
    want = set(sys.argv[1:] or ["stills", "clips"])
    RAW.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=["--hide-scrollbars", "--mute-audio", "--use-fake-ui-for-media-stream",
                                                               "--use-fake-device-for-media-stream", "--force-color-profile=srgb"])
        ctx = await browser.new_context(viewport={"width": VW, "height": VH}, device_scale_factor=2, locale="zh-CN",
                                        permissions=["microphone"], color_scheme="light")
        await ctx.add_init_script(br.CURSOR_JS)
        page = await ctx.new_page()
        await landing(page, want)
        await sign_in(page)
        if "stills" in want or "clips" in want:
            await app_stills(page, want)
        if "lesson" in want:
            await lesson(page)
        if "rehearsal" in want:
            await rehearsal(page)
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
