"""
Assembles a KDP-ready ebook PDF from manuscript.md + cover image + interior images.
Output: 6x9 inch PDF, print-ready.
"""

import json
import re
import textwrap
from pathlib import Path
from PIL import Image as PILImage, ImageDraw, ImageFont

from reportlab.lib.pagesizes import inch
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from typing import Optional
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

        if line.startswith("### "):
            flowables.append(Spacer(1, 4))
            flowables.append(Paragraph(line[4:], styles["section_header"]))
        elif line.startswith("## "):
            flowables.append(Spacer(1, 6))
            flowables.append(Paragraph(line[3:], styles["section_header"]))
        elif line.startswith("# "):
            # Chapter title — handled separately by build_ebook_pdf, skip
            pass
        elif line.startswith("- ") or line.startswith("* "):
            item = line[2:]
            item = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", item)
            flowables.append(Paragraph(f"• {item}", styles["body"]))
        elif re.match(r"^\d+\. ", line):
            item = re.sub(r"^\d+\. ", "", line)
            item = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", item)
            num = line.split(".")[0]
            flowables.append(Paragraph(f"{num}. {item}", styles["body"]))
        elif line.strip() in ("", "---"):
            flowables.append(Spacer(1, 6))
        else:
            if line.strip():
                formatted = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", line)
                formatted = re.sub(r"\*([^*]+)\*", r"<i>\1</i>", formatted)
                flowables.append(Paragraph(formatted, styles["body"]))

    return flowables


def parse_manuscript(manuscript_path: Path) -> list[dict]:
    """Parse manuscript.md into list of {title, text} chapter dicts."""
    text = manuscript_path.read_text()
    chapters = []
    current = None

    for line in text.split("\n"):
        if line.startswith("# Chapter "):
            title = line[2:].strip()
            # Skip if same title as current chapter (LLM repeated the heading)
            if current and current["title"] == title:
                continue
            if current:
                chapters.append(current)
            current = {"title": title, "lines": []}
        elif current is not None:
            current["lines"].append(line)

    if current:
        chapters.append(current)

    for ch in chapters:
        ch["text"] = "\n".join(ch["lines"])

    return chapters


def build_cover_image(book: dict, raw_cover_path: Path, output_dir: Path) -> Path:
    """Composite title + author text onto the raw cover image. Returns path to finished cover."""
    out_path = output_dir / "cover.jpg"
    img = PILImage.open(raw_cover_path).convert("RGBA")
    w, h = img.size

    from PIL import ImageFont

    # --- Fonts ---
    try:
        font_path = "/System/Library/Fonts/Helvetica.ttc"
        title_font = ImageFont.truetype(font_path, size=int(w * 0.075))
        subtitle_font = ImageFont.truetype(font_path, size=int(w * 0.036))
        author_font = ImageFont.truetype(font_path, size=int(w * 0.038))
    except Exception:
        title_font = ImageFont.load_default()
        subtitle_font = title_font
        author_font = title_font

    # --- Niche-based accent color ---
    niche_colors = {
        "adhd-productivity": (52, 120, 190),    # blue
        "homesteading":      (74, 130, 74),     # green
        "health-wellness":   (42, 150, 180),    # teal
        "van-life":          (190, 110, 42),    # warm orange
    }
    accent = niche_colors.get(book.get("niche", ""), (50, 50, 80))
    accent_dark = tuple(max(0, c - 40) for c in accent)

    # --- Title bar height (fits all title lines) ---
    title_lines = textwrap.wrap(book["title"], width=20)
    line_h = int(w * 0.092)
    pad = int(w * 0.06)
    title_bar_h = pad + len(title_lines) * line_h + pad

    # --- Draw title bar (solid color, top) ---
    canvas = img.copy()
    bar = PILImage.new("RGBA", (w, title_bar_h), accent + (245,))
    canvas.paste(bar, (0, 0))

    # --- Draw bottom author bar ---
    author_bar_h = int(h * 0.09)
    abar = PILImage.new("RGBA", (w, author_bar_h), accent_dark + (240,))
    canvas.paste(abar, (0, h - author_bar_h))

    draw = ImageDraw.Draw(canvas)

    # --- Title text (white, centered in bar) ---
    y = pad
    for line in title_lines:
        bbox = draw.textbbox((0, 0), line, font=title_font)
        text_w = bbox[2] - bbox[0]
        x = (w - text_w) // 2
        draw.text((x, y), line, font=title_font, fill=(255, 255, 255))
        y += line_h

    # --- Subtitle (just below title bar, on image with semi-transparent backing) ---
    if book.get("subtitle"):
        sub_lines = textwrap.wrap(book["subtitle"], width=32)
        sub_h = len(sub_lines) * int(w * 0.046) + int(w * 0.03)
        sub_bg = PILImage.new("RGBA", (w, sub_h), (0, 0, 0, 140))
        canvas.paste(sub_bg, (0, title_bar_h), sub_bg)
        sy = title_bar_h + int(w * 0.015)
        draw = ImageDraw.Draw(canvas)
        for line in sub_lines:
            bbox = draw.textbbox((0, 0), line, font=subtitle_font)
            text_w = bbox[2] - bbox[0]
            x = (w - text_w) // 2
            draw.text((x, sy), line, font=subtitle_font, fill=(230, 230, 230))
            sy += int(w * 0.046)

    # --- Author text (centered in bottom bar) ---
    draw = ImageDraw.Draw(canvas)
    bbox = draw.textbbox((0, 0), book["author"], font=author_font)
    text_w = bbox[2] - bbox[0]
    x = (w - text_w) // 2
    ay = h - author_bar_h + (author_bar_h - (bbox[3] - bbox[1])) // 2
    draw.text((x, ay), book["author"], font=author_font, fill=(255, 255, 255))

    canvas.convert("RGB").save(out_path, "JPEG", quality=95)
    print(f"  Cover image: {out_path}")
    return out_path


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
    for i, ch in enumerate(chapters, 1):
        display = re.sub(r"^Chapter \d+: ", "", ch["title"])
        flowables.append(Paragraph(f"{i}.  {display}", styles["toc_entry"]))
    flowables.append(PageBreak())
    return flowables


def insert_interior_image(interior_images: list, chapter_num: int) -> Optional[Image]:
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

    # Build finished cover image (raw + text overlay)
    raw_cover = image_paths.get("cover_raw")
    if raw_cover and Path(raw_cover).exists():
        build_cover_image(book, Path(raw_cover), output_dir)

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
