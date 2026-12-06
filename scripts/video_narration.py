"""Card 6.8: narration audio + subtitles for the demo video, from docs/video/scenes.json.
Run from the repo root with the backend venv (uses OPENAI_API_KEY from backend/.env):
  backend/.venv/bin/python scripts/video_narration.py

Each subtitle line is voiced on its own with OpenAI text-to-speech, then placed on one timeline (scene by scene), so
the subtitle times match the voice exactly. Writes to docs/video/:
  narration-zh.m4a, narration-en.m4a     the full voice-over, scene starts at the times in the shot list
  subtitles-zh.srt, subtitles-en.srt     one language each (timed to its own narration)
  subtitles-zh-en.srt                    Chinese line + English line, timed to the Chinese narration (burned into the video)
  per-scene/scene-N-zh.m4a, -en.m4a      each scene's voice-over alone, to listen to while recording that scene
A scene whose voice is longer than its slot is re-voiced slightly faster; it fails if it still doesn't fit.
"""
import asyncio
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

import ai  # noqa: E402

VIDEO = ROOT / "docs/video"
RATE = 24000                    # OpenAI "pcm": 16-bit mono 24 kHz
LEAD, GAP, TAIL = 0.5, 0.35, 0.4  # seconds: before the first line, between lines, kept free at the end of a scene
MODEL, VOICE = "gpt-4o-mini-tts", "marin"
STYLE = {
    "zh": "用标准普通话朗读，像产品演示视频的旁白：自然、清晰、亲切、有信心，语速适中，不要夸张。",
    "en": "A warm, clear product-demo narrator. Natural, confident, medium pace, not salesy.",
}


SAY = {"zh": {"PSE": "P、S、E"}, "en": {"PSE": "P-S-E"}}  # how the voice should say it (subtitles keep the original)


async def speak(text: str, lang: str, speed: float = 1.0) -> bytes:
    for word, said in SAY[lang].items():
        text = text.replace(word, said)
    r = await ai.client().audio.speech.create(model=MODEL, voice=VOICE, input=text, response_format="pcm",
                                              instructions=STYLE[lang], speed=speed)
    pcm = r.read()
    # trim leading/trailing near-silence so the gaps are ours
    samples = memoryview(pcm).cast("h")
    loud = [i for i in range(0, len(samples), 240) if max(abs(s) for s in samples[i:i + 240]) > 400]
    if loud:
        start, end = max(0, loud[0] - 480), min(len(samples), loud[-1] + 240 + 2400)
        pcm = pcm[start * 2:end * 2]
    return pcm


def secs(pcm: bytes) -> float:
    return len(pcm) / 2 / RATE


def stamp(t: float) -> str:
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


async def scene_lines(scene: dict, lang: str) -> list[bytes]:
    lines = scene[lang]
    slot = scene["seconds"] - LEAD - TAIL - GAP * (len(lines) - 1)
    speed = 1.0
    for _ in range(3):
        audio = await asyncio.gather(*(speak(t, lang, speed) for t in lines))
        used = sum(secs(a) for a in audio)
        if used <= slot:
            return audio
        speed = round(min(1.3, speed * used / slot + 0.03), 2)
        print(f"    scene {scene['id']} {lang}: {used:.1f}s of voice for a {slot:.1f}s slot, re-voicing at speed {speed}")
    raise SystemExit(f"scene {scene['id']} ({lang}) is too long for {scene['seconds']}s: shorten its lines in scenes.json")


async def main() -> None:
    spec = json.loads((VIDEO / "scenes.json").read_text(encoding="utf-8"))
    scenes = spec["scenes"]
    total = sum(s["seconds"] for s in scenes)
    cues: dict[str, list[tuple[float, float, str]]] = {"zh": [], "en": []}
    for lang in ("zh", "en"):
        timeline = bytearray(int(total * RATE) * 2)
        t0 = 0.0
        for s in scenes:
            audio = await scene_lines(s, lang)
            t = t0 + LEAD
            for text, pcm in zip(s[lang], audio):
                at = int(t * RATE) * 2
                timeline[at:at + len(pcm)] = pcm
                cues[lang].append((t, t + secs(pcm), text))
                t += secs(pcm) + GAP
            print(f"  {lang} scene {s['id']} ({s['name']}): {t - GAP - t0:.1f}s of {s['seconds']}s")
            t0 += s["seconds"]
        raw = VIDEO / f".narration-{lang}.pcm"
        raw.write_bytes(bytes(timeline))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(RATE), "-ac", "1", "-i", str(raw),
                        "-c:a", "aac", "-b:a", "128k", str(VIDEO / f"narration-{lang}.m4a")], check=True)
        raw.unlink()

    def write_srt(name: str, rows: list[tuple[float, float, str]]) -> None:
        body = "\n".join(f"{i}\n{stamp(a)} --> {stamp(b + 0.25)}\n{text}\n" for i, (a, b, text) in enumerate(rows, 1))
        (VIDEO / name).write_text(body, encoding="utf-8")

    write_srt("subtitles-zh.srt", cues["zh"])
    write_srt("subtitles-en.srt", cues["en"])
    en_lines = [line for s in scenes for line in s["en"]]
    write_srt("subtitles-zh-en.srt", [(a, b, f"{zh}\n{en}") for (a, b, zh), en in zip(cues["zh"], en_lines)])
    # one clip per scene, to listen to while recording that scene
    (VIDEO / "per-scene").mkdir(exist_ok=True)
    for lang in ("zh", "en"):
        t0 = 0
        for s in scenes:
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(t0), "-t", str(s["seconds"]),
                            "-i", str(VIDEO / f"narration-{lang}.m4a"), "-c", "copy",
                            str(VIDEO / "per-scene" / f"scene-{s['id']}-{lang}.m4a")], check=True)
            t0 += s["seconds"]
    print(f"done: {total}s timeline, {len(cues['zh'])} subtitle lines per language -> {VIDEO.relative_to(ROOT)}/")


if __name__ == "__main__":
    asyncio.run(main())
