#!/usr/bin/env python3
"""
Export publication-ready PDFs from docs/conservation_brief.md (EN)
and docs/note_conservation_fr.md (FR) using Markdown + WeasyPrint.
"""

from __future__ import annotations

import re
from pathlib import Path
import markdown
import weasyprint

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = REPO_ROOT / "docs"

CSS = """
@page {
    size: letter;
    margin: 0.42in 0.5in 0.48in 0.5in;
    @bottom-right {
        content: "Page " counter(page) " / " counter(pages);
        font-family: "DejaVu Sans", Arial, sans-serif;
        font-size: 7.5pt;
        color: #64748b;
    }
}

body {
    font-family: "DejaVu Sans", Arial, Helvetica, sans-serif;
    font-size: 8.1pt;
    line-height: 1.26;
    color: #1e293b;
}

h1 {
    font-size: 14.5pt;
    color: #0f172a;
    margin: 0 0 2pt 0;
    padding-bottom: 3pt;
    border-bottom: 2px solid #0284c7;
}

h2 {
    font-size: 10pt;
    color: #0369a1;
    margin: 7pt 0 3pt 0;
    page-break-after: avoid;
}

p {
    margin: 0 0 4pt 0;
}

hr {
    border: none;
    border-top: 1px solid #cbd5e1;
    margin: 4pt 0;
}

ul, ol {
    margin: 2pt 0 4pt 0;
    padding-left: 14pt;
}

li {
    margin-bottom: 1.8pt;
}

img {
    display: block;
    width: 90%;
    height: auto;
    margin: 4pt auto 4pt auto;
    border: 1px solid #cbd5e1;
    border-radius: 3pt;
}

table {
    width: 100%;
    border-collapse: collapse;
    margin: 3.5pt 0 5pt 0;
    font-size: 7.4pt;
    line-height: 1.22;
    page-break-inside: avoid;
}

th {
    background-color: #0f172a;
    color: #f8fafc;
    font-weight: bold;
    text-align: left;
    padding: 3pt 4pt;
    border: 1px solid #334155;
}

td {
    padding: 2.8pt 4pt;
    border: 1px solid #cbd5e1;
    vertical-align: top;
}

tr:nth-child(even) td {
    background-color: #f8fafc;
}

code {
    font-family: "DejaVu Sans Mono", monospace;
    font-size: 7.2pt;
    background-color: #f1f5f9;
    padding: 0.4pt 2pt;
    border-radius: 2pt;
    color: #0f172a;
}
"""


def strip_yaml_frontmatter(text: str) -> str:
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) == 3:
            return parts[2].lstrip()
    return text


def clean_inline_math(text: str) -> str:
    # Replace simple LaTeX math tokens like ($\rho$) with clean Unicode for HTML/PDF
    text = text.replace(r"$\rho$", "ρ")
    text = re.sub(r"\\rho", "ρ", text)
    return text


def render_pdf(md_path: Path, pdf_path: Path) -> None:
    raw = md_path.read_text(encoding="utf-8")
    body_md = clean_inline_math(strip_yaml_frontmatter(raw))
    body_html = markdown.markdown(body_md, extensions=["tables", "fenced_code"])
    full_html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>{CSS}</style>
</head>
<body>
{body_html}
</body>
</html>
"""
    weasyprint.HTML(string=full_html, base_url=str(DOCS_DIR)).write_pdf(str(pdf_path))
    kb = pdf_path.stat().st_size / 1024.0
    print(f"Exported: {pdf_path.relative_to(REPO_ROOT)} ({kb:.1f} KB)")


def main() -> None:
    pairs = [
        (DOCS_DIR / "conservation_brief.md", DOCS_DIR / "conservation_brief.pdf"),
        (DOCS_DIR / "note_conservation_fr.md", DOCS_DIR / "note_conservation_fr.pdf"),
    ]
    for md_path, pdf_path in pairs:
        if not md_path.exists():
            raise FileNotFoundError(f"Markdown brief not found: {md_path}")
        render_pdf(md_path, pdf_path)


if __name__ == "__main__":
    main()
