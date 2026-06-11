"""
Assembles a KDP-ready ebook PDF from manuscript.md + cover image + interior images.
Output: 6x9 inch PDF, print-ready.
"""

import json
import re
from pathlib import Path
from PIL import Image as PILImage

from reportlab.lib.pagesizes import inch
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Image, PageBreak,
    HRFlowable, KeepTogether
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY

PAGE_W = 6 * inch
PAGE_H = 9 * inch
MARGIN = 0.75 * inch


def build_styles():
    base = getSampleStyleSheet()
    styles = {
        "title": ParagraphStyle(
            "BookTitle",
            fontName="Helvetica-Bold",
            fontSize=24,
            leading=30,
            alignment=TA_CENTER,
            spaceAfter=12,
            textColor=colors.HexColor("#1a1a1a"),
        ),
        "subtitle": ParagraphStyle(
            "BookSubtitle",
            fontName="Helvetica",
            fontSize=13,
            leading=18,
            alignment=TA_CENTER,
            spaceAfter=6,
            textColor=colors.HexColor("#555555"),
        ),
        "author": ParagraphStyle(
            "Author",
            fontName="Helvetica",
            fontSize=11,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#777777"),
        ),
        "chapter_title": ParagraphStyle(
            "ChapterTitle",
            fontName="Helvetica-Bold",
            fontSize=18,
            leading=24,
            spaceBefore=24,
            spaceAfter=16,
            textColor=colors.HexColor("#1a1a1a"),
        ),
        "section_header": ParagraphStyle(
            "SectionHeader",
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=18,
            spaceBefore=16,
            spaceAfter=8,
            textColor=colors.HexColor("#2a2a2a"),
        ),
        "body": ParagraphStyle(
            "Body",
            fontName="Helvetica",
            fontSize=11,
            leading=17,
            spaceBefore=0,
            spaceAfter=10,
            alignment=TA_JUSTIFY,
            textColor=colors.HexColor("#1a1a1a"),
        ),
        "bold_inline": ParagraphStyle(
            "BoldInline",
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=17,
            spaceAfter=10,
            alignment=TA_JUSTIFY,
        ),
        "toc_entry": ParagraphStyle(
            "TOCEntry",
            fontName="Helvetica",
            fontSize=11,
            leading=20,
            textColor=colors.HexColor("#333333"),
        ),
        "toc_title": ParagraphStyle(
            "TOCTitle",
            fontName="Helvetica-Bold",
            fontSize=16,
            leading=22,
            spaceAfter=20,
            textColor=colors.HexColor("#1a1a1a"),
        ),
    }
    return styles


def parse_markdown(text: str, styles: dict) -> list:
    """Convert markdown text to reportlab flowables."""
    flowables = []
    for line in text.split("\n"):
        line = line.rstrip()

        if line.startswith("## "):
            flowables.append(Spacer(1, 6))
            flowables.append(Paragraph(line[3:], styles["section_header"]))
        elif line.startswith("# "):
            # Chapter title — handled separately, skip here
            pass
        elif line.startswith("**") and line.endswith("**") and len(line) > 4:
            clean = line[2:-2]
            flowables.append(Paragraph(f"<b>{clean}</b>", styles["body"]))
        elif line.startswith("- ") or line.startswith("* "):
            item = line[2:]
            item = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", item)
            flowables.append(Paragraph(f"• {item}", styles["body"]))
        elif line.strip() == "" or line.strip() == "---":
            flowables.append(Spacer(1, 6))
        else:
            if line.strip():
                # Inline bold
                formatted = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", line)
                flowables.append(Paragraph(formatted, styles["body"]))

    return flowables


def parse_manuscript(manuscript_path: Path) -> list[dict]:
    """Parse manuscript.md into list of {title, text} chapter dicts."""
    text = manuscript_path.read_text()
    chapters = []
    current = None

    for line in text.split("\n"):
        if line.startswith("# Chapter "):
            if current:
                chapters.append(current)
            title = line[2:].strip()
            current = {"title": title, "lines": []}
        elif current is not None:
            current["lines"].append(line)

    if current:
        chapters.append(current)

    for ch in chapters:
        ch["text"] = "\n".join(ch["lines"])

    return chapters


def build_cover_page(book: dict, styles: dict) -> list:
    flowables = [
        Spacer(1, 1.5 * inch),
        Paragraph(book["title"], styles["title"]),
        Spacer(1, 0.2 * inch),
        Paragraph(book["subtitle"], styles["subtitle"]),
        Spacer(1, 0.5 * inch),
        HRFlowable(width="60%", thickness=1, color=colors.HexColor("#cccccc"), hAlign="CENTER"),
        Spacer(1, 0.5 * inch),
        Paragraph(book["author"], styles["author"]),
        PageBreak(),
    ]
    return flowables


def build_toc(chapters: list[dict], styles: dict) -> list:
    flowables = [
        Paragraph("Contents", styles["toc_title"]),
        Spacer(1, 0.1 * inch),
    ]
    for ch in chapters:
        # Strip "Chapter N: " prefix for cleaner TOC display
        display = re.sub(r"^Chapter \d+: ", "", ch["title"])
        flowables.append(Paragraph(display, styles["toc_entry"]))
    flowables.append(PageBreak())
    return flowables


def insert_interior_image(interior_images: list, chapter_num: int) -> Image | None:
    for img in interior_images:
        if img["chapter"] == chapter_num:
            try:
                pil = PILImage.open(img["path"])
                w, h = pil.size
                max_w = 4.0 * inch
                ratio = max_w / w
                return Image(str(img["path"]), width=max_w, height=h * ratio)
            except Exception:
                return None
    return None


def build_ebook_pdf(book: dict, output_dir: Path, image_paths: dict) -> Path:
    manuscript_path = output_dir / "manuscript.md"
    chapters = parse_manuscript(manuscript_path)
    styles = build_styles()

    interior_images = image_paths.get("interior", [])

    pdf_path = output_dir / "ebook.pdf"
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=(PAGE_W, PAGE_H),
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=MARGIN,
        bottomMargin=MARGIN,
        title=book["title"],
        author=book["author"],
    )

    story = []
    story += build_cover_page(book, styles)
    story += build_toc(chapters, styles)

    for i, ch in enumerate(chapters):
        story.append(PageBreak())
        story.append(Paragraph(ch["title"], styles["chapter_title"]))
        story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#dddddd")))
        story.append(Spacer(1, 12))

        # Insert interior image after chapter title if one exists for this chapter
        ch_num = i + 1
        img = insert_interior_image(interior_images, ch_num)
        if img:
            story.append(img)
            story.append(Spacer(1, 12))

        story += parse_markdown(ch["text"], styles)

    doc.build(story)
    print(f"  Ebook PDF: {pdf_path}")
    return pdf_path
