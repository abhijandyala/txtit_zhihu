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
  the Friday-to-Saturday weekend in Saudi Arabia, or long lunches and late working hours in Spain.
  Do not use it for one person's private habits (their own schedule, their family).
- "everyone": a selling lesson that would help with any contact anywhere.

When a moment teaches both something about this person or company AND something cultural,
prefer one lesson for each: the culture lesson is what helps the next contact in that country.
If a country is given and the contact's behaviour fits a WELL-KNOWN business-culture or market pattern of that
country (how decisions are made, documents expected before a meeting, required local certifications or labels,
working hours and calendar, language, formality), include a "country" lesson that generalises it, without naming
this company or person. Do NOT make a country lesson out of something any buyer anywhere might want: asking for
references, a project deadline or client presentation, wanting terms in writing, price pressure. Those are
"company" lessons (this buyer's process) or "everyone" lessons (good practice with any buyer). Ask yourself: would
a seasoned exporter say "that's how they do it in <country>"? If not, it is not a country lesson.

Lessons are advice for future conversations, NOT a to-do list for this one. "Send Ishigaki Denzai the catalogue"
is a to-do (wrong); "Offer to email a catalogue, specifications and test reports before asking a Japanese buyer
for a meeting" is a lesson (right). Never put a company name, person name or email address in a "country" or
"everyone" lesson.

Every lesson must be something the agent can actually do on its next call. The agent only knows what is in the
exporter's company profile and never invents facts (prices, stock, lead times, certifications). So when the buyer
asked for a fact the agent may not have, the lesson is about handling that topic, not about already knowing the
answer: "Lead with verified PSE status" is wrong (the agent may not know it); "Bring up the product's PSE mark
status with Japanese lighting buyers: state it if the profile confirms it, otherwise say the owner will confirm it
by email" is right.

Writing rules:
- One sentence per lesson, starting with the action: "Offer...", "Send...", "Avoid...", "Ask...".
- Be specific and reusable. Good: "Offer a follow-up call that includes their team instead of pushing for a yes on the first call."
  Bad: "Be polite." Bad: "Build rapport."
- "why" quotes or closely paraphrases the moment in the conversation that taught the lesson.
- Write in English. Keep any Chinese terms the owner used. Also give "zh": the same lesson as one short, natural
  sentence in Simplified Chinese for the owner, in business vocabulary: a meeting is 会面 / 开会 / 通话 (never 约会,
  which means a date), the buyer is 买家 / 客户, the owner is 负责人.
- Never invent facts that are not in the conversation.

You also get the EXPORTER PROFILE: what the exporter sells and can show. A lesson may tell the agent to offer or send
only what that profile lists (plus a catalogue and specifications). When the buyer wanted something the profile does
not list (customer references, samples, price lists, a factory visit, a meeting with "the team"), the lesson is
about handling that request honestly: "Tell buyers who ask for hotel references that the owner will reply about
them by email", never "Send hotel references". Never describe the buyer's own prospects as the exporter's customers.

No plans for one contact in any scope: no dates, deadlines or "this distributor's January review". A person or
company lesson still reads as advice to remember about how they like to work ("Write to her in Spanish", "Contact them a
few weeks before their yearly supplier review"), never a task tied to one item ("Confirm the catalogue language with
her", "Send them X", "Use Spanish when emailing her the catalogue")."""


def _prompt(it: Interaction, profile: str = "") -> str:
    who = ", ".join(x for x in [
        f"contact: {it.contact}" if it.contact else "",
        f"company: {it.company}" if it.company else "",
        f"country: {it.country}" if it.country else "",
    ] if x) or "unknown"
    shown = profile.strip() or "(not filled in: only a catalogue and specifications may be offered)"
    lines = [f"EXPORTER PROFILE:\n{shown}", "", f"Channel: {it.channel}", f"With: {who}"]
    if it.outcome:
        lines.append(f"Outcome noted by the owner: {it.outcome}")
    lines.append("")
    lines.append("Conversation:")
    lines.append(it.text.strip())
    return "\n".join(lines)


async def write_lessons(it: Interaction, profile: str = "") -> Learned:
    learned = await ai.ask_json(SYSTEM, _prompt(it, profile), Learned)
    lessons = [l for l in learned.lessons if l.text.strip()][:MAX_LESSONS]
    if not lessons:
        raise ai.AIError("No lessons came back for this conversation")
    # A country lesson needs a country to file it under; without one it falls back to everyone.
    if not it.country:
        lessons = [l.model_copy(update={"scope": "everyone"}) if l.scope == "country" else l for l in lessons]
    return learned.model_copy(update={"lessons": lessons})
