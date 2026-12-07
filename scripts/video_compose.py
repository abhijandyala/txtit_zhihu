# Copy of the compositor used for docs/video/txtit-demo-v2.mp4. It runs from the folder holding shots2.json,
# phrases.json (narration word timings, Whisper, snapped to silences), Geist/GeistMono TTFs converted from
# frontend/node_modules/@fontsource-variable, and a venv with pillow. Shot list: docs/video/shots.json (from scripts/video_shots.py).
"""Txtit demo video, v2 compositor.
Usage: venv/bin/python compose2.py OUT.mp4 [--from SEC --to SEC]   (a range renders a preview)

Layers, bottom to top:
  1. picture: talking head (rough cut), app-window sections, or a plain background for type cards
     - app window: a browser frame with layered shadow on #EDEFF2 + vermilion glow; it tilts in from ~18°
       (perspective, 40 frames, expo-out) at the start of a section and pushes in 1.00→1.025 across the section;
       punch-ins zoom into a region of the clip in 14 frames (sub-pixel, via perspective) and keep drifting slowly
  2. graphics, drawn per frame with PIL in Geist: kinetic type cards (word-by-word on the narration's timing,
     vermilion→charcoal sweep), captions, section titles, the time-zone card, the AI-disclosure marquee, labels
Audio: the rough cut, untouched."""
import json
import math
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

S = Path(__file__).parent
ROOT = Path("/Users/abhijandyala/Desktop/Zhihu Hackathon")
ROUGH = ROOT / "docs/video/txtit-demo-rough.mp4"
BROLL = ROOT / "docs/video/broll"
W, H, FPS = 1920, 1080, 60
INK, FOG, SEAL, WHITE, BODY, MUTE = (39, 41, 45), (237, 239, 242), (212, 64, 29), (255, 255, 255), (80, 87, 97), (138, 144, 153)
NIGHT = (18, 19, 21)
GEIST = {w: str(S / f"Geist-{w}.ttf") for w in (400, 500, 600, 700)}
MONO = str(S / "GeistMono-500.ttf")
CJK = "/System/Library/Fonts/Hiragino Sans GB.ttc"
KOR = "/System/Library/Fonts/AppleSDGothicNeo.ttc"
UNI = "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"

args = sys.argv[1:]
OUT = Path(args[0])
T0 = float(args[args.index("--from") + 1]) if "--from" in args else 0.0
T1 = float(args[args.index("--to") + 1]) if "--to" in args else None
SHOTS = json.loads((S / "shots2.json").read_text())
DUR = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(ROUGH)],
                           capture_output=True, text=True).stdout)
T1 = min(T1 or DUR, DUR)
SHOTS[-1]["b"] = max(SHOTS[-1]["b"], DUR)
fr = lambda t: int(round(t * FPS))

# window geometry
WIN_X, WIN_Y, WIN_W, BAR = 240, 100, 1440, 44
CARD_W, CARD_H = 1440, 810
PAD = 140                                   # transparent margin around the window (room for shadow + tilt)
LAY_W, LAY_H = WIN_W + 2 * PAD, BAR + CARD_H + 2 * PAD     # 1720 x 1134
LAY_X, LAY_Y = WIN_X - PAD, WIN_Y - PAD                     # 100, -40
RADIUS = 20
ENTER = 40                                  # frames for the tilt-in
PUSH = 0.025                                # push-in across a window section
ZOOM_F = 14                                 # frames for a punch-in zoom
DRIFT = 0.035                               # slow extra zoom while a punch-in holds
FACE = 196


def expo(x):
    x = max(0.0, min(1.0, x))
    return 1.0 if x >= 1 else 1 - 2 ** (-10 * x)


def mix(c1, c2, k):
    return tuple(int(round(a + (b - a) * k)) for a, b in zip(c1, c2))


# ---------------- static assets ----------------
def assets():
    bg = Image.new("RGBA", (W, H), (*FOG, 255))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((-700, 420, 1100, 1900), fill=(*SEAL, 46))
    bg = Image.alpha_composite(bg, glow.filter(ImageFilter.GaussianBlur(220)))
    bg.convert("RGB").save(S / "bg_plain.png")

    lay = Image.new("RGBA", (LAY_W, LAY_H), (0, 0, 0, 0))
    x0, y0, x1, y1 = PAD, PAD, PAD + WIN_W, PAD + BAR + CARD_H
    for dy, blur, col, a in ((2, 3, INK, 16), (24, 26, INK, 46), (60, 60, SEAL, 30)):
        sh = Image.new("RGBA", (LAY_W, LAY_H), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle((x0 + 12, y0 + dy, x1 - 12, y1 + dy), RADIUS, fill=(*col, a))
        lay = Image.alpha_composite(lay, sh.filter(ImageFilter.GaussianBlur(blur)))
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle((x0, y0, x1, y1), RADIUS, fill=(247, 248, 250, 255), outline=(*INK, 26))
    for i in range(3):
        d.ellipse((x0 + 22 + i * 20, y0 + 16, x0 + 34 + i * 20, y0 + 28), fill=(217, 220, 225, 255))
    url = "txtit.up.railway.app"
    f = ImageFont.truetype(GEIST[500], 17)
    uw = f.getlength(url)
    cx = LAY_W / 2
    d.rounded_rectangle((cx - uw / 2 - 18, y0 + 9, cx + uw / 2 + 18, y0 + 35), 8, fill=(236, 238, 241, 255))
    d.text((cx - uw / 2, y0 + 12), url, font=f, fill=(*BODY, 255))
    d.line((x0, y0 + BAR - 1, x1, y0 + BAR - 1), fill=(*INK, 20))
    lay.save(S / "winbase.png")

    m = Image.new("L", (CARD_W * 2, CARD_H * 2), 0)  # footage: square top, rounded bottom corners
    ImageDraw.Draw(m).rounded_rectangle((0, -RADIUS * 4, CARD_W * 2 - 1, CARD_H * 2 - 1), RADIUS * 2, fill=255)
    m.resize((CARD_W, CARD_H), Image.LANCZOS).save(S / "mask_card.png")

    m = Image.new("L", (FACE * 4, FACE * 4), 0)
    ImageDraw.Draw(m).ellipse((0, 0, FACE * 4 - 1, FACE * 4 - 1), fill=255)
    m.resize((FACE, FACE), Image.LANCZOS).save(S / "mask_face.png")
    ring = Image.new("RGBA", ((FACE + 40) * 4, (FACE + 40) * 4), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    o = 20 * 4
    rd.ellipse((o - 4 * 4, o - 4 * 4, o + FACE * 4 + 4 * 4, o + FACE * 4 + 4 * 4), outline=(255, 255, 255, 255), width=5 * 4)
    ring = ring.resize((FACE + 40, FACE + 40), Image.LANCZOS)
    sh = Image.new("RGBA", ring.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse((16, 22, 24 + FACE, 30 + FACE), fill=(20, 22, 26, 70))
    ring = Image.alpha_composite(sh.filter(ImageFilter.GaussianBlur(9)), ring)
    ring.save(S / "face_ring.png")

    arc = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(arc).ellipse((-300, 860, W + 300, 1900), fill=(242, 160, 130, 150))
    ImageDraw.Draw(arc).ellipse((200, 960, W - 200, 1800), fill=(*SEAL, 120))
    arc.filter(ImageFilter.GaussianBlur(120)).save(S / "arc.png")


# ---------------- picture segments ----------------
ENC = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", "-r", str(FPS), "-an"]


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        print(r.stderr[-3000:])
        raise SystemExit(f"ffmpeg failed: {' '.join(cmd[:8])}")


def seg_head(i, a, b, zoom):
    n = fr(b) - fr(a)
    cw, ch = int(W / zoom) // 2 * 2, int(H / zoom) // 2 * 2
    cx, cy = (W - cw) // 2, int((H - ch) * 0.30)  # keep the face high in frame when punched in
    vf = f"crop={cw}:{ch}:{cx}:{cy},scale={W}:{H}:flags=lanczos" if zoom > 1 else "null"
    out = S / f"seg_{i:03d}.mp4"
    run(["ffmpeg", "-v", "error", "-y", "-ss", f"{fr(a) / FPS:.4f}", "-i", str(ROUGH), "-vf", vf, "-frames:v", str(n), *ENC, str(out)])
    return out


def seg_still(i, a, b, image=None, color=None):
    n = fr(b) - fr(a)
    out = S / f"seg_{i:03d}.mp4"
    src = ["-loop", "1", "-framerate", str(FPS), "-i", str(image)] if image else \
        ["-f", "lavfi", "-i", f"color=c=0x{color}:s={W}x{H}:r={FPS}"]
    run(["ffmpeg", "-v", "error", "-y", *src, "-frames:v", str(n), *ENC, str(out)])
    return out


def rect_expr(r0, r1, n, animate, drift):
    """Source rect per frame ('in'): zoom from r0 to r1 in ZOOM_F frames (expo-out), then a slow drift-in."""
    z = f"(1-pow(2,-10*min(1,in/{ZOOM_F})))" if animate else "1"
    dz = f"(1-{drift}*in/{max(n, 1)})"
    out = {}
    for k_, i in (("x", 0), ("y", 1), ("w", 2), ("h", 3)):
        out[k_] = f"({r0[i]}+({r1[i]}-{r0[i]})*{z})"
    cx = f"({out['x']}+{out['w']}/2)"
    cy = f"({out['y']}+{out['h']}/2)"
    w = f"({out['w']}*{dz})"
    h = f"({out['h']}*{dz})"
    return f"({cx}-{w}/2)", f"({cy}-{h}/2)", w, h


def foot(i, j, shot, a, b, prev_rect):
    """One shot's footage for the window: 1440x810, exact frame count."""
    n = fr(b) - fr(a)
    off = shot.get("start", 0) + (a - shot["a"]) * shot.get("speed", 1.0)
    speed = shot.get("speed", 1.0)
    full = [0, 0, 1920, 1080]
    r1 = shot.get("crop") or full
    animate = prev_rect is not None and prev_rect != r1 and shot.get("crop") is not None and a == shot["a"]
    r0 = prev_rect if animate else r1
    vf = [f"setpts=(PTS-STARTPTS)/{speed}", f"fps={FPS}"]
    if r1 != full or animate:
        x, y, w, h = rect_expr(r0, r1, n, animate, DRIFT if shot.get("crop") else 0)
        vf.append(f"perspective=x0='{x}':y0='{y}':x1='{x}+{w}':y1='{y}':x2='{x}':y2='{y}+{h}':x3='{x}+{w}':y3='{y}+{h}'"
                  f":sense=source:eval=frame:interpolation=cubic")
    vf += [f"scale={CARD_W}:{CARD_H}:flags=lanczos", "tpad=stop_mode=clone:stop_duration=60"]
    out = S / f"foot_{i:03d}_{j:02d}.mp4"
    run(["ffmpeg", "-v", "error", "-y", "-ss", f"{off:.3f}", "-i", str(BROLL / shot["clip"]), "-vf", ",".join(vf),
         "-frames:v", str(n), *ENC, str(out)])
    return out, r1


def seg_window(i, a, b, shots, enter, face):
    """A whole window section (one or more broll shots), tilt-in at the start if `enter`, push-in throughout."""
    n = fr(b) - fr(a)
    parts, prev = [], None
    for j, s in enumerate(shots):
        sa, sb = max(s["a"], a), min(s["b"], b)
        p, prev = foot(i, j, s, sa, sb, prev if s.get("clip") == shots[j - 1].get("clip") or j == 0 else None)
        parts.append(p)
    lst = S / f"foot_{i:03d}.txt"
    lst.write_text("".join(f"file '{p}'\n" for p in parts))
    footage = S / f"foot_{i:03d}.mp4"
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(footage)])

    cx, cy = LAY_W / 2, LAY_H / 2
    k = f"(1-pow(2,-10*min(1,in/{ENTER})))" if enter else "1"
    s_ = f"((0.92+0.08*{k})*(1+{PUSH}*in/{n}))"
    p_ = f"(1-{k})"
    x0 = f"{cx}-{cx}*{s_}*(1-0.10*{p_})"
    x1 = f"{cx}+{cx}*{s_}*(1-0.10*{p_})"
    yt = f"{cy}-{cy}*{s_}*(1-0.14*{p_})"
    x2 = f"{cx}-{cx}*{s_}"
    x3 = f"{cx}+{cx}*{s_}"
    yb = f"{cy}+{cy}*{s_}"
    persp = (f"perspective=x0='{x0}':y0='{yt}':x1='{x1}':y1='{yt}':x2='{x2}':y2='{yb}':x3='{x3}':y3='{yb}'"
             f":sense=destination:eval=frame:interpolation=cubic")
    ypos = f"{LAY_Y}+110*pow(2,-10*min(1,t/{ENTER / FPS:.4f}))" if enter else f"{LAY_Y}"
    g = [f"[2:v]format=rgba[ft]", f"[3:v]format=gray[mk]", f"[ft][mk]alphamerge[fm]",
         f"[1:v]format=rgba[wb]", f"[wb][fm]overlay={PAD}:{PAD + BAR}:shortest=1,format=yuva444p,{persp}"
         + (f",fade=t=in:st=0:d={ENTER / FPS * 0.6:.3f}:alpha=1" if enter else "") + "[wp]",
         f"[0:v]format=rgba[bg]", f"[bg][wp]overlay=x={LAY_X}:y='{ypos}':eval=frame:shortest=1[v0]"]
    inputs = ["-loop", "1", "-framerate", str(FPS), "-i", str(S / "bg_plain.png"),
              "-loop", "1", "-framerate", str(FPS), "-i", str(S / "winbase.png"),
              "-i", str(footage),
              "-loop", "1", "-framerate", str(FPS), "-i", str(S / "mask_card.png")]
    last = "v0"
    if face:
        fx, fy = W - FACE - 30, H - FACE - 30
        inputs += ["-ss", f"{fr(a) / FPS:.4f}", "-i", str(ROUGH),
                   "-loop", "1", "-framerate", str(FPS), "-i", str(S / "mask_face.png"),
                   "-loop", "1", "-framerate", str(FPS), "-i", str(S / "face_ring.png")]
        fa = f"min(1,t/{0.35})" if enter else "1"
        g += [f"[4:v]crop=760:760:580:0,scale={FACE}:{FACE}:flags=lanczos,format=rgba[f]", "[5:v]format=gray[fmk]",
              "[f][fmk]alphamerge[fc]", f"[{last}][6:v]overlay={fx - 20}:{fy - 20}:shortest=1[v1]",
              f"[v1][fc]overlay={fx}:{fy}:shortest=1[v2]"]
        last = "v2"
    (S / f"win_{i:03d}.txt").write_text(";".join(g))
    out = S / f"seg_{i:03d}.mp4"
    run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex_script", str(S / f"win_{i:03d}.txt"), "-map", f"[{last}]",
         "-frames:v", str(n), *ENC, str(out)])
    return out


# ---------------- graphics (per frame, PIL) ----------------
PHRASES = json.loads((S / "phrases.json").read_text())
WORDS = [w for p in PHRASES for w in p["words"]]
_FONTS = {}


def font(path, size, index=0):
    k = (path, size, index)
    if k not in _FONTS:
        _FONTS[k] = ImageFont.truetype(path, size, index=index)
    return _FONTS[k]


def g(w, size):
    return font(GEIST[w], size)


def norm(s):
    return "".join(ch for ch in s.lower() if ch.isalnum() or ch == "'")


KEY = {"txtit", "learns", "zhihu", "zhida", "lesson", "stronger", "confirmed", "better", "sleep", "approval", "stop",
       "playbook", "obsidian", "abroad", "world", "real", "translation"}


def shot_at(t):
    for s in SHOTS:
        if s["a"] <= t < s["b"]:
            return s
    return SHOTS[-1]


def section_start(shot):
    """Start of the window section a broll shot belongs to."""
    i = SHOTS.index(shot)
    while i > 0 and SHOTS[i - 1]["kind"] == "broll":
        i -= 1
    return SHOTS[i]["a"]


_TILES = {}


def word_tile(text, fnt, col, alpha, blur, scale):
    """A word rendered on its own transparent tile (cached when settled)."""
    key = (text, id(fnt), col, alpha) if blur == 0 and scale == 1 else None
    if key and key in _TILES:
        return _TILES[key]
    asc, desc = fnt.getmetrics()
    pad = 30
    w = int(fnt.getlength(text)) + pad * 2
    h = asc + desc + pad * 2
    tile = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(tile).text((pad, pad), text, font=fnt, fill=(*col, alpha))
    if blur > 0.3:
        tile = tile.filter(ImageFilter.GaussianBlur(blur))
    if abs(scale - 1) > 0.004:
        tile = tile.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.BILINEAR)
    if key:
        _TILES[key] = tile
    return tile


def place_word(img, text, fnt, x, ybase, dt, col_from, col_to, keep_accent, hero=False, alpha_mul=1.0):
    """Word entrance: fade, rise 24 px, blur, scale 1.15→1 over 10 frames (hero: 2.0→1 over 36); colour sweep after 12 f."""
    if dt < 0:
        return
    dur = (36 if hero else 10) / FPS
    k = expo(dt / dur)
    sweep = 0.0 if keep_accent else max(0.0, min(1.0, (dt - 12 / FPS) / (18 / FPS)))
    col = mix(col_from, col_to, sweep)
    s0, b0 = (2.0, 10) if hero else (1.15, 6)
    sc = s0 - (s0 - 1) * k
    tile = word_tile(text, fnt, col, int(255 * k * alpha_mul), b0 * (1 - k), sc)
    asc, _ = fnt.getmetrics()
    wd = fnt.getlength(text)
    cx = x + wd / 2
    cy = ybase - asc / 2 + 24 * (1 - k)
    img.alpha_composite(tile, (int(round(cx - tile.width / 2)), int(round(cy - tile.height / 2))))


def draw_caption(img, t, shot):
    if shot.get("nocap") or shot["kind"] in ("kinetic", "card"):
        return
    p = next((p for p in PHRASES if p["s"] - 0.04 <= t < max(p["e"] + 0.15, p["s"] + 0.6)), None)
    if not p:
        return
    light = shot["kind"] in ("broll", "marquee")
    size = 44 if light else 52
    f = g(500 if light else 600, size)
    words = [w["w"] for w in p["words"]]
    space = f.getlength(" ")
    widths = [f.getlength(w) for w in words]
    total = sum(widths) + space * (len(words) - 1)
    x = (W - total) / 2
    ybase = 1030 if light else 990  # baseline
    if not light:
        k0 = expo((t - p["s"]) / (10 / FPS))
        asc, _ = f.getmetrics()
        plate = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(plate).rounded_rectangle((x - 28, ybase - asc - 16, x + total + 28, ybase + 22), 18,
                                                fill=(18, 19, 22, int(150 * k0)))
        img.alpha_composite(plate)
    base, accent = (INK, SEAL) if light else (WHITE, (255, 140, 108))
    for w, wd, wo in zip(words, widths, p["words"]):
        key = norm(w) in KEY
        place_word(img, w, f, x, ybase, t - (wo["s"] - 0.03), accent, base, key)
        x += wd + space


SFNS = "/System/Library/Fonts/SFNS.ttf"


def text_fb(d, x, y, text, fnt, fill):
    """Draw text whose font lacks '→' (Geist): the arrow comes from SF, on the same baseline. Returns the width."""
    asc, _ = fnt.getmetrics()
    base = y + asc
    x0 = x
    for i, part in enumerate(text.split("→")):
        if i:
            af = font(SFNS, int(fnt.size * 0.95))
            d.text((x, base), "→", font=af, fill=fill, anchor="ls")
            x += af.getlength("→")
        if part:
            d.text((x, base), part, font=fnt, fill=fill, anchor="ls")
            x += fnt.getlength(part)
    return x - x0


def draw_title(img, t, shot):
    if shot["kind"] != "broll" or not shot.get("title"):
        return
    a0 = section_start(shot)
    prev = SHOTS[SHOTS.index(shot) - 1]
    changed = prev["kind"] != "broll" or prev.get("title") != shot["title"] or prev.get("sub") != shot.get("sub")
    ta = shot["a"] if changed else a0
    k = expo((t - ta) / (24 / FPS))
    x, y = WIN_X, 30 + (1 - k) * 14
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((x, y + 12, x + 8, y + 40), 3, fill=(*SEAL, int(255 * k)))
    f = g(600, 38)
    tw = text_fb(d, x + 22, y, shot["title"], f, (*INK, int(255 * k)))
    if shot.get("sub"):
        fs = g(500, 24)
        text_fb(d, x + 22 + tw + 18, y + 12, shot["sub"], fs, (*BODY, int(255 * k)))


def match_tokens(shot):
    """Each displayed word -> its narration time (searching forward from the shot start)."""
    if "_tok" in shot:
        return shot["_tok"]
    idx = next((i for i, w in enumerate(WORDS) if w["s"] >= shot["a"] - 0.6), len(WORDS))
    out = []
    for line, size in shot["lines"]:
        row = []
        for tok in line.split():
            t = None
            for j in range(idx, len(WORDS)):
                if WORDS[j]["s"] > shot["b"] + 0.3:
                    break
                if norm(WORDS[j]["w"]) == norm(tok):
                    t, idx = WORDS[j]["s"], j + 1
                    break
            row.append((tok, t if t is not None else shot["a"] + 0.05))
        out.append((row, size))
    if out and out[0][0]:  # never open a card on an empty frame: the first word is there from the cut
        w0, t0 = out[0][0][0]
        out[0][0][0] = (w0, min(t0, shot["a"] + 0.02))
    shot["_tok"] = out
    return out


def draw_kinetic(img, t, shot):
    rows = match_tokens(shot)
    keys = set(shot.get("key", []))
    sizes = []
    for row, size in rows:  # shrink a line that would not fit
        f = g(500, size)
        wd = sum(f.getlength(w) for w, _ in row) + f.getlength(" ") * (len(row) - 1)
        if wd > 1640:
            size = int(size * 1640 / wd)
        sizes.append(size)
    heights = [s * 1.18 for s in sizes]
    total = sum(heights)
    y = H / 2 - total / 2 - H * 0.025
    for (row, _), size, hh in zip(rows, sizes, heights):
        f = g(500, size)
        space = f.getlength(" ") * 0.95
        widths = [f.getlength(w) for w, _ in row]
        x = (W - sum(widths) - space * (len(row) - 1)) / 2
        asc, _ = f.getmetrics()
        base = y + asc * 0.95
        for (w, tw), wd in zip(row, widths):
            hero = size >= 150
            place_word(img, w, f, x, base, t - (tw - 0.04), SEAL, INK, norm(w) in {norm(k) for k in keys}, hero)
            if hero and 0 <= t - tw < 0.4:
                burst(img, x + wd / 2, base - asc / 2, t - tw)
            x += wd + space
        y += hh


def burst(img, cx, cy, dt):
    """6-10 tiny glyphs shooting out from a hero word (spec: glyph burst)."""
    d = ImageDraw.Draw(img)
    f = font(MONO, 32)
    k = expo(dt / (20 / FPS))
    fade = 1 - max(0.0, (dt - 12 / FPS) / (12 / FPS))
    for i, ch in enumerate("*/<>+*/<"):
        ang = i / 8 * 2 * math.pi + 0.4
        r = 140 + 130 * k
        x, y = cx + math.cos(ang) * r * 1.5, cy + math.sin(ang) * r * 0.8
        col = SEAL if i % 2 else INK
        d.text((x, y), ch, font=f, fill=(*col, int(200 * max(0, fade) * min(1, dt * 30))))


def draw_card(img, t, shot):
    k = expo((t - shot["a"]) / 0.6)
    if shot.get("arc"):
        a = ARC.copy()
        a.putalpha(a.getchannel("A").point(lambda v: int(v * k)))
        img.alpha_composite(a)
    d = ImageDraw.Draw(img)
    lines = shot.get("lines", [])
    y = H / 2 - 40 + (1 - k) * 18
    if shot.get("logo"):  # the T mark (shared.jsx T_PATH, corners squared)
        sc = 0.30
        pts = [(0, 0), (413, 0), (413, 128), (282, 128), (282, 309), (196, 396), (132, 396), (132, 128), (0, 128)]
        ox, oy = W / 2 - 413 * sc / 2, y - 396 * sc - 40
        d.polygon([(ox + px * sc, oy + py * sc) for px, py in pts], fill=(*SEAL, int(255 * k)))
    for i, (txt, col) in enumerate(lines):
        kk = expo((t - shot["a"] - 0.15 * (i + 1)) / 0.5)
        c = SEAL if col == "seal" else WHITE
        fw = g(600, 120) if i == 0 else g(500, 46)
        tw = fw.getlength(txt)
        d.text(((W - tw) / 2, y + (1 - kk) * 16), txt, font=fw, fill=(*c, int(255 * kk)))
        y += 150 if i == 0 else 64


def word_time(tok, a, b):
    for w in WORDS:
        if a - 0.3 <= w["s"] <= b and norm(w["w"]) == norm(tok):
            return w["s"]
    return a


def draw_tz(img, t, shot):
    a, b = shot["a"], shot["b"]
    k = expo((t - a) / (30 / FPS))
    d = ImageDraw.Draw(img)
    left = int(-W / 2 * (1 - k))
    d.rectangle((left, 0, left + W // 2, H), fill=(*NIGHT, 255))
    mono = font(MONO, 30)
    big = g(500, 220)

    def item(x_center, label, time_txt, t_time, t_label, dark):
        col = WHITE if dark else INK
        sub = (150, 156, 165) if dark else BODY
        kt = expo((t - t_time) / (14 / FPS)) if t >= t_time else 0
        if kt > 0:
            tw = big.getlength(time_txt)
            tile = word_tile(time_txt, big, col, int(255 * kt), 8 * (1 - kt), 1.12 - 0.12 * kt)
            img.alpha_composite(tile, (int(x_center - tile.width / 2), int(H / 2 - 150 + 24 * (1 - kt) - tile.height / 2 + 60)))
        kl = expo((t - t_label) / (12 / FPS)) if t >= t_label else 0
        if kl > 0:
            lw = mono.getlength(label)
            d.text((x_center - lw / 2, H / 2 + 110 + 12 * (1 - kl)), label, font=mono, fill=(*sub, int(255 * kl)))

    item(W * 0.25 + left / 2 + left / 2, "SHENZHEN  ·  CHINA", "00:00", word_time("midnight", a, b), word_time("Shenzhen,", a, b), True)
    item(W * 0.75, "MADRID  ·  SPAIN", "10:00", word_time("10", a, b), word_time("Madrid.", a, b), False)
    # moon / sun
    km = expo((t - word_time("midnight", a, b)) / 0.3)
    if km > 0:
        mx, my = W * 0.25 + 250, H / 2 - 250
        d.ellipse((mx - 26, my - 26, mx + 26, my + 26), fill=(235, 236, 240, int(255 * km)))
        d.ellipse((mx - 12, my - 34, mx + 40, my + 18), fill=(*NIGHT, 255))
    ks = expo((t - word_time("10", a, b)) / 0.3)
    if ks > 0:
        sx, sy = W * 0.75 + 250, H / 2 - 250
        glow = Image.new("RGBA", (240, 240), (0, 0, 0, 0))
        ImageDraw.Draw(glow).ellipse((60, 60, 180, 180), fill=(*SEAL, int(90 * ks)))
        img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(26)), (int(sx - 120), int(sy - 120)))
        d.ellipse((sx - 28, sy - 28, sx + 28, sy + 28), fill=(*SEAL, int(255 * ks)))


MARQ = [("日本語", "AIアシスタントのTxtitと申します。この通話は文字起こしされます。", CJK),
        ("Español", "Le habla Txtit, un asistente de inteligencia artificial. Esta llamada se transcribe.", None),
        ("Deutsch", "Hier ist Txtit, ein KI-Assistent. Dieses Gespräch wird transkribiert.", None),
        ("한국어", "AI 어시스턴트 Txtit입니다. 이 통화는 텍스트로 기록됩니다.", KOR),
        ("Português", "Aqui é Txtit, um assistente de inteligência artificial. Esta chamada está sendo transcrita.", None),
        ("Français", "Ici Txtit, un assistant d'intelligence artificielle. Cet appel est transcrit.", None),
        ("English", "Hi, this is Txtit, an AI assistant. This call is transcribed.", None),
        ("Italiano", "Sono Txtit, un assistente di intelligenza artificiale. Questa chiamata viene trascritta.", None),
        ("Tiếng Việt", "Tôi là Txtit, trợ lý AI. Cuộc gọi này được ghi lại thành văn bản.", UNI),
        ("Türkçe", "Ben Txtit, bir yapay zekâ asistanıyım. Bu görüşme yazıya dökülüyor.", UNI)]
_MCARDS = {}


def marquee_card(i):
    if i in _MCARDS:
        return _MCARDS[i]
    name, text, fp = MARQ[i]
    cw, ch = 560, 200
    im = Image.new("RGBA", (cw + 40, ch + 40), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((20, 30, 20 + cw, 26 + ch), 20, fill=(20, 22, 26, 34))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(10)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((20, 20, 20 + cw, 20 + ch), 20, fill=(255, 255, 255, 255), outline=(230, 232, 235, 255))
    lf = font(UNI if name in ("Tiếng Việt", "Türkçe", "한국어", "日本語") else GEIST[500], 20)
    d.text((48, 44), name, font=lf, fill=(*BODY, 255))
    tf = font(fp, 28) if fp else g(400, 28)
    words, lines, cur = (list(text) if fp == CJK else text.split(" ")), [], ""
    joiner = "" if fp == CJK else " "
    for wd in words:
        trial = cur + (joiner if cur else "") + wd
        if tf.getlength(trial) > cw - 60 and cur:
            lines.append(cur)
            cur = wd
        else:
            cur = trial
    lines.append(cur)
    for li, ln in enumerate(lines[:3]):
        d.text((48, 84 + li * 38), ln, font=tf, fill=(*INK, 255))
    _MCARDS[i] = im
    return im


def draw_marquee(img, t, shot):
    a = shot["a"]
    k = expo((t - a) / (24 / FPS))
    d = ImageDraw.Draw(img)
    lab = "EVERY CALL OPENS THE SAME HONEST WAY"
    mf = font(MONO, 24)
    d.text(((W - mf.getlength(lab)) / 2, 150 + 10 * (1 - k)), lab, font=mf, fill=(*BODY, int(255 * k)))
    step = 600
    for row, (y, speed, order) in enumerate(((250, 70, [0, 1, 2, 3, 4]), (500, -70, [5, 6, 7, 8, 9]))):
        n = len(order)
        total = step * n
        shift = (t - a) * speed + row * 300
        for c in range(n):
            x = ((c * step - shift) % total) - step
            if x > W or x < -step:
                continue
            card = marquee_card(order[c])
            if k < 1:
                card = card.copy()
                card.putalpha(card.getchannel("A").point(lambda v: int(v * k)))
            img.alpha_composite(card, (int(round(x)), int(y + 20 * (1 - k))))


def draw_label(img, t, shot):
    if not shot.get("label") or not (shot["label_a"] <= t < shot["label_b"]):
        return
    k = expo((t - shot["label_a"]) / 0.4) * (1 - expo((t - shot["label_b"] + 0.3) / 0.3) if t > shot["label_b"] - 0.3 else 1)
    f = font(MONO, 22)
    txt = shot["label"]
    tw = sum(f.getlength(p_) for p_ in txt.split("→")) + font(SFNS, 21).getlength("→") * txt.count("→")
    x, y = 60, 54
    plate = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pd = ImageDraw.Draw(plate)
    pd.rounded_rectangle((x, y, x + tw + 64, y + 46), 23, fill=(18, 19, 22, int(170 * k)))
    blink = 0.6 + 0.4 * math.cos(t * 4)
    pd.ellipse((x + 20, y + 18, x + 32, y + 30), fill=(*SEAL, int(255 * k * blink)))
    text_fb(pd, x + 44, y + 11, txt, f, (255, 255, 255, int(235 * k)))
    img.alpha_composite(plate)


ARC = None


def graphics_frames(f0, f1):
    global ARC
    ARC = Image.open(S / "arc.png").convert("RGBA")
    blank = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for n in range(f0, f1):
        t = n / FPS
        shot = shot_at(t)
        img = blank.copy()
        kind = shot["kind"]
        if kind == "card":
            draw_card(img, t, shot)
        elif kind == "kinetic":
            draw_kinetic(img, t, shot)
        elif kind == "tz":
            draw_tz(img, t, shot)
        elif kind == "marquee":
            draw_marquee(img, t, shot)
        draw_title(img, t, shot)
        draw_label(img, t, shot)
        draw_caption(img, t, shot)
        yield img.tobytes()


# ---------------- build ----------------
def main():
    assets()
    groups, cur = [], []
    for s in SHOTS:  # contiguous broll shots -> one window section
        if s["b"] <= T0 or s["a"] >= T1:
            continue
        if s["kind"] == "broll" and cur and cur[-1]["kind"] == "broll":
            cur.append(s)
        else:
            if cur:
                groups.append(cur)
            cur = [s]
    groups.append(cur)
    segs = []
    for i, grp in enumerate(groups):
        a, b = max(grp[0]["a"], T0), min(grp[-1]["b"], T1)
        s = grp[0]
        if s["kind"] == "head":
            segs.append(seg_head(i, a, b, s.get("zoom", 1.0)))
        elif s["kind"] == "broll":
            segs.append(seg_window(i, a, b, grp, enter=(a == grp[0]["a"]), face=s.get("face", True)))
        elif s["kind"] == "card":
            segs.append(seg_still(i, a, b, color="121315"))
        else:  # kinetic / tz / marquee: plain light background, graphics on top
            segs.append(seg_still(i, a, b, image=S / "bg_plain.png"))
        print(f"  {i + 1}/{len(groups)} {s['kind']:8s} {a:7.2f}-{b:7.2f} ({len(grp)} shot{'s' if len(grp) > 1 else ''})", flush=True)
    (S / "concat2.txt").write_text("".join(f"file '{p}'\n" for p in segs))
    base = S / "base2.mp4"
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(S / "concat2.txt"), "-c", "copy", str(base)])
    f0, f1 = fr(T0), fr(T1)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-i", str(base),
                          "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-ss", f"{T0:.4f}", "-t", f"{T1 - T0:.4f}", "-i", str(ROUGH),
                          "-filter_complex", "[0:v][1:v]overlay=0:0:shortest=1[v]", "-map", "[v]", "-map", "2:a",
                          "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-r", str(FPS),
                          "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(OUT)], stdin=subprocess.PIPE)
    for buf in graphics_frames(f0, f1):
        p.stdin.write(buf)
    p.stdin.close()
    p.wait()
    print("wrote", OUT, "rc", p.returncode)


if __name__ == "__main__":
    main()
