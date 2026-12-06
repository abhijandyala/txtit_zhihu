"""The lesson writer: after a call or email, decide what the agent should learn from it.

write_lessons(interaction) -> Learned: the conversation's mood, a one-line summary,
and 1-3 lessons. Each lesson is a rule ("fix next time") or a win ("keep doing"),
filed under one scope: this person, this company, this country, or everyone.
"""
from typing import Literal, Optional

from pydantic import BaseModel, Field

import ai

Mood = Literal["warm", "friendly", "excited", "formal", "neutral", "rushed", "hesitant", "skeptical", "annoyed"]
Scope = Literal["person", "company", "country", "everyone"]
MAX_LESSONS = 3


class Interaction(BaseModel):
    text: str = Field(min_length=1, max_length=60_000)
    channel: Literal["call", "email"] = "call"
    # "practice": a rehearsal or practice call with an AI or role-played buyer. Its lessons are kept apart
    # (marked "from practice") and never change how strong a real lesson is.
    source: Literal["conversation", "practice"] = "conversation"
    contact: Optional[str] = None
    company: Optional[str] = None
    country: Optional[str] = None
    outcome: Optional[str] = None


class Lesson(BaseModel):
    type: Literal["rule", "win"]
    scope: Scope
    text: str  # one sentence, starts with what to do
    why: str  # a short quote or reason from the conversation
    mood: Mood
    zh: str = ""  # the same lesson as one short sentence in Simplified Chinese, for the owner


class Learned(BaseModel):
    mood: Mood
    summary: str
    lessons: list[Lesson]


SYSTEM = """You are the learning engine of Bridge, an AI agent that helps a Chinese company sell overseas.
After each conversation with an overseas contact, you decide what the agent should remember for next time.

Return:
- mood: the overall mood of the contact in this conversation.
- summary: one sentence on what happened and where it stands.
- lessons: 1 to 3 lessons, the most useful first. Each lesson is either
  - a "rule": something that went wrong or could go better, phrased as what to do next time, or
  - a "win": something that worked and should be repeated.

Each lesson has a scope, the widest group it honestly applies to:
- "person": about this individual (their schedule, preferences, who they report to).
- "company": about how this company works (its buying process, what its customers want).
- "country": about the business culture of this country, phrased so it helps with ANY contact there.
  Use it when the behaviour fits a well-known business-culture pattern of that country, for example
  group decision-making and slow consensus in Japan, relationship and trust before price in the Gulf,
  the Friday-to-Saturday weekend in the UAE, or long lunches and late working hours in Spain.
  Do not use it for one person's private habits (their own schedule, their family).
- "everyone": a selling lesson that would help with any contact anywhere.

When a moment teaches both something about this person or company AND something cultural,
prefer one lesson for each: the culture lesson is what helps the next contact in that country.
If a country is given and the contact's behaviour fits a business-culture or market pattern of that country
(how decisions are made, what they ask for before a meeting, required local certifications, pace, formality),
include at least one "country" lesson that generalises it, without naming this company or person.

Lessons are advice for future conversations, NOT a to-do list for this one. "Send Ishigaki Denzai the catalogue"
is a to-do (wrong); "Offer to email a catalogue, specifications and test reports before asking a Japanese buyer
for a meeting" is a lesson (right). Never put a company name, person name or email address in a "country" or
"everyone" lesson.

Writing rules:
- One sentence per lesson, starting with the action: "Offer...", "Send...", "Avoid...", "Ask...".
- Be specific and reusable. Good: "Offer a follow-up call that includes their team instead of pushing for a yes on the first call."
  Bad: "Be polite." Bad: "Build rapport."
- "why" quotes or closely paraphrases the moment in the conversation that taught the lesson.
- Write in English. Keep any Chinese terms the owner used. Also give "zh": the same lesson as one short, natural
  sentence in Simplified Chinese for the owner.
- Never invent facts that are not in the conversation."""


def _prompt(it: Interaction) -> str:
    who = ", ".join(x for x in [
        f"contact: {it.contact}" if it.contact else "",
        f"company: {it.company}" if it.company else "",
        f"country: {it.country}" if it.country else "",
    ] if x) or "unknown"
    lines = [f"Channel: {it.channel}", f"With: {who}"]
    if it.outcome:
        lines.append(f"Outcome noted by the owner: {it.outcome}")
    lines.append("")
    lines.append("Conversation:")
    lines.append(it.text.strip())
    return "\n".join(lines)


async def write_lessons(it: Interaction) -> Learned:
    learned = await ai.ask_json(SYSTEM, _prompt(it), Learned)
    lessons = [l for l in learned.lessons if l.text.strip()][:MAX_LESSONS]
    if not lessons:
        raise ai.AIError("No lessons came back for this conversation")
    # A country lesson needs a country to file it under; without one it falls back to everyone.
    if not it.country:
        lessons = [l.model_copy(update={"scope": "everyone"}) if l.scope == "country" else l for l in lessons]
    return learned.model_copy(update={"lessons": lessons})
