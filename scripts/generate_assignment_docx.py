"""Generate Word copies of the three assignment Markdown files."""

from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.shared import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
ASSIGNMENTS = (
    "Assignment-1-Voice-Engine",
    "Assignment-2-Tone-Based-ML",
    "Assignment-3-VitalSense-Integration",
)


def inline_text(value: str) -> str:
    value = re.sub(r"\[([^]]+)\]\([^)]*\)", r"\1", value)
    return re.sub(r"[*`]", "", value)


def add_table(document: Document, rows: list[str]) -> None:
    parsed = [[inline_text(cell.strip()) for cell in row.strip().strip("|").split("|")] for row in rows]
    if len(parsed) < 2:
        return
    table = document.add_table(rows=1, cols=len(parsed[0]))
    table.style = "Table Grid"
    for cell, value in zip(table.rows[0].cells, parsed[0], strict=True):
        cell.text = value
    for row in parsed[2:]:
        cells = table.add_row().cells
        for cell, value in zip(cells, row, strict=False):
            cell.text = value


def convert(source: Path, target: Path) -> None:
    document = Document()
    section = document.sections[0]
    section.top_margin = Inches(0.7)
    section.bottom_margin = Inches(0.7)
    section.left_margin = Inches(0.8)
    section.right_margin = Inches(0.8)
    normal = document.styles["Normal"]
    normal.font.name = "Arial"
    normal.font.size = Pt(10)
    if not any(style.name == "Code Block" for style in document.styles):
        code_style = document.styles.add_style("Code Block", WD_STYLE_TYPE.PARAGRAPH)
        code_style.font.name = "Consolas"
        code_style.font.size = Pt(9)

    lines = source.read_text(encoding="utf-8").splitlines()
    index = 0
    in_code = False
    while index < len(lines):
        line = lines[index]
        if line.startswith("```"):
            in_code = not in_code
            index += 1
            continue
        if in_code:
            document.add_paragraph(line, style="Code Block")
            index += 1
            continue
        if line.startswith("|"):
            table_lines = []
            while index < len(lines) and lines[index].startswith("|"):
                table_lines.append(lines[index])
                index += 1
            add_table(document, table_lines)
            continue
        if line.startswith("### "):
            document.add_heading(inline_text(line[4:]), level=3)
        elif line.startswith("## "):
            document.add_heading(inline_text(line[3:]), level=2)
        elif line.startswith("# "):
            document.add_heading(inline_text(line[2:]), level=1)
        elif line.startswith(("- [ ] ", "- [x] ")):
            mark = "☐" if line[3] == " " else "☑"
            document.add_paragraph(f"{mark} {inline_text(line[6:])}", style="List Bullet")
        elif line.startswith("- "):
            document.add_paragraph(inline_text(line[2:]), style="List Bullet")
        elif re.match(r"^\d+\. ", line):
            document.add_paragraph(inline_text(re.sub(r"^\d+\. ", "", line)), style="List Number")
        elif line.strip():
            document.add_paragraph(inline_text(line))
        index += 1
    document.save(target)


def main() -> None:
    for name in ASSIGNMENTS:
        convert(DOCS / f"{name}.md", DOCS / f"{name}.docx")


if __name__ == "__main__":
    main()
