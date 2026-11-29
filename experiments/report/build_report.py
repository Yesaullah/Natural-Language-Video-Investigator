"""Make a Word and a printable HTML copy of report/draft.md.

    python -B experiments/report/build_report.py

Needs python-docx and markdown-it-py, which are not in the project environment (use a Python that
has them). Output goes to report/build/. Relative links become plain text, since the copies are read
away from the repository.
"""

from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.shared import Cm, Pt
from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "report/draft.md"
OUTPUT = ROOT / "report/build"

STYLE = """
@page{size:A4;margin:18mm}
body{font:10.5pt/1.45 Calibri,'Segoe UI',sans-serif;color:#111;max-width:174mm;margin:0 auto}
h1{font-size:19pt}h2{font-size:14pt;margin-top:18pt}h3{font-size:12pt}h1,h2,h3{break-after:avoid}
table{border-collapse:collapse;width:100%;font-size:9pt;margin:8pt 0}tr{break-inside:avoid}
th,td{border-bottom:1px solid #bbb;padding:3pt 5pt;text-align:left;vertical-align:top}
code{font-family:Consolas,monospace;font-size:.92em;overflow-wrap:anywhere}a{color:inherit;text-decoration:none}
"""


def add_inline(paragraph, token):
    bold = italic = False
    for child in token.children or []:
        if child.type in ("strong_open", "strong_close"):
            bold = child.type == "strong_open"
        elif child.type in ("em_open", "em_close"):
            italic = child.type == "em_open"
        elif child.type in ("text", "code_inline", "softbreak", "hardbreak"):
            run = paragraph.add_run(" " if child.type.endswith("break") else child.content)
            run.bold, run.italic = bold, italic
            if child.type == "code_inline":
                run.font.name = "Consolas"


def word(tokens, path):
    document = Document()
    page = document.sections[0]
    page.page_width, page.page_height = Cm(21), Cm(29.7)
    page.left_margin = page.right_margin = page.top_margin = page.bottom_margin = Cm(1.8)
    document.styles["Normal"].font.name = "Calibri"
    document.styles["Normal"].font.size = Pt(10.5)
    lists, rows, row, heading = [], None, None, None
    for token in tokens:
        kind = token.type
        if kind == "heading_open":
            heading = int(token.tag[1])
        elif kind in ("bullet_list_open", "ordered_list_open"):
            lists.append("List Bullet" if kind.startswith("bullet") else "List Number")
        elif kind in ("bullet_list_close", "ordered_list_close"):
            lists.pop()
        elif kind == "table_open":
            rows = []
        elif kind == "tr_open":
            row = []
        elif kind == "tr_close":
            rows.append(row)
        elif kind == "table_close":
            table = document.add_table(rows=len(rows), cols=len(rows[0]))
            table.style = "Light Grid Accent 1"
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            for r, cells in enumerate(rows):
                for c, inline in enumerate(cells):
                    paragraph = table.cell(r, c).paragraphs[0]
                    add_inline(paragraph, inline)
                    for run in paragraph.runs:
                        run.font.size = Pt(9)
            document.add_paragraph()
            rows = row = None
        elif kind == "fence":
            document.add_paragraph().add_run(token.content.rstrip()).font.name = "Consolas"
        elif kind == "inline":
            if rows is not None:
                row.append(token)
                continue
            if heading:
                add_inline(document.add_heading(level=heading - 1), token)
                heading = None
            else:
                add_inline(document.add_paragraph(style=lists[-1] if lists else None), token)
    document.save(path)


def main():
    parser = MarkdownIt("commonmark").enable("table")
    text = SOURCE.read_text(encoding="utf-8-sig")
    tokens = parser.parse(text)
    for token in tokens:
        for child in token.children or []:
            if child.type == "link_open" and not child.attrGet("href").startswith("http"):
                child.attrs.pop("href")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    word(tokens, OUTPUT / "report.docx")
    body = parser.renderer.render(tokens, parser.options, {})
    (OUTPUT / "report.html").write_text(
        "<!doctype html><html lang=en><head><meta charset=utf-8>"
        f"<title>Natural-Language Video Investigator</title><style>{STYLE}</style></head><body>{body}</body></html>",
        encoding="utf-8")
    print(f"Wrote report.docx and report.html to {OUTPUT.relative_to(ROOT).as_posix()}")


if __name__ == "__main__":
    main()
