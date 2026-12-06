"""How lessons get used: the second half of the "it learned" story.

Teaching is already recorded (a lesson's evidence + taught/confirms links). This module records USE:
  - a call whose plan carried a lesson (calls.briefing_lesson_ids) -> one use per lesson, a used_in link from the
    lesson to the call's conversation node, and "applied here": an AI read of the transcript saying whether the
    agent actually followed each lesson, quoting the agent's line (stored on the call as applied_lessons)
  - an email draft that followed a lesson (messages.lesson_ids), when it is sent
timeline(lesson) puts it together: taught by -> confirmed by -> used in (applied, with the quote).
moments(owner) finds the best examples: a lesson taught in one conversation and applied in a later one.
"""
import json
import logging
import re
from typing import Optional

from pydantic import BaseModel

import ai
from core import db
from playbook import store

logger = logging.getLogger("bridge.playbook")

SCHEMA = """
CREATE TABLE IF NOT EXISTS lesson_uses (
    owner_id       TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    lesson_id      TEXT NOT NULL REFERENCES nodes(id) ON DELETE CASCADE,
    kind           TEXT NOT NULL CHECK (kind IN ('call', 'email')),
    ref_id         TEXT NOT NULL,             -- the call id or the message id
    contact_id     TEXT REFERENCES nodes(id) ON DELETE SET NULL,
    interaction_id TEXT REFERENCES nodes(id) ON DELETE SET NULL,
    applied        BOOLEAN,                   -- NULL = not judged
    quote          TEXT NOT NULL DEFAULT '',  -- the agent's line where it applied the lesson
    quote_en       TEXT NOT NULL DEFAULT '',
    quote_zh       TEXT NOT NULL DEFAULT '',
    why            TEXT NOT NULL DEFAULT '',
    used_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (lesson_id, kind, ref_id)
);
CREATE INDEX IF NOT EXISTS lesson_uses_owner_idx ON lesson_uses(owner_id, used_at);
ALTER TABLE calls ADD COLUMN IF NOT EXISTS applied_lessons JSONB NOT NULL DEFAULT '[]'::jsonb;
ALTER TABLE lesson_uses ADD COLUMN IF NOT EXISTS quote_zh TEXT NOT NULL DEFAULT '';
"""


async def record_email(owner_id: str, message: dict) -> None:
    """A sent email that followed lessons (the writer says which): count each as used and applied."""
    ids = message.get("lesson_ids") or []
    for lid in ids:
        await db().execute(
            """INSERT INTO lesson_uses (owner_id, lesson_id, kind, ref_id, contact_id, applied, used_at)
               SELECT $1, $2, 'email', $3, $4, TRUE, coalesce($5, now())
               WHERE EXISTS (SELECT 1 FROM nodes WHERE id = $2 AND owner_id = $1)
               ON CONFLICT DO NOTHING""",
            owner_id, lid, message["id"], message.get("contact_id"), message.get("sent_at"))


class _Applied(BaseModel):
    n: int
    applied: bool
    line: int          # the agent's line number where it applied it (-1 if not applied)
    why: str           # one short sentence


class _Judged(BaseModel):
    lessons: list[_Applied]


JUDGE = """You check which playbook lessons a sales agent actually applied during a call.
For each numbered lesson: applied = true only if the agent's own words or actions in the call follow it (acting on it
proactively, or handling the situation the way it says). If the situation never came up or the agent didn't act on it,
applied = false. line = the number of the agent line that shows it best (-1 if not applied). why = one short sentence.
Judge only the agent ("Bridge") lines, not the buyer's."""


async def judge_call(call: dict, lessons: list[dict]) -> list[dict]:
    lines = call.get("transcript") or []
    agent = [(i, l) for i, l in enumerate(lines) if l["who"] == "agent"]
    if not lessons or not agent:
        return []
    text = "\n".join(f"{i}. {'Bridge' if l['who'] == 'agent' else 'Buyer'}: {l.get('en') or l['text']}" for i, l in enumerate(lines))
    listing = "\n".join(f"{n}. {l['title']}" for n, l in enumerate(lessons))
    r = await ai.ask_json(JUDGE, f"LESSONS:\n{listing}\n\nCALL:\n{text}", _Judged)
    out = []
    by_n = {x.n: x for x in r.lessons}
    for n, l in enumerate(lessons):
        j = by_n.get(n)
        ok = bool(j and j.applied and 0 <= j.line < len(lines) and lines[j.line]["who"] == "agent")
        line = lines[j.line] if ok else None
        out.append({"id": l["id"], "title": l["title"], "zh": (l.get("data") or {}).get("zh"), "applied": ok,
                    "line": j.line if ok else None, "quote": line["text"] if line else "",
                    "quote_en": (line.get("en") or line["text"]) if line else "",
                    "quote_zh": (line.get("zh") or "") if line else "", "why": j.why if j else ""})
    return out


async def record_call(owner_id: str, call_id: str) -> list[dict]:
    """Uses + applied-here for one finished call. Safe to run again (it replaces the call's judgement)."""
    call = dict(await db().fetchrow("SELECT * FROM calls WHERE owner_id = $1 AND id = $2", owner_id, call_id))
    ids = [i for i in (call.get("briefing_lesson_ids") or [])]
    if not ids or not any(l["who"] == "them" for l in call.get("transcript") or []):
        return []
    rows = await db().fetch("SELECT id, title, data FROM nodes WHERE owner_id = $1 AND id = ANY($2::text[])", owner_id, ids)
    lessons = [dict(r) for r in rows]
    judged = await judge_call(call, lessons)
    inter = (call.get("learned") or {}).get("interaction_id")
    for j in judged:
        await db().execute(
            """INSERT INTO lesson_uses (owner_id, lesson_id, kind, ref_id, contact_id, interaction_id, applied, quote, quote_en,
                                        quote_zh, why, used_at)
               VALUES ($1, $2, 'call', $3, $4, $5, $6, $7, $8, $9, $10, coalesce($11, now()))
               ON CONFLICT (lesson_id, kind, ref_id) DO UPDATE SET applied = EXCLUDED.applied, quote = EXCLUDED.quote,
                   quote_en = EXCLUDED.quote_en, quote_zh = EXCLUDED.quote_zh, why = EXCLUDED.why,
                   interaction_id = EXCLUDED.interaction_id""",
            owner_id, j["id"], call_id, call["contact_id"], inter, j["applied"], j["quote"], j["quote_en"], j["quote_zh"],
            j["why"], call.get("started_at") or call.get("created_at"))
        if inter:
            await store.add_link(owner_id, j["id"], inter, "used_in")
    await db().execute("UPDATE calls SET applied_lessons = $2 WHERE id = $1", call_id, judged)
    logger.info(f"call {call_id}: applied {sum(j['applied'] for j in judged)}/{len(judged)} lessons it carried")
    return judged


async def _where(owner_id: str, contact_id: Optional[str]) -> dict:
    if not contact_id:
        return {}
    r = await db().fetchrow(
        """SELECT n.title AS contact, (SELECT k.title FROM links l JOIN nodes k ON k.id = l.dst
                                        WHERE l.src = n.id AND l.kind = 'works_at' LIMIT 1) AS company
           FROM nodes n WHERE n.id = $1 AND n.owner_id = $2""", contact_id, owner_id)
    return dict(r) if r else {}


async def _interaction_info(owner_id: str, interaction_id: str) -> dict:
    node = await store.get_node(owner_id, interaction_id)
    if not node:
        return {}
    about = await store.neighbours(owner_id, interaction_id, link_kind="about")
    contact = next((n for n in about if n["kind"] == "contact"), None)
    call = await db().fetchrow("SELECT id, channel FROM calls WHERE owner_id = $1 AND learned->>'interaction_id' = $2",
                               owner_id, interaction_id)
    w = await _where(owner_id, contact["id"]) if contact else {}
    return {"interaction_id": interaction_id, "title": node["title"], "at": node["created_at"].isoformat(),
            "channel": (call["channel"] if call else (node.get("data") or {}).get("channel")), "call_id": call["id"] if call else None,
            "contact": w.get("contact"), "company": w.get("company"), "summary": (node.get("data") or {}).get("summary", "")}


async def timeline(owner_id: str, lesson: dict) -> list[dict]:
    """Taught by / confirmed by / contradicted by / used in, oldest first."""
    d = lesson.get("data") or {}
    events = []
    if d.get("source") == "zhihu":
        events.append({"type": "taught", "source": "zhihu", "at": lesson["created_at"].isoformat(),
                       "quote": d.get("why") or "", "links": d.get("links") or []})
    for ev in d.get("evidence") or []:
        if not ev.get("interaction"):
            continue
        info = await _interaction_info(owner_id, ev["interaction"])
        if not info:
            continue
        kind = {"taught": "taught", "confirms": "confirmed", "contradicts": "contradicted"}.get(ev.get("effect"), "noted")
        events.append({"type": kind, **info, "quote": ev.get("why", ""), "effect": ev.get("effect")})
    for u in await db().fetch("SELECT * FROM lesson_uses WHERE owner_id = $1 AND lesson_id = $2 ORDER BY used_at",
                              owner_id, lesson["id"]):
        w = await _where(owner_id, u["contact_id"])
        events.append({"type": "used", "kind": u["kind"], "ref_id": u["ref_id"], "at": u["used_at"].isoformat(),
                       "applied": u["applied"], "quote": u["quote"], "quote_en": u["quote_en"], "quote_zh": u["quote_zh"], "why": u["why"],
                       "contact": w.get("contact"), "company": w.get("company"), "interaction_id": u["interaction_id"]})
    events.sort(key=lambda e: e["at"])
    return events


LABEL = re.compile(r"^\s*([A-Za-z][\w .()'-]{0,40}|[^\s:：]{1,12})\s*[:：]\s*(.*)$")
AGENTISH = re.compile(r"^\s*(agent|bridge|us\b|caller|ai\b|assistant)", re.I)
NOTES = re.compile(r"\n\s*Notes taken:", re.I)


def buyer_lines(transcript: str) -> list[str]:
    """What the other side actually said: transcript lines not by the agent / us, without the notes appended after
    a call. A line with no speaker label belongs to the last speaker (email bodies)."""
    text = NOTES.split(transcript or "", maxsplit=1)[0]
    out, agent = [], False
    for line in text.splitlines():
        if not line.strip():
            continue
        m = LABEL.match(line)
        if m and (m.group(2) or line.rstrip().endswith((":", "："))):
            agent = bool(AGENTISH.match(m.group(1)))
            line = m.group(2)
        if not agent and line.strip():
            out.append(line.strip())
    return out


class _Pick(BaseModel):
    n: int  # the sentence number, or -1


PICK = """A sales agent learned a LESSON from a conversation; WHY says what happened. Pick the one numbered sentence the
buyer actually said that shows it best (the moment that taught the lesson). If none of the buyer's sentences shows it
(the reason only appears in notes or in the agent's words), answer -1. Greetings and small talk never count."""


def sentences(text: str) -> list[str]:
    out = []
    for line in (text or "").splitlines():
        out += [p.strip() for p in re.split(r"(?<=[。！？])|(?<=[.!?])\s+", line) if len(p.strip()) > 2]
    return list(dict.fromkeys(out))[:80]


PICK_APPLIED = """A sales agent APPLIED a playbook LESSON in one of its lines on a call. Pick the numbered sentence of that line
that shows it best (the words that follow the lesson). Answer -1 if none of them does."""


async def best_sentence(pieces: list[str], lesson: str, why: str = "") -> Optional[str]:
    """For an applied line made of several sentences: the one that shows the lesson (cached)."""
    from research import cache_get, cache_put
    if len(pieces) < 2:
        return pieces[0] if pieces else None
    listing = "\n".join(f"{i}. {p}" for i, p in enumerate(pieces))
    request = f"LESSON: {lesson}\nWHY: {why}\n\nSENTENCES:\n{listing}"
    n = await cache_get("applied_quote", request)
    if n is None:
        try:
            n = (await ai.ask_json(PICK_APPLIED, request, _Pick, model=ai.FAST_MODEL)).n
        except Exception:  # noqa: BLE001
            return None
        await cache_put("applied_quote", request, n)
    n = int(n)
    return pieces[n] if 0 <= n < len(pieces) else None


async def exact_quote(transcript: str, why: str, lesson: str = "") -> Optional[str]:
    """The buyer's own words that taught a lesson: the exact text if the 'why' quotes them, else the buyer sentence
    that shows it (picked by the fast model, cached). None when nothing the buyer said shows it: the story must
    quote what was really said."""
    from research import cache_get, cache_put
    want = why.strip().strip('"“”\'').strip()
    lines = buyer_lines(transcript)
    if not lines or not want:
        return None
    for line in lines:
        hit = line.lower().find(want.lower())
        if hit >= 0:
            return line[hit:hit + len(want)]
    pieces = sentences("\n".join(lines))
    if not pieces:
        return None
    listing = "\n".join(f"{i}. {p}" for i, p in enumerate(pieces))
    request = f"LESSON: {lesson}\nWHY: {want}\n\nBUYER SENTENCES:\n{listing}"
    n = await cache_get("taught_quote", request)
    if n is None:
        try:
            n = (await ai.ask_json(PICK, request, _Pick, model=ai.FAST_MODEL)).n
        except Exception:  # noqa: BLE001
            logger.exception("picking the taught quote failed")
            return None
        await cache_put("taught_quote", request, n)
    n = int(n)
    return pieces[n][:240] if 0 <= n < len(pieces) else None


class _Both(BaseModel):
    en: str
    zh: str


async def bilingual(text: str, context: str = "") -> dict:
    """English and Simplified Chinese for a short quote (cached); the original stays the quote itself. The context
    (the lesson it illustrates) keeps short replies from being mistranslated."""
    from research import cache_get, cache_put
    if not text.strip():
        return {"en": "", "zh": ""}
    key = f"{text}\n--\n{context}"
    hit = await cache_get("quote_bilingual_v2", key)
    if hit:
        return json.loads(hit) if isinstance(hit, str) else hit
    try:
        r = await ai.ask_json("Translate this short QUOTE from a sales phone call or email. en: natural English (the same "
                              "text if it is already English). zh: natural Simplified Chinese (the same text if already "
                              "Chinese). Keep names and numbers. The CONTEXT (the lesson it illustrates) is only there to "
                              "get the meaning right; translate the quote alone.",
                              f"QUOTE: {text}\nCONTEXT: {context or '(none)'}", _Both, model=ai.FAST_MODEL)
    except Exception:  # noqa: BLE001  the story still shows the original words
        logger.exception("quote translation failed")
        return {"en": "", "zh": ""}
    out = {"en": r.en.strip(), "zh": r.zh.strip()}
    await cache_put("quote_bilingual_v2", key, out)
    return out


async def moments(owner_id: str, limit: int = 3) -> list[dict]:
    """Lessons taught in one conversation and applied in a later one, newest application first."""
    rows = await db().fetch(
        """SELECT u.lesson_id, u.ref_id, u.kind, u.used_at, u.quote, u.quote_en, u.quote_zh, u.why, u.contact_id, u.interaction_id,
                  n.title, n.data, n.scope, n.lesson_type
           FROM lesson_uses u JOIN nodes n ON n.id = u.lesson_id
           WHERE u.owner_id = $1 AND u.applied AND u.kind = 'call' AND u.quote <> ''
           ORDER BY u.used_at DESC""", owner_id)
    out, seen = [], set()
    for r in rows:
        if r["lesson_id"] in seen:
            continue
        d = r["data"] or {}
        taught = next((e for e in d.get("evidence") or [] if e.get("effect") == "taught" and e.get("interaction")), None)
        if taught:
            if taught["interaction"] == r["interaction_id"]:
                continue
            t_info = await _interaction_info(owner_id, taught["interaction"])
            if not t_info or t_info["at"] >= r["used_at"].isoformat():
                continue
            t_node = await store.get_node(owner_id, taught["interaction"])
            quote = await exact_quote(t_node["body"] or "", taught.get("why", ""), r["title"])
            if not quote:  # nothing the buyer said shows it: not a story we can tell honestly
                continue
            taught = {"why": quote}
        elif d.get("source") == "zhihu":  # learned from Chinese exporters on Zhihu, applied on a call
            node = await store.get_node(owner_id, r["lesson_id"])
            t_info = {"source": "zhihu", "at": node["created_at"].isoformat(), "links": (d.get("links") or [])[:2]}
            taught = {"why": d.get("why") or d.get("zh") or ""}
        else:
            continue
        seen.add(r["lesson_id"])
        w = await _where(owner_id, r["contact_id"])
        if sum(1 for m in out if m["taught"].get("source") != "zhihu") >= limit:
            break  # enough conversation-taught moments (they come first); stop before more quote picking
        out.append({
            "lesson": {"id": r["lesson_id"], "text": r["title"], "zh": (r["data"] or {}).get("zh"), "scope": r["scope"],
                       "type": r["lesson_type"], "source": (r["data"] or {}).get("source", "conversation")},
            "taught": {**t_info, "quote": taught.get("why", "")},
            "applied": {"call_id": r["ref_id"], "contact_id": r["contact_id"], "at": r["used_at"].isoformat(), "quote": r["quote"], "quote_en": r["quote_en"], "quote_zh": r["quote_zh"],
                        "why": r["why"], "contact": w.get("contact"), "company": w.get("company")},
        })
    # conversation-taught first (the loop closing on our own calls), then Zhihu-taught; newest application first in each
    # (the rows came newest first; the sort is stable)
    out = sorted(out, key=lambda m: m["taught"].get("source") == "zhihu")[:limit]
    for m in out:  # both quotes in English and Chinese, whatever language was spoken
        lesson = m["lesson"]["text"]
        if m["taught"].get("source") != "zhihu" or not re.search(r"[一-鿿]", m["taught"]["quote"]):
            m["taught"].update({f"quote_{k}": v for k, v in (await bilingual(m["taught"]["quote"], lesson)).items()})
        else:
            m["taught"].update({"quote_en": "", "quote_zh": m["taught"]["quote"]})
        a = m["applied"]
        part = await best_sentence(sentences(a["quote"]), lesson, a.get("why", ""))
        if part and part != a["quote"].strip():  # a long agent line: quote the sentence that applied the lesson
            a["quote"] = part
            a["quote_en"] = a["quote_zh"] = ""
        if not a["quote_zh"] or not a["quote_en"]:
            both = await bilingual(a["quote"], lesson)
            a["quote_en"] = a["quote_en"] or both["en"]
            a["quote_zh"] = a["quote_zh"] or both["zh"]
        if not m["lesson"]["zh"]:
            m["lesson"]["zh"] = (await bilingual(lesson))["zh"]
    return out
