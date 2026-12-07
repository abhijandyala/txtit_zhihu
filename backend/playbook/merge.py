"""Fold what a conversation taught into the playbook without piling up duplicates.

For each new lesson:
  1. Find existing lessons with the same scope and target (same person, company, country,
     or everyone) whose meaning is close (cosine similarity >= CANDIDATE_SIMILARITY).
  2. An AI judge compares the best candidates with the new lesson:
       same      -> strengthen it (+1) and link  interaction --confirms--> lesson
       opposite  -> weaken it (-1, not below 0), link interaction --contradicts--> lesson,
                    and save the new lesson too, since it is the newer evidence
       different -> save the new lesson
  3. A saved lesson is linked  interaction --taught--> lesson --applies_to--> target.

The conversation itself is saved as an `interaction` node linked --about--> the contact.
"""
from typing import Literal, Optional

from pydantic import BaseModel

import ai
from core import db
from playbook import store
from playbook.learn import Interaction, Learned, Lesson, write_lessons

# Measured in Card 1.2: paraphrases of the same lesson score about 0.59, unrelated ones about 0.30.
CANDIDATE_SIMILARITY = 0.45
MAX_CANDIDATES = 3
WIDER = {"person": "company", "company": "country", "country": "everyone"}


class _Verdict(BaseModel):
    reason: str
    best_match: int  # index into the candidate list, or -1 for none
    relation: Literal["same", "opposite", "different"]


JUDGE = """You compare one NEW lesson against EXISTING lessons from a sales playbook.
Pick the existing lesson closest in meaning (best_match = its number), or -1 if none is about the same thing.
relation:
- "same": the new lesson gives the same advice as that existing one (wording may differ; added detail is fine).
- "opposite": it is about the same situation but gives contradicting advice.
- "different": no existing lesson gives the same or opposite advice.
Give a one-sentence reason first."""


def _title(it: Interaction) -> str:
    who = it.contact or it.company or it.country or "unknown contact"
    return f"{'Practice call' if it.source == 'practice' else it.channel.capitalize()} with {who}"


async def _target(people: dict, scope: str) -> tuple[str, Optional[dict]]:
    """The node a lesson is filed under. A scope with no node (e.g. person, but no contact named)
    widens until one exists: person -> company -> country -> everyone."""
    key = {"person": "contact", "company": "company", "country": "country"}
    while scope != "everyone":
        node = people.get(key[scope])
        if node:
            return scope, node
        scope = WIDER[scope]
    return "everyone", None


async def _candidates(owner_id: str, scope: str, target: Optional[dict], vec: list[float]) -> list[dict]:
    if target is None:
        rows = await db().fetch(
            """SELECT id, title, strength, 1 - (embedding <=> $2) AS similarity FROM nodes
               WHERE owner_id = $1 AND kind = 'lesson' AND scope = 'everyone' AND embedding IS NOT NULL
                 AND 1 - (embedding <=> $2) >= $3
               ORDER BY embedding <=> $2 LIMIT $4""",
            owner_id, vec, CANDIDATE_SIMILARITY, MAX_CANDIDATES)
    else:
        rows = await db().fetch(
            """SELECT n.id, n.title, n.strength, 1 - (n.embedding <=> $2) AS similarity
               FROM nodes n JOIN links l ON l.src = n.id AND l.kind = 'applies_to' AND l.dst = $5
               WHERE n.owner_id = $1 AND n.kind = 'lesson' AND n.scope = $6 AND n.embedding IS NOT NULL
                 AND 1 - (n.embedding <=> $2) >= $3
               ORDER BY n.embedding <=> $2 LIMIT $4""",
            owner_id, vec, CANDIDATE_SIMILARITY, MAX_CANDIDATES, target["id"], scope)
    return [dict(r) for r in rows]


def _same_words(a: str, b: str) -> bool:
    norm = lambda t: " ".join("".join(ch for ch in t.lower() if ch.isalnum() or ch.isspace()).split())  # noqa: E731
    return norm(a) == norm(b)


async def _judge(lesson: Lesson, candidates: list[dict]) -> tuple[Optional[dict], str]:
    if not candidates:
        return None, "different"
    exact = next((c for c in candidates if _same_words(c["title"], lesson.text)), None)
    if exact:  # word-for-word the same lesson (e.g. a re-seed from the cache): never a duplicate, no AI needed
        return exact, "same"
    listing = "\n".join(f"{i}. {c['title']}" for i, c in enumerate(candidates))
    v = await ai.ask_json(JUDGE, f"NEW: {lesson.text}\n\nEXISTING:\n{listing}", _Verdict, model=ai.FAST_MODEL)
    if v.relation == "different" or not 0 <= v.best_match < len(candidates):
        return None, "different"
    return candidates[v.best_match], v.relation


async def _save_lesson(owner_id: str, lesson: Lesson, scope: str, target: Optional[dict],
                       vec: list[float], interaction_id: str, source: str = "conversation") -> dict:
    data = {"why": lesson.why, "evidence": [{"interaction": interaction_id, "why": lesson.why, "effect": "taught"}]}
    if lesson.zh.strip():
        data["zh"] = lesson.zh.strip()
    if source == "practice":
        data["source"] = "practice"
    node = await store.create_node(
        owner_id, "lesson", lesson.text, body=lesson.why, mood=lesson.mood, scope=scope,
        lesson_type=lesson.type, embedding=vec, data=data,
    )
    await store.add_link(owner_id, interaction_id, node["id"], "taught")
    if target is not None:
        await store.add_link(owner_id, node["id"], target["id"], "applies_to")
    return node


async def _record(owner_id: str, node_id: str, change: int, interaction_id: str, why: str, effect: str) -> dict:
    current = await store.get_node(owner_id, node_id)
    data = dict(current["data"] or {})
    data["evidence"] = [*data.get("evidence", []), {"interaction": interaction_id, "why": why, "effect": effect}]
    return await store.update_node(owner_id, node_id, strength=max(0, current["strength"] + change), data=data)


async def merge_learned(owner_id: str, it: Interaction, learned: Learned) -> dict:
    """Save the conversation and fold its lessons into the playbook. Returns what changed."""
    people = await store.ensure_people(owner_id, country=it.country, company=it.company, contact=it.contact)
    interaction = await store.create_node(
        owner_id, "interaction", _title(it), body=it.text, mood=learned.mood,
        data={"summary": learned.summary, "outcome": it.outcome, "channel": it.channel, "source": it.source},
    )
    about = people["contact"] or people["company"] or people["country"]
    if about:
        await store.add_link(owner_id, interaction["id"], about["id"], "about")

    vectors = await ai.embed([l.text for l in learned.lessons])
    created, strengthened, weakened = [], [], []
    counted: set[str] = set()  # one conversation moves an existing lesson at most once
    for lesson, vec in zip(learned.lessons, vectors):
        scope, target = await _target(people, lesson.scope)
        match, relation = await _judge(lesson, await _candidates(owner_id, scope, target, vec))
        if match is not None and relation in ("same", "opposite"):
            if match["id"] in counted:  # this conversation already confirmed or contradicted it
                if relation == "same":
                    continue
                match, relation = None, "different"  # still keep the new, contradicting lesson
            else:
                counted.add(match["id"])
        if it.source == "practice" and match is not None:
            # Practice never moves a real lesson: it is only noted. It can still confirm another practice lesson.
            practice_match = ((await store.get_node(owner_id, match["id"]))["data"] or {}).get("source") == "practice"
            if relation == "same" and practice_match:
                node = await _record(owner_id, match["id"], +1, interaction["id"], lesson.why, "confirms")
                await store.add_link(owner_id, interaction["id"], node["id"], "confirms")
                strengthened.append(node)
            else:
                await _record(owner_id, match["id"], 0, interaction["id"], lesson.why,
                              "practice agrees" if relation == "same" else "practice disagrees")
            continue
        if relation == "same":
            node = await _record(owner_id, match["id"], +1, interaction["id"], lesson.why, "confirms")
            await store.add_link(owner_id, interaction["id"], node["id"], "confirms")
            strengthened.append(node)
            continue
        if relation == "opposite":
            node = await _record(owner_id, match["id"], -1, interaction["id"], lesson.why, "contradicts")
            await store.add_link(owner_id, interaction["id"], node["id"], "contradicts")
            weakened.append(node)
        created.append(await _save_lesson(owner_id, lesson, scope, target, vec, interaction["id"], it.source))

    return {"interaction": interaction, "mood": learned.mood, "summary": learned.summary,
            "created": created, "strengthened": strengthened, "weakened": weakened}


async def learn_from(owner_id: str, it: Interaction) -> dict:
    """Write lessons for a conversation (Card 1.3) and merge them in."""
    from company_profile import get_profile
    profile = await get_profile(owner_id)
    return await merge_learned(owner_id, it, await write_lessons(it, profile.summary() if profile else ""))
