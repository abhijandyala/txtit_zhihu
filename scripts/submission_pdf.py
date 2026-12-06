"""Card 6.7: turn the two product documents into PDFs (A4) with headless Chrome. No extra packages.
Run from the repo root:  python3 scripts/submission_pdf.py
Writes docs/submission/Bridge-产品说明.pdf and docs/submission/Bridge-product.pdf (and the .html next to each).
The converter only knows the Markdown these two documents use: headings, paragraphs, bold/italic/code, links,
images, tables, block quotes, nested numbered/bullet lists and rules.
"""
import html
import re
import subprocess
import sys
from pathlib import Path

DIR = Path(__file__).resolve().parent.parent / "docs/submission"
DOCS = ["Bridge-产品说明.md", "Bridge-product.md"]
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

CSS = """
@page { size: A4; margin: 16mm 15mm 16mm 15mm; }
body { font-family: Inter, -apple-system, "PingFang SC", "Hiragino Sans", "Helvetica Neue", Arial, sans-serif;
       font-size: 10.3pt; line-height: 1.6; color: #16181d; }
h1 { font-size: 24pt; margin: 0 0 6px; letter-spacing: -0.01em; }
h1 + p strong { font-size: 12pt; }
h2 { font-size: 14.5pt; margin: 22px 0 8px; padding-top: 6px; border-top: 1px solid #e5e7eb; break-after: avoid; }
h3 { font-size: 12pt; margin: 16px 0 6px; break-after: avoid; }
p { margin: 6px 0; }
a { color: #0f766e; text-decoration: none; }
code { font-family: "SF Mono", Menlo, monospace; font-size: 0.88em; background: #f3f4f6; padding: 1px 4px; border-radius: 4px; }
blockquote { margin: 8px 0; padding: 6px 12px; border-left: 3px solid #8b5cf6; background: #f7f5ff; border-radius: 0 6px 6px 0; }
blockquote p { margin: 3px 0; }
table { border-collapse: collapse; width: 100%; margin: 8px 0; font-size: 9.6pt; break-inside: auto; }
th, td { border: 1px solid #e5e7eb; padding: 5px 8px; vertical-align: top; text-align: left; }
th { background: #f6f7f9; }
td:first-child, th:first-child { min-width: 5.5em; }
hr + h2 { border-top: 0; padding-top: 0; }
tr { break-inside: avoid; }
ul, ol { margin: 6px 0; padding-left: 22px; }
li { margin: 2px 0; }
hr { border: 0; border-top: 1px solid #e5e7eb; margin: 16px 0; }
img { max-width: 100%; }
p > img { display: block; margin: 8px auto; max-height: 92mm; }
table.shots { border: 0; }
table.shots td { display: block; border: 0; padding: 4px 0 14px; font-size: 9.5pt; color: #444; break-inside: avoid; }
table.shots td:empty { display: none; }
table.shots img { display: block; max-height: 112mm; margin: 0 auto 4px; border: 1px solid #e5e7eb; border-radius: 6px; margin-bottom: 4px; }
.shots-h { break-before: page; }
"""


def inline(s: str) -> str:
    s = html.escape(s, quote=False)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", r'<img alt="\1" src="\2">', s)
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", s)
    s = re.sub(r"(?<![\"=>])(https?://[^\s<)）]+)", r'<a href="\1">\1</a>', s)
    return s


def cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def convert(md: str) -> str:
    lines, out, i = md.splitlines(), [], 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
        elif line.startswith("#"):
            n = len(line) - len(line.lstrip("#"))
            text = line[n:].strip()
            cls = ' class="shots-h"' if text in ("Screenshots", "截图") else ""
            out.append(f"<h{n}{cls}>{inline(text)}</h{n}>")
            i += 1
        elif line.strip() == "---":
            out.append("<hr>")
            i += 1
        elif line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append(cells(lines[i]))
                i += 1
            head, body = rows[0], [r for r in rows[2:]]
            shots = all(not h for h in head)
            t = ['<table class="shots">' if shots else "<table>"]
            if not shots:
                t.append("<tr>" + "".join(f"<th>{inline(h)}</th>" for h in head) + "</tr>")
            for r in body:
                t.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>")
            out.append("".join(t) + "</table>")
        elif line.startswith(">"):
            q = []
            while i < len(lines) and lines[i].startswith(">"):
                q.append(lines[i][1:].strip())
                i += 1
            out.append("<blockquote>" + "".join(f"<p>{inline(x)}</p>" for x in q if x) + "</blockquote>")
        elif re.match(r"\s*(- |\d+\. )", line):
            stack, items = [], []  # stack of (indent, tag)
            while i < len(lines) and re.match(r"\s*(- |\d+\. )", lines[i]):
                m = re.match(r"(\s*)(- |\d+\. )(.*)", lines[i])
                ind, tag, text = len(m.group(1)), ("ul" if m.group(2) == "- " else "ol"), m.group(3)
                if not stack or ind > stack[-1][0]:
                    items.append(f"<{tag}>")
                    stack.append((ind, tag))
                else:
                    while stack and ind < stack[-1][0]:
                        items.append(f"</li></{stack.pop()[1]}>")
                    items.append("</li>")
                items.append(f"<li>{inline(text)}")
                i += 1
            while stack:
                items.append(f"</li></{stack.pop()[1]}>")
            out.append("".join(items))
        else:
            para = []
            while i < len(lines) and lines[i].strip() and not re.match(r"(#|\||>|---$|\s*(- |\d+\. ))", lines[i]):
                para.append(inline(lines[i].strip()))
                i += 1
            out.append("<p>" + "<br>".join(para) + "</p>")
    return "\n".join(out)


def main() -> None:
    for name in DOCS:
        src = DIR / name
        title = src.read_text(encoding="utf-8").splitlines()[0].lstrip("# ").strip()
        page = (f'<!doctype html><html lang="{"zh" if "说明" in name else "en"}"><head><meta charset="utf-8">'
                f"<title>{html.escape(title)}</title><style>{CSS}</style></head><body>"
                f"{convert(src.read_text(encoding='utf-8'))}</body></html>")
        page_file = src.with_suffix(".html")
        page_file.write_text(page, encoding="utf-8")
        pdf = src.with_suffix(".pdf")
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--allow-file-access-from-files",
                        f"--print-to-pdf={pdf}", page_file.as_uri()], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
        size = pdf.stat().st_size / 1e6
        print(f"{pdf.name}: {size:.2f} MB")
        if size >= 10:
            sys.exit(f"{pdf.name} is over 10 MB")


if __name__ == "__main__":
    main()
