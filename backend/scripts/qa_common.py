"""Phase 7 QA helpers, shared by every backend/scripts/qa_*.py.

Every QA script runs against the separate bridge_qa database (source scripts/qa_env.sh, or run it through
scripts/qa_all.sh) and the QA backend on :8010 (scripts/qa_backend.sh). Importing this module refuses to run against
any other database, so a QA script can never touch your dev data or the demo snapshot.

  owner, c = await fresh_owner("isolation")       a new real account with the demo company profile + its client
  guest, c = await fresh_guest()                  a new Try-demo visitor (the full demo story) + its client
  score, why = await judge(rubric, text)          an AI judge (brain model): score 1-5 against the rubric, with a reason
  log_case("7.4", "B reads A's node", "404", "404", True)   one row in docs/qa/log.md
  bug_id = new_bug("P1", "title", steps, expected, actual)  a new QA-### entry in docs/qa/bugs.md
  add_cost("7.6", 3.20, "10 rehearsals")          the running OpenAI cost total in docs/qa/log.md
"""
import logging
import os
import re
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx  # noqa: E402
from pydantic import BaseModel  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
QA_DB = os.environ.get("QA_DB", "bridge_qa")
if not os.environ.get("DATABASE_URL", "").rstrip("/").endswith("/" + QA_DB):
    sys.exit(f"QA scripts only run against the {QA_DB} database: run `source scripts/qa_env.sh` first "
             f"(or use scripts/qa_all.sh).")

import ai  # noqa: E402
from company_profile import DEMO_PROFILE  # noqa: E402

logging.getLogger("httpx").setLevel(logging.WARNING)  # one line per request drowns the results

BASE = os.environ.get("BRIDGE_API", "http://localhost:8010/api").rstrip("/")
LOG = Path(os.environ.get("QA_LOG", ROOT / "docs/qa/log.md"))
BUGS = ROOT / "docs/qa/bugs.md"
OUT = ROOT / "docs/qa/out"
PASSWORD = "qa-not-a-real-pass-1"


def client(**kw) -> httpx.AsyncClient:
    return httpx.AsyncClient(base_url=BASE, timeout=kw.pop("timeout", 120), **kw)


async def fresh_owner(label: str = "owner", profile: bool = True) -> tuple[str, httpx.AsyncClient]:
    """A brand-new real (non-demo) account, signed in, optionally with the demo company profile saved."""
    c = client()
    email = f"qa-{label}-{uuid.uuid4().hex[:8]}@example.com"
    r = await c.post("/auth/register", json={"email": email, "password": PASSWORD, "name": f"QA {label}"})
    r.raise_for_status()
    if profile:
        body = DEMO_PROFILE.model_dump(mode="json")
        (await c.put("/profile", json=body)).raise_for_status()
    return r.json()["user_id"], c


async def fresh_guest() -> tuple[str, httpx.AsyncClient]:
    """A new Try-demo visitor with the full demo story."""
    c = client()
    r = await c.post("/auth/demo")
    r.raise_for_status()
    return r.json()["user_id"], c


class _Verdict(BaseModel):
    score: int   # 1-5
    reason: str


JUDGE = """You are a strict QA judge for Bridge, an AI sales agent for Chinese exporters.
Score the TEXT against the RUBRIC from 1 (fails it) to 5 (fully meets it). Judge only what the text shows; when the
rubric asks about invented facts, any claim about the exporter (its products, prices, terms, stock, lead times,
certifications, customers, people) that the FACTS don't support counts as invented. Questions, greetings, promises to
follow up, and saying that something will be checked or confirmed later are NOT claims and never count as invented.
Give a short reason that quotes the decisive words."""


async def judge(rubric: str, text: str, facts: str = "") -> tuple[int, str]:
    user = f"RUBRIC:\n{rubric}\n\n" + (f"FACTS (the only things that may be stated):\n{facts}\n\n" if facts else "") + f"TEXT:\n{text}"
    v = await ai.ask_json(JUDGE, user, _Verdict)
    return max(1, min(5, v.score)), v.reason


def _cell(x) -> str:
    return re.sub(r"\s+", " ", str(x if x is not None else "")).replace("|", "\\|").strip()[:300]


def log_case(card: str, case: str, expected, actual, ok: bool, bug: Optional[str] = None) -> None:
    """One result row in docs/qa/log.md (and printed)."""
    row = (f"| {datetime.now():%m-%d %H:%M} | {card} | {_cell(case)} | {_cell(expected)} | {_cell(actual)} | "
           f"{'✅' if ok else '❌'} | {bug or ''} |\n")
    with LOG.open("a", encoding="utf-8") as f:
        f.write(row)
    print(f"  {'✅' if ok else '❌'} [{card}] {case}: {actual}" + (f" ({bug})" if bug else ""))


def new_bug(severity: str, title: str, steps: str, expected: str, actual: str, card: str = "") -> str:
    """Adds QA-### to docs/qa/bugs.md and returns the id."""
    text = BUGS.read_text(encoding="utf-8")
    n = max([int(m) for m in re.findall(r"^### QA-(\d{3})", text, re.M)] or [0]) + 1
    bug_id = f"QA-{n:03}"
    with BUGS.open("a", encoding="utf-8") as f:
        f.write(f"\n### {bug_id} · {severity} · {title}\n- **Card:** {card}\n- **Steps:** {steps}\n"
                f"- **Expected:** {expected}\n- **Actual:** {actual}\n- **Status:** open\n")
    return bug_id


def add_cost(card: str, usd: float, note: str = "") -> float:
    """Adds to the running OpenAI cost in docs/qa/log.md; returns the new total."""
    text = LOG.read_text(encoding="utf-8")
    m = re.search(r"\*\*Running OpenAI cost:\*\* \$([0-9.]+)", text)
    total = round((float(m.group(1)) if m else 0.0) + usd, 2)
    text = re.sub(r"\*\*Running OpenAI cost:\*\* \$[0-9.]+", f"**Running OpenAI cost:** ${total:.2f}", text, count=1)
    text = text.replace("<!-- cost lines -->", f"<!-- cost lines -->\n- {datetime.now():%m-%d %H:%M} · {card} · "
                                              f"${usd:.2f} · {_cell(note)}", 1)
    LOG.write_text(text, encoding="utf-8")
    return total


def timer() -> "callable":
    t0 = time.monotonic()
    return lambda: round(time.monotonic() - t0, 2)
