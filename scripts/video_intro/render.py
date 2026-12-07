"""Render intro.html frame by frame (deterministic render(t)) into a 1080p60 H.264 file.
Usage: render.py OUT.mp4 [--frames a,b,c]  (frames: only save those frame numbers as PNGs for review)"""
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).parent
FPS = 60
out = Path(sys.argv[1])
only = [int(x) for x in sys.argv[sys.argv.index("--frames") + 1].split(",")] if "--frames" in sys.argv else None

with sync_playwright() as p:
    b = p.chromium.launch(args=["--allow-file-access-from-files", "--force-color-profile=srgb"])
    pg = b.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
    pg.goto((HERE / "intro.html").as_uri())
    pg.wait_for_function("document.fonts.ready.then(() => true)")
    pg.evaluate("document.fonts.load('500 40px Geist')")
    pg.wait_for_timeout(400)
    total = pg.evaluate("window.TOTAL")
    n = int(round(total * FPS))
    if only:
        for f in only:
            pg.evaluate(f"render({f / FPS})")
            pg.screenshot(path=str(HERE / f"chk_{f:04d}.png"))
        print("saved", len(only))
    else:
        enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "png", "-i", "-",
                                "-c:v", "libx264", "-preset", "slow", "-crf", "14", "-pix_fmt", "yuv420p", "-r", str(FPS), str(out)],
                               stdin=subprocess.PIPE)
        for f in range(n):
            pg.evaluate(f"render({f / FPS})")
            enc.stdin.write(pg.screenshot(type="png"))
        enc.stdin.close(); enc.wait()
        print("wrote", out, n, "frames")
    b.close()
