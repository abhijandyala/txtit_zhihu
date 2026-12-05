"""Dev check for the lesson writer: run from backend/ with `.venv/bin/python -m scripts.check_learn`.

Runs write_lessons on the 3 sample conversations (real OpenAI calls) and checks the results make sense.
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from playbook.learn import Interaction, write_lessons  # noqa: E402
from playbook.samples import SAMPLES  # noqa: E402

# What a sensible reading of each sample must include.
EXPECT = {
    "japan": {"moods": {"hesitant", "formal", "neutral"}, "country_lesson": True},
    "spain": {"moods": {"warm", "friendly", "excited"}, "country_lesson": False},
    "uae": {"moods": {"formal", "neutral", "friendly", "warm"}, "country_lesson": True},
}


async def main() -> None:
    results = await asyncio.gather(*(write_lessons(Interaction(**SAMPLES[k])) for k in SAMPLES))
    problems = []
    for key, learned in zip(SAMPLES, results):
        print(f"\n== {key.upper()} | mood: {learned.mood}\n   {learned.summary}")
        for l in learned.lessons:
            print(f"   [{l.type:4} | {l.scope:8} | {l.mood}] {l.text}\n      why: {l.why}")
        exp = EXPECT[key]
        if not 1 <= len(learned.lessons) <= 3:
            problems.append(f"{key}: {len(learned.lessons)} lessons")
        if learned.mood not in exp["moods"]:
            problems.append(f"{key}: mood {learned.mood} not in {sorted(exp['moods'])}")
        if exp["country_lesson"] and not any(l.scope == "country" for l in learned.lessons):
            problems.append(f"{key}: expected at least one country-scope (cultural) lesson")
        if any(len(l.text.split()) < 5 for l in learned.lessons):
            problems.append(f"{key}: a lesson is too vague")
    if problems:
        print("\nPROBLEMS:\n- " + "\n- ".join(problems))
        raise SystemExit(1)
    print("\nAll lesson-writer checks passed")


if __name__ == "__main__":
    asyncio.run(main())
