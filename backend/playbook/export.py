"""Export the playbook as an Obsidian vault (.zip of markdown notes).

Every node becomes one note in a folder by kind (Countries, Companies, Contacts, Lessons, Conversations).
Each note has YAML frontmatter (kind, mood, strength, scope, tags) and a Links section of
[[wikilinks]], so Obsidian's graph view draws the same web. `.obsidian/graph.json` colors the graph
the same way Txtit does.
"""
import io
import json
import re
import zipfile
from datetime import datetime, timezone

from playbook import store

FOLDER = {"you": "Your company", "country": "Countries", "company": "Companies", "contact": "Contacts",
          "lesson": "Lessons", "interaction": "Conversations"}
LINK_WORDS = {  # (outgoing, incoming) phrasing for each link kind
    "works_at": ("works at", "employs"),
    "in_country": ("in", "home of"),
    "about": ("conversation with", "talked with in"),
    "taught": ("taught", "learned from"),
    "confirms": ("confirmed", "confirmed by"),
    "contradicts": ("contradicted", "contradicted by"),
    "applies_to": ("applies to", "lesson"),
    "sells_to": ("sells to", "market of"),
    "used_in": ("used in", "used lesson"),
}
# Same colors as the web view, by tag.
GRAPH_COLORS = {"you": "#27292D", "country": "#3A3D42", "company": "#7F858E", "contact": "#A3A9B1",
                "rule": "#27292D", "win": "#D4401D", "conversation": "#CDD1D6"}  # same palette as the app's graph
MAX_NAME = 80


def _safe(title: str) -> str:
    name = re.sub(r'[\\/:*?"<>|#^\[\]]', "", title).strip().rstrip(".")
    name = re.sub(r"\s+", " ", name)
    return (name[:MAX_NAME].rsplit(" ", 1)[0] + "…") if len(name) > MAX_NAME else (name or "Untitled")


def _names(nodes: list[dict]) -> dict[str, str]:
    """A unique file name per node (Obsidian links by file name)."""
    taken: dict[str, int] = {}
    out = {}
    for n in nodes:
        base = _safe(n["title"])
        key = base.lower()
        taken[key] = taken.get(key, 0) + 1
        out[n["id"]] = base if taken[key] == 1 else f"{base} ({taken[key]})"
    return out


def _yaml(value) -> str:
    return json.dumps(value, ensure_ascii=False)  # JSON scalars and lists are valid YAML


def _tags(n: dict, country_of: dict) -> list[str]:
    kind = "conversation" if n["kind"] == "interaction" else n["kind"]
    tags = [n["lesson_type"]] if n["kind"] == "lesson" and n["lesson_type"] else [kind]
    if n["kind"] == "lesson":
        tags.append("lesson")
    if n["mood"]:
        tags.append(f"mood/{n['mood']}")
    if (n.get("data") or {}).get("source") == "zhihu":
        tags.append("zhihu")
    if country_of.get(n["id"]):
        tags.append("country/" + re.sub(r"\W+", "-", country_of[n["id"]]).strip("-").lower())
    return tags


def _note(n: dict, name_of: dict, links: list[dict], country_of: dict) -> str:
    d = n.get("data") or {}
    front = {"kind": n["kind"], "title": n["title"]}
    if n["kind"] == "lesson":
        front.update({"type": n["lesson_type"], "scope": n["scope"], "strength": n["strength"]})
    if n["mood"]:
        front["mood"] = n["mood"]
    if d.get("source"):
        front["source"] = d["source"]
    front["tags"] = _tags(n, country_of)
    front["created"] = n["created_at"].isoformat(timespec="seconds") if n.get("created_at") else None
    lines = ["---", *[f"{k}: {_yaml(v)}" for k, v in front.items() if v is not None], "---", "", f"# {n['title']}", ""]

    if d.get("zh"):
        lines += [f"> {d['zh']}", ""]
    if n["kind"] == "lesson":
        lines += [f"**{'Win' if n['lesson_type'] == 'win' else 'Rule'}** · scope: {n['scope']} · strength {n['strength']}", ""]
        if d.get("why") or n["body"]:
            lines += ["## Why", d.get("why") or n["body"], ""]
    elif n["kind"] == "interaction":
        if d.get("summary"):
            lines += [d["summary"], ""]
        if d.get("outcome"):
            lines += [f"**Outcome:** {d['outcome']}", ""]
        lines += ["## Transcript", "```", n["body"], "```", ""]
    elif n["kind"] == "country" and d.get("zhida_answer"):
        lines += ["## Zhihu Zhida (知乎直答)", d["zhida_answer"], ""]
    elif n["body"]:
        lines += [n["body"], ""]

    if d.get("links"):
        lines += ["## From Zhihu", *[f"- [{l['title']}]({l['url']})" + (f" 👍{l['votes']}" if l.get("votes") else "")
                                     for l in d["links"]], ""]

    rel = []
    for l in links:
        if l["src"] == n["id"] and l["dst"] in name_of:
            rel.append(f"- {LINK_WORDS[l['kind']][0]} [[{name_of[l['dst']]}]]")
        elif l["dst"] == n["id"] and l["src"] in name_of:
            rel.append(f"- {LINK_WORDS[l['kind']][1]} [[{name_of[l['src']]}]]")
    if rel:
        lines += ["## Links", *rel, ""]
    return "\n".join(lines)


def _country_of(nodes: list[dict], links: list[dict]) -> dict[str, str]:
    """Which country each node belongs to, for tags (country, its companies/contacts, their lessons)."""
    title = {n["id"]: n["title"] for n in nodes}
    kind = {n["id"]: n["kind"] for n in nodes}
    out = {n["id"]: n["title"] for n in nodes if n["kind"] == "country"}
    for l in links:
        if l["kind"] == "in_country" and kind.get(l["dst"]) == "country":
            out[l["src"]] = title[l["dst"]]
    for l in links:
        if l["kind"] in ("applies_to", "about") and l["dst"] in out:
            out.setdefault(l["src"], out[l["dst"]])
    return out


def _graph_settings() -> str:
    groups = [{"query": f"tag:#{tag}", "color": {"a": 1, "rgb": int(hex_[1:], 16)}} for tag, hex_ in GRAPH_COLORS.items()]
    return json.dumps({"colorGroups": groups, "showTags": False, "showAttachments": False}, indent=2)


async def export_vault(owner_id: str, owner_name: str = "") -> tuple[bytes, str]:
    g = await store.graph(owner_id)
    nodes = [await store.get_node(owner_id, n["id"]) for n in g["nodes"]]  # full bodies and data
    links = g["links"]
    name_of = _names(nodes)
    country_of = _country_of(nodes, links)
    by_node: dict[str, list[dict]] = {}
    for l in links:
        by_node.setdefault(l["src"], []).append(l)
        by_node.setdefault(l["dst"], []).append(l)

    stamp = datetime.now(timezone.utc)
    root = "Txtit Playbook"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for n in nodes:
            z.writestr(f"{root}/{FOLDER[n['kind']]}/{name_of[n['id']]}.md",
                       _note(n, name_of, by_node.get(n["id"], []), country_of))
        countries = [n for n in nodes if n["kind"] == "country"]
        lessons = sorted((n for n in nodes if n["kind"] == "lesson"), key=lambda n: -n["strength"])
        index = [
            "# Txtit Playbook", "",
            f"Exported {stamp:%Y-%m-%d %H:%M} UTC{f' for {owner_name}' if owner_name else ''}. "
            f"{len(lessons)} lessons from {sum(n['kind'] == 'interaction' for n in nodes)} conversations "
            "and Zhihu (知乎). Open the graph view to see the web.", "",
            "## Countries", *[f"- [[{name_of[n['id']]}]]" for n in countries], "",
            "## Strongest lessons", *[f"- [[{name_of[n['id']]}]] (strength {n['strength']})" for n in lessons[:15]], "",
        ]
        z.writestr(f"{root}/Playbook.md", "\n".join(index))
        z.writestr(f"{root}/.obsidian/graph.json", _graph_settings())
    return buf.getvalue(), f"txtit-playbook-{stamp:%Y%m%d-%H%M}.zip"
