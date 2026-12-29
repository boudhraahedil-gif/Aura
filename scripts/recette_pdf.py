#!/usr/bin/env python3
"""Generate the downloadable PDF version of docs/recette-manuelle.md."""
import html
import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    PageTemplate,
    Paragraph,
    Preformatted,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "recette-manuelle.md"
OUTPUT = ROOT / "sortie" / "recette-manuelle.pdf"
INK = colors.HexColor("#202820")
GREEN = colors.HexColor("#2f6d54")
PALE = colors.HexColor("#f1f5f0")


def inline_markup(value: str) -> str:
    text = html.escape(value, quote=False)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"`([^`]+)`", r'<font name="Courier" size="7">\1</font>', text)
    text = re.sub(
        r"\[([^\]]+)\]\((https?://[^ )]+)\)",
        r'<link href="\2" color="#2f6d54">\1</link>',
        text,
    )
    return text


def split_table_row(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def make_table(rows: list[list[str]], width: float, styles: dict) -> Table:
    count = len(rows[0])
    if count == 4:
        proportions = [0.07, 0.08, 0.41, 0.44]
    elif count == 2:
        proportions = [0.55, 0.45]
    else:
        proportions = [1 / count] * count
    content = [
        [Paragraph(inline_markup(cell), styles["table_head" if row == 0 else "table_cell"])
         for cell in cells]
        for row, cells in enumerate(rows)
    ]
    table = Table(
        content,
        colWidths=[width * fraction for fraction in proportions],
        repeatRows=1,
        hAlign="LEFT",
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), INK),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PALE]),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#d9e1d8")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return table


def footer(canvas, document):
    canvas.saveState()
    canvas.setFillColor(GREEN)
    canvas.setFont("Helvetica", 8)
    canvas.drawString(14 * mm, 9 * mm, "AURA · Recette manuelle")
    canvas.setFillColor(colors.HexColor("#748074"))
    canvas.drawRightString(landscape(A4)[0] - 14 * mm, 9 * mm, f"Page {document.page}")
    canvas.restoreState()


def build() -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    page_width, page_height = landscape(A4)
    document = BaseDocTemplate(
        str(OUTPUT),
        pagesize=(page_width, page_height),
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=13 * mm,
        bottomMargin=16 * mm,
        title="AURA — Recette manuelle du produit",
        subject="Jeu de tests fonctionnels manuels",
    )
    frame = Frame(
        document.leftMargin,
        document.bottomMargin,
        document.width,
        document.height,
        id="content",
    )
    document.addPageTemplates([PageTemplate(id="main", frames=frame, onPage=footer)])

    base = getSampleStyleSheet()
    styles = {
        "title": ParagraphStyle(
            "TitleFr", parent=base["Title"], fontName="Helvetica-Bold",
            fontSize=19, leading=23, textColor=INK, spaceAfter=8,
        ),
        "heading": ParagraphStyle(
            "HeadingFr", parent=base["Heading2"], fontName="Helvetica-Bold",
            fontSize=13, leading=16, textColor=GREEN, spaceBefore=11, spaceAfter=6,
        ),
        "body": ParagraphStyle(
            "BodyFr", parent=base["BodyText"], fontName="Helvetica",
            fontSize=9, leading=12, textColor=INK, spaceAfter=5,
        ),
        "table_head": ParagraphStyle(
            "TableHeadFr", parent=base["BodyText"], fontName="Helvetica-Bold",
            fontSize=7.2, leading=9, textColor=colors.white,
        ),
        "table_cell": ParagraphStyle(
            "TableCellFr", parent=base["BodyText"], fontName="Helvetica",
            fontSize=7.1, leading=9, textColor=INK,
        ),
    }

    story = []
    table_rows: list[list[str]] = []
    code_lines: list[str] | None = None

    def flush_table():
        nonlocal table_rows
        if table_rows:
            story.append(make_table(table_rows, document.width, styles))
            story.append(Spacer(1, 6))
            table_rows = []

    for line in SOURCE.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            flush_table()
            if code_lines is None:
                code_lines = []
            else:
                story.append(
                    Preformatted(
                        "\n".join(code_lines),
                        ParagraphStyle(
                            "CodeBlock",
                            fontName="Courier",
                            fontSize=7.5,
                            leading=9,
                            backColor=PALE,
                            borderPadding=6,
                        ),
                    )
                )
                story.append(Spacer(1, 5))
                code_lines = None
            continue
        if code_lines is not None:
            code_lines.append(line)
            continue
        if stripped.startswith("|"):
            cells = split_table_row(stripped)
            if cells and all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells):
                continue
            if table_rows and len(cells) != len(table_rows[0]):
                flush_table()
            table_rows.append(cells)
            continue
        flush_table()
        if not stripped:
            continue
        if stripped.startswith("# "):
            story.append(Paragraph(inline_markup(stripped[2:]), styles["title"]))
        elif stripped.startswith("## "):
            story.append(Paragraph(inline_markup(stripped[3:]), styles["heading"]))
        elif stripped.startswith("> "):
            story.append(Paragraph(inline_markup(stripped[2:]), styles["body"]))
        else:
            story.append(Paragraph(inline_markup(stripped), styles["body"]))
    flush_table()
    document.build(story)
    print(f"PDF créé : {OUTPUT.relative_to(ROOT)} ({OUTPUT.stat().st_size} octets)")


if __name__ == "__main__":
    build()
