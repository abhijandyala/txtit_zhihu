"""Card 6.8: draws each subtitle of an .srt as a transparent 1920-wide PNG (this ffmpeg has no subtitle filter, so
make_video.sh overlays these images instead). Uses the macOS Chinese font Hiragino Sans GB. Needs Pillow (system python3).
  python3 scripts/video_subs.py SUBTITLES.srt OUT_DIR
Prints one line per subtitle: "<png path> <start seconds> <end seconds>".
"""
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT = "/System/Library/Fonts/Hiragino Sans GB.ttc"
W = 1920
SIZES = (46, 32)          # first line (Chinese, or the only line), second line (English)
COLORS = ((255, 255, 255, 255), (225, 230, 236, 255))
BOX = (12, 16, 24, 200)   # dark, mostly opaque
PAD_X, PAD_Y, LINE_GAP, MAX_W = 34, 18, 10, 1720


def parse(srt: str) -> list[tuple[float, float, list[str]]]:
    def t(s: str) -> float:
        h, m, rest = s.split(":")
        sec, ms = rest.split(",")
        return int(h) * 3600 + int(m) * 60 + int(sec) + int(ms) / 1000
    out = []
    for block in re.split(r"\n\s*\n", srt.strip()):
        rows = block.strip().splitlines()
        a, b = rows[1].split(" --> ")
        out.append((t(a.strip()), t(b.strip()), rows[2:]))
    return out


def wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont) -> list[str]:
    if draw.textlength(text, font=font) <= MAX_W:
        return [text]
    # split at a space (English) or anywhere (Chinese) near the middle
    mid = len(text) // 2
    cut = text.rfind(" ", 0, mid + 10)
    cut = cut if cut > 0 else mid
    return [text[:cut].strip(), text[cut:].strip()]


def render(lines: list[str], path: Path) -> None:
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    rows = []  # (text, font, color)
    for i, line in enumerate(lines[:2]):
        font = ImageFont.truetype(FONT, SIZES[min(i, 1)])
        for part in wrap(probe, line, font):
            rows.append((part, font, COLORS[min(i, 1)]))
    widths = [probe.textlength(r[0], font=r[1]) for r in rows]
    heights = [r[1].getbbox("国Ag")[3] for r in rows]
    box_w = int(max(widths)) + 2 * PAD_X
    box_h = sum(heights) + LINE_GAP * (len(rows) - 1) + 2 * PAD_Y
    img = Image.new("RGBA", (W, box_h + 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x0 = (W - box_w) // 2
    d.rounded_rectangle((x0, 0, x0 + box_w, box_h), radius=16, fill=BOX)
    y = PAD_Y
    for (text, font, color), w, h in zip(rows, widths, heights):
        d.text(((W - w) / 2, y), text, font=font, fill=color)
        y += h + LINE_GAP
    img.save(path)


def main() -> None:
    srt, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    for i, (a, b, lines) in enumerate(parse(srt.read_text(encoding="utf-8")), 1):
        png = out / f"sub-{i:03}.png"
        render(lines, png)
        print(f"{png} {a:.3f} {b:.3f}")


if __name__ == "__main__":
    main()
