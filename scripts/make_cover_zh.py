"""Txtit cover image, 1920x1080 PNG (drawn at 2x, downsampled for crisp type)."""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).parent
FONTS = HERE.parent
OUT = Path(sys.argv[1])
K = 2
W, H = 1920 * K, 1080 * K
INK, FOG, SEAL, BODY, MUTE = (39, 41, 45), (237, 239, 242), (212, 64, 29), (80, 87, 97), (138, 144, 153)
geist = lambda w, s: ImageFont.truetype(str(FONTS / f"Geist-{w}.ttf"), s * K)
zh = lambda s, w=6: ImageFont.truetype("/System/Library/Fonts/Hiragino Sans GB.ttc", s * K, index=2 if w == 6 else 0)

img = Image.new("RGBA", (W, H), (*FOG, 255))
glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
ImageDraw.Draw(glow).ellipse((1150 * K, 560 * K, 2500 * K, 1600 * K), fill=(*SEAL, 34))
img = Image.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(260 * K)))
d = ImageDraw.Draw(img)

# --- brand: T mark + wordmark
x0, y0 = 120, 112
sc = 0.105
pts = [(0, 0), (413, 0), (413, 128), (282, 128), (282, 309), (196, 396), (132, 396), (132, 128), (0, 128)]
d.polygon([((x0 + px * sc) * K, (y0 + py * sc) * K) for px, py in pts], fill=SEAL)
d.text(((x0 + 58) * K, (y0 - 6) * K), "Txtit", font=geist(600, 40), fill=INK)

# --- headline (two-tone, like the landing hero), in Chinese
f = zh(74)
y = 344
for line, col in (("用买家的语言，", INK), ("替你出海卖货。", INK), ("每通电话，", MUTE), ("都让它更会卖。", MUTE)):
    d.text((118 * K, y * K), line, font=f, fill=col)
    y += 94
d.text((122 * K, (y + 26) * K), "越打越会打的 AI 外贸业务员", font=zh(30, 3), fill=BODY)
d.text((122 * K, 958 * K), "txtit.up.railway.app", font=geist(500, 24), fill=MUTE)

# --- product window (real frame from the app's learning film)
shot = Image.open(HERE / "zh" / "f18.png").convert("RGBA").crop((176, 628, 2440, 1900))  # call card + playbook + stats
ww = 960
sh_h = int(shot.height * ww / shot.width)
bar = 40
wx, wy = 840, (1080 - (sh_h + bar)) // 2 - 10
win_h = sh_h + bar
r = 18
for dy, blur, col, a in ((2, 3, INK, 18), (26, 30, INK, 46), (64, 80, SEAL, 26)):
    s = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(s).rounded_rectangle(((wx + 14) * K, (wy + dy) * K, (wx + ww - 14) * K, (wy + win_h + dy) * K), r * K, fill=(*col, a))
    img = Image.alpha_composite(img, s.filter(ImageFilter.GaussianBlur(blur * K)))
d = ImageDraw.Draw(img)
d.rounded_rectangle((wx * K, wy * K, (wx + ww) * K, (wy + win_h) * K), r * K, fill=(247, 248, 250), outline=(39, 41, 45, 30), width=K)
for i in range(3):
    cx = wx + 22 + i * 18
    d.ellipse(((cx) * K, (wy + 14) * K, (cx + 11) * K, (wy + 25) * K), fill=(217, 220, 225))
url = "txtit.up.railway.app"
fu = geist(500, 15)
uw = fu.getlength(url) / K
ux = wx + ww / 2 - uw / 2
d.rounded_rectangle(((ux - 16) * K, (wy + 8) * K, (ux + uw + 16) * K, (wy + 32) * K), 7 * K, fill=(236, 238, 241))
d.text((ux * K, (wy + 11) * K), url, font=fu, fill=BODY)
d.line((wx * K, (wy + bar - 1) * K, (wx + ww) * K, (wy + bar - 1) * K), fill=(222, 225, 229), width=K)
body = shot.resize((ww * K, sh_h * K), Image.LANCZOS)
mask = Image.new("L", body.size, 0)
ImageDraw.Draw(mask).rounded_rectangle((0, -r * 2 * K, body.width - 1, body.height - 1), r * K, fill=255)
img.paste(body, (wx * K, (wy + bar) * K), mask)

img.convert("RGB").resize((1920, 1080), Image.LANCZOS).save(OUT, optimize=True)
print("wrote", OUT, OUT.stat().st_size // 1024, "KB")
