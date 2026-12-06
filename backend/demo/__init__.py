"""The instant demo: a snapshot of real runs, copied into a fresh account in about 2 seconds with no AI calls.

  export(owner)  -> dict          everything one owner has (profile, playbook, searches, emails, meetings, calls,
                                  lesson uses, today's briefing), scrubbed of private addresses and tokens
  load(owner)                     replaces that owner's data with the snapshot: new ids everywhere (links between
                                  rows kept), times shifted so the story keeps its age (yesterday stays yesterday;
                                  meetings move by whole weeks so their weekday stays right), and today's briefing
                                  saved so Today opens without calling the AI
  new_guest()                     a separate demo account per visitor (Try demo), loaded from the snapshot
  sweep_guests()                  deletes guest accounts older than GUEST_HOURS

The snapshot is built by scripts/build_demo.py and lives in backend/demo/snapshot.json (committed).
"""
import json
import logging
import re
import secrets
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

from core import db

logger = logging.getLogger("bridge.demo")

SNAPSHOT = Path(__file__).parent / "snapshot.json"
GUEST_HOURS = 24
GUEST_PREFIX = "user_guest_"
# Tables in insert order (parents first). Every row has an owner_id.
TABLES = ["profiles", "nodes", "links", "discoveries", "messages", "meetings", "calls", "lesson_uses", "do_not_contact"]
ID_TABLES = {"nodes": "n_", "discoveries": "d_", "messages": "m_", "meetings": "mt_", "calls": "call_"}
SKIP_COLS = {"links": {"id"}}
NULL_COLS = {"messages": {"reply_token", "provider_id"}, "calls": {"stream_token", "twilio_sid"}}
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
ROLE = re.compile(r"^(info|sales|ventas|comercial|contact|contacto|hello|hola|office|admin|export|import|purchas|compras|"
                  r"order|pedidos|support|soporte|enquir|inquir|marketing|atencion|customer|cs|general|mail|team|"
                  r"informacion|consultas|kontakt|vertrieb|eigyo|otoiawase)", re.I)
_types: dict[str, dict[str, str]] = {}


async def _column_types(table: str, conn=None) -> dict[str, str]:
    """A table's column types. Inside a transaction pass its connection: asking the pool for a second one while
    holding the first deadlocks when many visitors load at once (every pooled connection waiting for another)."""
    if table not in _types:
        rows = await (conn or db()).fetch("SELECT column_name, udt_name FROM information_schema.columns WHERE table_name = $1 "
                                          "ORDER BY ordinal_position", table)
        _types[table] = {r["column_name"]: r["udt_name"] for r in rows}
    return _types[table]


def _plain(v: Any, udt: str) -> Any:
    if v is None:
        return None
    if udt == "timestamptz":
        return v.isoformat()
    if udt == "date":
        return v.isoformat()
    if udt == "vector":
        return [round(float(x), 6) for x in (v.to_list() if hasattr(v, "to_list") else v)]
    return v


def _deep(value: Any, fn) -> Any:
    if isinstance(value, dict):
        return {k: _deep(v, fn) for k, v in value.items()}
    if isinstance(value, list):
        return [_deep(v, fn) for v in value]
    if isinstance(value, str):
        return fn(value)
    return value


# ---------- export ----------
async def export(owner_id: str) -> dict:
    out: dict[str, Any] = {"built_at": datetime.now(timezone.utc).isoformat(), "tables": {}}
    for t in TABLES:
        types = await _column_types(t)
        rows = await db().fetch(f"SELECT * FROM {t} WHERE owner_id = $1", owner_id)
        out["tables"][t] = [{c: _plain(r[c], types[c]) for c in types if c not in SKIP_COLS.get(t, set())} for r in rows]
    b = await db().fetchrow("SELECT lines_zh, lines_en FROM owner_briefings WHERE owner_id = $1 ORDER BY day DESC LIMIT 1", owner_id)
    out["briefing"] = {"zh": b["lines_zh"], "en": b["lines_en"]} if b else None
    return _scrub(out)


def _scrub(snap: dict) -> dict:
    """No private addresses or delivery details: test inbox / sender become placeholders, tokens are dropped, and
    personal (non-role) email addresses are replaced by the company's role address or removed."""
    t = snap["tables"]
    for m in t["messages"]:
        m["to_email"] = "test-inbox@example.com" if m["direction"] == "out" and m["status"] == "sent" else m["to_email"]
        if m["direction"] == "out":
            m["from_email"] = "bridge@example.com"
        else:  # a reply came to our reply+<token>@<inbound domain> address
            m["to_email"] = "bridge@example.com"
        for c in NULL_COLS["messages"]:
            m[c] = None
    for c in t["calls"]:
        c["to_number"] = ""
        for k in NULL_COLS["calls"]:
            c[k] = None
    for p in t["profiles"]:
        p["owner_email"] = ""
    # search results: keep only role addresses (info@, sales@…) and drop people's own addresses
    for d in t["discoveries"]:
        for c in ((d.get("result") or {}).get("candidates") or []):
            k = c.get("contacts") or {}
            k["emails"] = [e for e in k.get("emails") or [] if e.get("kind") == "role" and ROLE.match(e["value"].split("@")[0])]
            for person in k.get("people") or []:
                person["email"] = ""
    # personal addresses -> the company's role address (or nothing)
    role_of: dict[str, str] = {}
    for n in t["nodes"]:
        if n["kind"] == "company":
            emails = ((n["data"] or {}).get("contacts") or {}).get("emails") or []
            role = next((e["value"] for e in emails if e.get("kind") == "role" and ROLE.match(e["value"].split("@")[0])), "")
            for e in emails:
                if e.get("kind") != "role" or not ROLE.match(e["value"].split("@")[0]):
                    role_of[e["value"].lower()] = role
            if emails:
                n["data"]["contacts"]["emails"] = [e for e in emails if e.get("kind") == "role" and ROLE.match(e["value"].split("@")[0])]
    for n in t["nodes"]:
        e = ((n["data"] or {}).get("email") or "").lower()
        if n["kind"] == "contact" and e and not ROLE.match(e.split("@")[0]) and e not in role_of:
            role_of[e] = ""
    # any reply+<token>@… address left in text (e.g. quoted headers)
    snap["tables"] = t = _deep(t, lambda s: re.sub(r"reply\+[\w-]+@[\w.-]+", "bridge@example.com", s) if "reply+" in s else s)
    if role_of:
        def swap(s: str) -> str:
            if s.lower() in role_of:
                return role_of[s.lower()]
            return EMAIL.sub(lambda m: role_of.get(m.group(0).lower(), m.group(0)), s) if "@" in s else s
        snap["tables"] = _deep(t, swap)
    return snap


# ---------- load ----------
def _new_id(prefix: str) -> str:
    return prefix + secrets.token_hex(8 if prefix == "n_" else 6)


async def _clear(owner_id: str) -> None:
    for t in ["calls", "meetings", "lesson_uses", "messages", "discoveries", "do_not_contact", "owner_briefings",
              "owner_digests", "nodes", "profiles"]:
        await db().execute(f"DELETE FROM {t} WHERE owner_id = $1", owner_id)


def _shifted(v: Optional[str], delta: timedelta) -> Optional[datetime]:
    return None if v is None else datetime.fromisoformat(v) + delta


_snap_cache: dict = {}


def _snapshot() -> dict:
    """The parsed snapshot, read once (re-read only if the file changes): every visitor used to parse it again."""
    mtime = SNAPSHOT.stat().st_mtime
    if _snap_cache.get("mtime") != mtime:
        _snap_cache.update(mtime=mtime, data=json.loads(SNAPSHOT.read_text()))
    return _snap_cache["data"]


async def load(owner_id: str, snap: Optional[dict] = None) -> dict:
    t0 = time.monotonic()
    snap = snap or _snapshot()
    tables = snap["tables"]
    built = datetime.fromisoformat(snap["built_at"])
    delta = datetime.now(timezone.utc) - built
    weeks = timedelta(weeks=-(-delta.days // 7) if delta.days >= 0 else 0)  # meetings: whole weeks, keeps the weekday

    # every id gets a new one; the old owner id becomes this owner
    old_owner = (tables["profiles"] or tables["nodes"])[0]["owner_id"]
    ids = {old_owner: owner_id}
    for t, prefix in ID_TABLES.items():
        for r in tables[t]:
            ids[r["id"]] = _new_id(prefix)
    remapped = _deep(tables, lambda s: ids.get(s, s))

    await _clear(owner_id)
    counts = {}
    async with db().acquire() as conn:
        async with conn.transaction():
            for t in TABLES:
                rows = remapped[t]
                if t == "messages":  # replies point at earlier messages
                    rows = sorted(rows, key=lambda r: r["created_at"])
                if not rows:
                    continue
                types = await _column_types(t, conn)
                cols = [c for c in rows[0] if c in types]
                values = []
                for r in rows:
                    vals = []
                    for c in cols:
                        v, udt = r.get(c), types[c]
                        if udt == "timestamptz":
                            v = _shifted(v, weeks if (t == "meetings" and c in ("start_utc", "end_utc")) else delta)
                        elif udt == "date" and v is not None:
                            v = date.fromisoformat(v) + timedelta(days=delta.days)
                        vals.append(v)
                    values.append(vals)
                await conn.executemany(
                    f"INSERT INTO {t} ({', '.join(cols)}) VALUES ({', '.join(f'${i + 1}' for i in range(len(cols)))}) "
                    "ON CONFLICT DO NOTHING", values)
                counts[t] = len(rows)
    # today's briefing, saved so Today opens without the AI (same data -> same lines)
    if snap.get("briefing"):
        from owner.today import facts, save_cached_briefing
        f = await facts(owner_id)
        await save_cached_briefing(owner_id, f, snap["briefing"]["zh"], snap["briefing"]["en"])
    ms = round((time.monotonic() - t0) * 1000)
    logger.info(f"demo snapshot loaded into {owner_id} in {ms} ms: {counts}")
    return {"ms": ms, "rows": counts, "shifted_hours": round(delta.total_seconds() / 3600, 1)}


# ---------- guests ----------
async def new_guest() -> str:
    """A fresh demo account for one visitor, loaded from the snapshot."""
    user_id = GUEST_PREFIX + secrets.token_hex(6)
    await db().execute("INSERT INTO users (user_id, email, name, is_demo) VALUES ($1, $2, $3, TRUE)",
                       user_id, f"{user_id}@guest.bridge.local", "Demo Owner")
    await load(user_id)
    return user_id


def is_guest(user_id: str) -> bool:
    return user_id.startswith(GUEST_PREFIX)


async def sweep_guests() -> int:
    r = await db().execute(f"DELETE FROM users WHERE user_id LIKE '{GUEST_PREFIX}%' AND created_at < now() - interval '{GUEST_HOURS} hours'")
    n = int(r.split()[-1]) if r.startswith("DELETE") else 0
    if n:
        logger.info(f"removed {n} demo guest account(s) older than {GUEST_HOURS} h")
    return n


async def warm_up() -> None:
    """After a start: open the demo story once in the background so its one-time AI work (picking and translating the
    learning moments' quotes) is cached before the first visitor arrives. A temporary guest, deleted afterwards."""
    if not SNAPSHOT.exists():
        return
    uid = None
    try:
        uid = await new_guest()
        from owner.today import today
        t0 = time.monotonic()
        await today(uid)
        logger.info(f"demo warm-up done in {time.monotonic() - t0:.1f} s")
    except Exception:
        logger.exception("demo warm-up failed (the first visitor will just wait a little longer)")
    finally:
        if uid:
            await db().execute("DELETE FROM users WHERE user_id = $1", uid)
