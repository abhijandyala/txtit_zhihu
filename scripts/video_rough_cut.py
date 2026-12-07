"""Rough cut: the long take with retakes removed, the call clip dropped in after "I'm playing the buyer".
Gaps: at a paragraph end the pause stays about 0.5 s; inside a flowing paragraph it closes to about 0.2 s.
Every cut point sits inside a detected silence (ffmpeg silencedetect, -35 dB)."""
import re
import subprocess
import sys
from pathlib import Path

S = Path(__file__).parent
ROOT = Path("/Users/abhijandyala/Desktop/Zhihu Hackathon")
LONG = ROOT / "2026-12-06 19-18-51.mov"
CALL = ROOT / "2026-12-06 19-26-20.mov"
OUT = Path(sys.argv[1])

# Retakes and stumbles to drop from the long take (source seconds, each spans the silences around it)
RETAKES = [
    (42.05, 53.75),    # 2 false starts of "Thousands of Chinese exporters..."
    (60.60, 69.73),    # 1st take of "Before Txtit talks to anyone..."
    (81.84, 85.35),    # "The second call," false start
    (105.06, 114.55),  # 1st take of "On the next call..." ("...a different Chinese company...")
    (125.93, 134.86),  # 2 false starts of "And when a call proves a Zhihu tip right"
    (177.82, 183.51),  # 1st take of "When it's midnight..." ("10 pm in the morning")
    (202.76, 212.53),  # "Each morning Txtit checks it's tubit" / "you're supposed to text"
    (244.39, 255.72),  # 1st take of "When Txtit finds a time..."
]
# Pauses that end a paragraph (keep the beat); every other pause is mid-flow and gets closed up.
# Identified by the silence's start time in the long take.
PARAGRAPH_ENDS = {
    11.95,   # "...never heard of each other." | "This is Txtit."
    29.61,   # "...all autonomously." | "What makes Txtit different"
    38.26,   # "...learns from two places." | "The first one is Zhihu."
    81.84,   # "...before every single call." | "The second is your own calls."
    105.06,  # "...or any Japanese callers." | "On the next call"
    139.02,  # "...as confirmed." | "Everything Txtit learns"
    158.15,  # "...the next one better." | "Finding buyers"
    174.58,  # "...phone number." | "Txtit also works while you sleep."
    191.98,  # "...wake up with the notes." | "And Txtit isn't only for selling abroad."
    202.76,  # "...those languages too." | "Each morning"
    224.36,  # "...briefing by email." | "Txtit writes each first email"
    260.95,  # "...outreach methods." | "Before an important call"
    270.85,  # "...how it goes." | "And this is a real call."
    295.49,  # "...with a translation." | "After the call"
    304.13,  # "...after you approve." | "Txtit never cold calls"
    310.92,  # "...after they say stop." | "Txtit, your AI salesperson"
}
PARA = (0.30, 0.25)   # kept after the last word / before the next word at a paragraph end (~0.55 s)
FLOW = (0.12, 0.10)   # inside a paragraph (~0.22 s)

LONG_1 = (1.75, 277.69 + PARA[0])     # hook ... "I'm playing the buyer."
CALL_KEEP = [(5.10, 41.00),           # "Let me answer it." ... the first "Thank you, and goodbye."
             (46.45, 51.49)]          # (repeated goodbye cut) "There you go..." ... "full conversations with it abroad."
LONG_2 = (286.99 - PARA[1], 320.60)   # "Txtit always opens..." ... "no sign-up is needed."


def silences(path: Path) -> list:
    err = subprocess.run(["ffmpeg", "-v", "info", "-i", str(path), "-af", "silencedetect=noise=-35dB:d=0.25", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    st = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", err)]
    en = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", err)]
    merged = []
    for s, e in zip(st, en):  # silences split by a blip under 0.15 s count as one
        if merged and s - merged[-1][1] < 0.15:
            merged[-1] = (merged[-1][0], e)
        else:
            merged.append((s, e))
    return merged


def pieces(rng, sil):
    a, b = rng
    gaps = [(s, e) for s, e in sil if a < s and e < b and e - s >= 0.30]
    for rs, re_ in RETAKES:  # a retake is one gap from the silence before it to the silence after it
        if a < rs < b:
            gaps = [(s, e) for s, e in gaps if e <= rs or s >= re_] + [(rs, re_)]
    out, cur = [], a
    for s, e in sorted(gaps):
        para = any(abs(s - p) < 0.05 for p in PARAGRAPH_ENDS)
        keep_out, keep_in = PARA if para else FLOW
        if e - s <= keep_out + keep_in:
            continue  # already short enough: leave the natural pause
        out.append((cur, s + keep_out))
        cur = e - keep_in
    out.append((cur, b))
    return out


sil = silences(S / "long.mp3")
segs = ([(0, a, b) for a, b in pieces(LONG_1, sil)] + [(1, a, b) for a, b in CALL_KEEP]
        + [(0, a, b) for a, b in pieces(LONG_2, sil)])
F = 0.010  # tiny audio fades at every cut so there are no clicks
parts, labels = [], []
for i, (src, a, b) in enumerate(segs):
    d = b - a
    parts.append(f"[{src}:v]trim={a:.3f}:{b:.3f},setpts=PTS-STARTPTS[v{i}];"
                 f"[{src}:a]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS,afade=t=in:d={F},afade=t=out:st={d - F:.3f}:d={F}[a{i}];")
    labels.append(f"[v{i}][a{i}]")
graph = "".join(parts) + "".join(labels) + f"concat=n={len(segs)}:v=1:a=1[v][a]"
(S / "graph.txt").write_text(graph)
total = sum(b - a for _, a, b in segs)
print(f"{len(segs)} pieces, {total:.1f} s ({int(total // 60)}:{int(total % 60):02d})")
if "--dry" in sys.argv:
    for src, a, b in segs:
        print(f"  {'call' if src else 'long'} {a:7.2f}-{b:7.2f}")
    sys.exit()
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(LONG), "-i", str(CALL), "-filter_complex_script", str(S / "graph.txt"),
                "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                "-r", "60", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(OUT)], check=True)
print("wrote", OUT)
