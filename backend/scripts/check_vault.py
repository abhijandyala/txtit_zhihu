"""Check an exported Obsidian vault: `.venv/bin/python -m scripts.check_vault <unzipped folder> <graph.json from the API>`.

Obsidian reads each note's YAML frontmatter and links notes by file name ([[name]] -> name.md anywhere in the vault).
This checks both, and that the vault has the same notes and links as the playbook's web.
"""
import json
import re
import sys
from pathlib import Path

import yaml

vault = Path(sys.argv[1])
graph = json.loads(Path(sys.argv[2]).read_text())

notes = {p.stem: p for p in vault.rglob("*.md") if ".obsidian" not in p.parts}
problems = []
link_pairs = set()
for name, path in notes.items():
    text = path.read_text()
    if name != "Playbook":
        m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
        if not m:
            problems.append(f"{name}: no frontmatter")
            continue
        try:
            front = yaml.safe_load(m.group(1))
        except yaml.YAMLError as e:
            problems.append(f"{name}: bad YAML ({e})")
            continue
        if not front.get("kind") or not front.get("tags"):
            problems.append(f"{name}: frontmatter missing kind/tags")
    for target in re.findall(r"\[\[([^\]]+)\]\]", text):
        if target not in notes:
            problems.append(f"{name}: broken link [[{target}]]")
        elif name != "Playbook":
            link_pairs.add(frozenset((name, target)))

kinds = {}
for p in notes.values():
    kinds[p.parent.name] = kinds.get(p.parent.name, 0) + 1
graph_pairs = {frozenset((l["src"], l["dst"])) for l in graph["links"]}
print(f"{len(notes)} notes by folder: {kinds}")
print(f"web: {len(graph['nodes'])} nodes, {len(graph_pairs)} linked pairs | vault: {len(notes) - 1} notes, {len(link_pairs)} linked pairs")
if len(notes) - 1 != len(graph["nodes"]):
    problems.append("vault note count differs from the web")
if len(link_pairs) != len(graph_pairs):
    problems.append("vault link count differs from the web")
colors = json.loads((vault / ".obsidian" / "graph.json").read_text())["colorGroups"]
print("graph colors:", [g["query"] for g in colors])
if problems:
    print("PROBLEMS:\n- " + "\n- ".join(problems))
    raise SystemExit(1)
print("Vault OK: every note has valid frontmatter and every [[link]] resolves")
