"""
Printable PDF generation — ReportLab based.

Claude designs the planner (colors, sections, copy) as a JSON spec.
Python renders it deterministically with ReportLab.

Claude controls: color palette, section names/types/sizing, cover messaging, niche-specific content.
Python controls: exact layout, ruled lines, checkboxes, typography, page geometry.
"""

import json
import os
import re
import anthropic
from pathlib import Path
from typing import Optional

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

PAGE_W, PAGE_H = letter  # 612 x 792 pts
MARGIN = 0.5 * inch


# ---------------------------------------------------------------------------
# Step 1 — Claude generates a design spec (JSON)
# ---------------------------------------------------------------------------

SPEC_SCHEMA = {
    "type": "object",
    "required": ["colors", "cover", "sections"],
    "properties": {
        "colors": {
            "type": "object",
            "required": ["primary", "accent", "light", "line", "text"],
            "properties": {
                "primary":  {"type": "string", "description": "Main brand color hex"},
                "accent":   {"type": "string", "description": "Accent/highlight hex"},
                "light":    {"type": "string", "description": "Light background tint hex"},
                "line":     {"type": "string", "description": "Ruled line color hex"},
                "text":     {"type": "string", "description": "Body text hex"},
            }
        },
        "cover": {
            "type": "object",
            "required": ["title", "subtitle", "tagline", "features"],
            "properties": {
                "title":    {"type": "string"},
                "subtitle": {"type": "string"},
                "tagline":  {"type": "string", "description": "One short italic line below subtitle"},
                "features": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "4-6 bullet features shown on the cover",
                    "minItems": 4,
                    "maxItems": 6,
                }
            }
        },
        "sections": {
            "type": "array",
            "description": "Content page sections top to bottom. flex values must sum to 12.",
            "items": {
                "type": "object",
                "required": ["id", "label", "type", "flex"],
                "properties": {
                    "id":        {"type": "string"},
                    "label":     {"type": "string", "description": "Section header shown on page"},
                    "type":      {"type": "string", "enum": ["header", "lines", "checklist", "grid"]},
                    "flex":      {"type": "integer", "description": "Proportional height (1-4)"},
                    "hint":      {"type": "string", "description": "Optional small italic hint text inside section"},
                    "columns":   {"type": "integer", "description": "For grid type: number of columns (2 or 3)"},
                    "col_labels":{"type": "array", "items": {"type": "string"}, "description": "Column headers for grid"},
                }
            }
        }
    }
}


def generate_design_spec(book: dict, printable_brief: str, brand_addendum: str = "") -> dict:
    """Ask Claude to design the planner as a JSON spec."""
    printable = book["companion_printable"]
    brand_section = f"\nBRAND STYLE TO MATCH:\n{brand_addendum}\n" if brand_addendum else ""

    prompt = f"""You are designing a daily planner printable that will be sold on Etsy.
It must look professional and compete with top-selling planners in its niche.

PRODUCT: "{printable['title']}"
NICHE: {book['niche']}
TYPE: {printable['type']}
{brand_section}
BOOK CONTEXT — what the book teaches and what readers should practice daily:
{printable_brief}

Design a planner spec with:

1. COLORS — a palette specific to {book['niche']}. Should feel cohesive and print-friendly (light backgrounds, colored accents only).

2. COVER — compelling title, subtitle, tagline, and 4-6 feature bullets that make buyers want to purchase. Copy should speak to the reader's pain points and desires, not generic productivity language.

3. SECTIONS — 4-6 sections for the daily content page. Rules:
   - First section must be type "header" (date + day picker + focus line), flex 1
   - Use "lines" for free-write areas (brain dump, notes, reflection)
   - Use "checklist" for task/priority lists
   - Use "grid" for structured tracking (time blocks, habit tracker)
   - flex values must sum to exactly 12
   - Section labels should use vocabulary from the book (see brief above)
   - Include a hint (small italic subtext) for sections that benefit from guidance

Return a JSON object matching this exact schema — no explanation, just JSON:
{json.dumps(SPEC_SCHEMA, indent=2)}"""

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2000,
        messages=[{"role": "user", "content": prompt}]
    )
    raw = response.content[0].text.strip()
    raw = re.sub(r"^```(?:json)?\n?", "", raw)
    raw = re.sub(r"\n?```$", "", raw).strip()
    spec = json.loads(raw)

    # Clamp flex sum to 12
    total = sum(s["flex"] for s in spec["sections"])
    if total != 12:
        # Adjust last non-header section
        diff = 12 - total
        for s in reversed(spec["sections"]):
            if s["type"] != "header":
                s["flex"] = max(1, s["flex"] + diff)
                break

    return spec


# ---------------------------------------------------------------------------
# Step 2 — Python renders the spec to PDF with ReportLab
# ---------------------------------------------------------------------------

def _hex(color_str: str) -> colors.HexColor:
    return colors.HexColor(color_str)


def _draw_cover(c: canvas.Canvas, spec: dict, book: dict) -> None:
    """Draw the cover page."""
    col = spec["colors"]
    cov = spec["cover"]
    primary = _hex(col["primary"])
    accent  = _hex(col["accent"])
    light   = _hex(col["light"])
    text_c  = _hex(col["text"])

    W, H = PAGE_W, PAGE_H

    # Light background tint
    c.setFillColor(light)
    c.rect(0, 0, W, H, fill=1, stroke=0)

    # Top accent bar
    c.setFillColor(primary)
    c.rect(0, H - 0.6 * inch, W, 0.6 * inch, fill=1, stroke=0)

    # Bottom accent bar
    c.setFillColor(accent)
    c.rect(0, 0, W, 0.25 * inch, fill=1, stroke=0)

    # Thin vertical left stripe
    c.setFillColor(primary)
    c.rect(MARGIN - 0.15 * inch, 0.25 * inch, 0.08 * inch, H - 0.85 * inch, fill=1, stroke=0)

    # Features box metrics (compute first so we can position text relative to it)
    row_h_tmp = 0.42 * inch
    box_h_tmp = len(cov["features"]) * row_h_tmp + 0.25 * inch
    box_bot_tmp = 0.9 * inch
    box_top_tmp = box_bot_tmp + box_h_tmp

    # Subtle dot-grid pattern in upper third for visual interest
    c.setFillColor(_hex(col["line"]))
    dot_start_y = H - 0.9 * inch
    dot_end_y = box_top_tmp + 2.6 * inch
    dot_gap = 0.22 * inch
    dot_r = 1
    dx = MARGIN + 0.1 * inch
    while dx < W - MARGIN:
        dy = dot_start_y
        while dy > dot_end_y:
            c.circle(dx, dy, dot_r, fill=1, stroke=0)
            dy -= dot_gap
        dx += dot_gap

    # Title sits just above the features box with consistent spacing
    title_y = box_top_tmp + 2.0 * inch

    # Title
    c.setFillColor(primary)
    c.setFont("Helvetica-Bold", 28)
    c.drawCentredString(W / 2, title_y, cov["title"])

    # Subtitle
    c.setFillColor(text_c)
    c.setFont("Helvetica", 16)
    c.drawCentredString(W / 2, title_y - 0.45 * inch, cov["subtitle"])

    # Accent divider
    c.setStrokeColor(accent)
    c.setLineWidth(2)
    c.line(W / 2 - 1 * inch, title_y - 0.7 * inch, W / 2 + 1 * inch, title_y - 0.7 * inch)

    # Tagline
    c.setFillColor(_hex(col["line"]))
    c.setFont("Helvetica-Oblique", 11)
    c.drawCentredString(W / 2, title_y - 1.05 * inch, cov["tagline"])

    # Features box — anchor to bottom so it fills the lower half of the cover
    row_h = 0.42 * inch
    box_h = len(cov["features"]) * row_h + 0.25 * inch
    box_bot = 0.9 * inch
    box_top = box_bot + box_h

    # Light primary fill behind box for visual weight
    c.setFillColor(light)
    c.roundRect(MARGIN, box_bot, W - 2 * MARGIN, box_h, 8, fill=1, stroke=0)
    c.setStrokeColor(_hex(col["line"]))
    c.setLineWidth(0.5)
    c.roundRect(MARGIN, box_bot, W - 2 * MARGIN, box_h, 8, fill=0, stroke=1)

    y = box_top - 0.22 * inch
    for feat in cov["features"]:
        # Strip any leading symbol the model may have included
        feat_text = feat.lstrip("✦ ★ • ▸ →➤").strip()
        c.setFont("Helvetica-Bold", 9)
        c.setFillColor(accent)
        c.drawString(MARGIN + 0.15 * inch, y, "✦")
        c.setFillColor(text_c)
        c.setFont("Helvetica", 9)
        c.drawString(MARGIN + 0.32 * inch, y, feat_text)
        y -= row_h

    # Decorative accent stripe between tagline and box
    stripe_y = box_top + 0.2 * inch
    c.setFillColor(primary)
    c.setStrokeColor(primary)
    c.setLineWidth(0)
    c.rect(MARGIN, stripe_y, (W - 2 * MARGIN) * 0.4, 0.04 * inch, fill=1, stroke=0)
    c.setFillColor(accent)
    c.rect(MARGIN + (W - 2 * MARGIN) * 0.4, stripe_y, (W - 2 * MARGIN) * 0.6, 0.04 * inch, fill=1, stroke=0)

    # Footer
    c.setFillColor(_hex(col["line"]))
    c.setFont("Helvetica", 8)
    c.drawCentredString(W / 2, 0.5 * inch, f"{book['niche']} — undated · print at home · US Letter")

    c.showPage()


def _draw_content_page(c: canvas.Canvas, spec: dict, book: dict) -> None:
    """Draw one content page based on section spec."""
    col = spec["colors"]
    primary = _hex(col["primary"])
    accent  = _hex(col["accent"])
    light   = _hex(col["light"])
    line_c  = _hex(col["line"])
    text_c  = _hex(col["text"])

    W, H = PAGE_W, PAGE_H
    content_top = H - MARGIN
    content_bot = MARGIN
    content_h = content_top - content_bot
    usable_w = W - 2 * MARGIN

    # Thin top bar
    c.setFillColor(primary)
    c.rect(0, H - 0.18 * inch, W, 0.18 * inch, fill=1, stroke=0)

    # Thin bottom bar
    c.setFillColor(accent)
    c.rect(0, 0, W, 0.12 * inch, fill=1, stroke=0)

    sections = spec["sections"]
    total_flex = sum(s["flex"] for s in sections)
    gap = 0.1 * inch
    total_gaps = gap * (len(sections) - 1)
    available_h = content_h - 0.18 * inch - total_gaps  # subtract top bar

    y_cursor = content_top - 0.18 * inch - gap / 2

    for sec in sections:
        sec_h = (sec["flex"] / total_flex) * available_h
        sec_top = y_cursor
        sec_bot = y_cursor - sec_h

        if sec["type"] == "header":
            _draw_header_section(c, sec, MARGIN, sec_bot, usable_w, sec_h, col)
        elif sec["type"] == "lines":
            _draw_lines_section(c, sec, MARGIN, sec_bot, usable_w, sec_h, col)
        elif sec["type"] == "checklist":
            _draw_checklist_section(c, sec, MARGIN, sec_bot, usable_w, sec_h, col)
        elif sec["type"] == "grid":
            _draw_grid_section(c, sec, MARGIN, sec_bot, usable_w, sec_h, col)

        y_cursor = sec_bot - gap

    c.showPage()


def _section_box(c, x, y, w, h, col):
    """Draw the outer box for a section."""
    c.setFillColor(colors.white)
    c.setStrokeColor(_hex(col["line"]))
    c.setLineWidth(0.5)
    c.roundRect(x, y, w, h, 4, fill=1, stroke=1)


def _section_header(c, label, x, y, w, h, col, hint=None):
    """Draw section label bar at top of section."""
    bar_h = 0.22 * inch
    c.setFillColor(_hex(col["light"]))
    c.roundRect(x, y + h - bar_h, w, bar_h, 4, fill=1, stroke=0)
    # Redraw bottom corners square so it blends with box below
    c.rect(x, y + h - bar_h, w, bar_h / 2, fill=1, stroke=0)

    c.setFillColor(_hex(col["primary"]))
    c.setFont("Helvetica-Bold", 8)
    label_w = c.stringWidth(label.upper(), "Helvetica-Bold", 8)
    c.drawString(x + 0.12 * inch, y + h - bar_h + 0.07 * inch, label.upper())

    if hint:
        c.setFont("Helvetica-Oblique", 7)
        hint_w = c.stringWidth(hint, "Helvetica-Oblique", 7)
        available = w - label_w - 0.4 * inch  # space after label
        if hint_w < available:  # only draw if it fits without overlapping
            c.setFillColor(_hex(col["line"]))
            c.drawString(x + w - hint_w - 0.12 * inch, y + h - bar_h + 0.07 * inch, hint)

    return bar_h


def _draw_header_section(c, sec, x, y, w, h, col):
    _section_box(c, x, y, w, h, col)
    bar_h = _section_header(c, sec["label"], x, y, w, h, col)
    inner_y = y + h - bar_h - 0.12 * inch
    inner_x = x + 0.12 * inch
    line_c = _hex(col["line"])
    text_c = _hex(col["text"])

    # Date field
    c.setFillColor(text_c)
    c.setFont("Helvetica-Bold", 8)
    c.drawString(inner_x, inner_y, "DATE")
    c.setStrokeColor(line_c)
    c.setLineWidth(0.5)
    c.line(inner_x + 0.38 * inch, inner_y, inner_x + 2.2 * inch, inner_y)

    # Day picker
    days = ["M", "T", "W", "T", "F", "S", "S"]
    day_x = inner_x + 2.4 * inch
    c.setFont("Helvetica", 7)
    for d in days:
        c.setFillColor(text_c)
        c.drawString(day_x, inner_y, d)
        c.setStrokeColor(line_c)
        c.circle(day_x + 0.04 * inch, inner_y - 0.07 * inch, 0.07 * inch, stroke=1, fill=0)
        day_x += 0.22 * inch

    # Focus line
    focus_y = inner_y - 0.28 * inch
    c.setFillColor(text_c)
    c.setFont("Helvetica-Bold", 8)
    c.drawString(inner_x, focus_y, "TODAY'S FOCUS")
    c.setStrokeColor(_hex(col["accent"]))
    c.setLineWidth(1)
    c.line(inner_x + 1.1 * inch, focus_y, x + w - 0.15 * inch, focus_y)
    c.setLineWidth(0.5)


def _draw_lines_section(c, sec, x, y, w, h, col):
    _section_box(c, x, y, w, h, col)
    bar_h = _section_header(c, sec["label"], x, y, w, h, col, hint=sec.get("hint"))
    inner_top = y + h - bar_h - 0.1 * inch
    inner_bot = y + 0.08 * inch
    line_gap = 0.28 * inch
    line_c = _hex(col["line"])
    c.setStrokeColor(line_c)
    c.setLineWidth(0.4)
    ly = inner_top - line_gap
    while ly > inner_bot:
        c.line(x + 0.12 * inch, ly, x + w - 0.12 * inch, ly)
        ly -= line_gap


def _draw_checklist_section(c, sec, x, y, w, h, col):
    _section_box(c, x, y, w, h, col)
    bar_h = _section_header(c, sec["label"], x, y, w, h, col, hint=sec.get("hint"))
    inner_top = y + h - bar_h - 0.12 * inch
    inner_bot = y + 0.08 * inch
    row_gap = 0.3 * inch
    box_size = 0.13 * inch
    line_c = _hex(col["line"])
    accent = _hex(col["accent"])
    text_c = _hex(col["text"])

    c.setStrokeColor(accent)
    c.setLineWidth(0.8)
    ry = inner_top
    while ry - box_size > inner_bot:
        # Checkbox
        c.rect(x + 0.12 * inch, ry - box_size, box_size, box_size, stroke=1, fill=0)
        # Write line
        c.setStrokeColor(line_c)
        c.setLineWidth(0.4)
        c.line(x + 0.12 * inch + box_size + 0.1 * inch, ry - box_size + 0.02 * inch,
               x + w - 0.12 * inch, ry - box_size + 0.02 * inch)
        c.setStrokeColor(accent)
        c.setLineWidth(0.8)
        ry -= row_gap


def _draw_grid_section(c, sec, x, y, w, h, col):
    _section_box(c, x, y, w, h, col)
    bar_h = _section_header(c, sec["label"], x, y, w, h, col, hint=sec.get("hint"))
    cols = sec.get("columns", 2)
    col_labels = sec.get("col_labels", [])
    inner_top = y + h - bar_h - 0.05 * inch
    inner_bot = y + 0.08 * inch
    inner_x = x + 0.1 * inch
    inner_w = w - 0.2 * inch
    col_w = inner_w / cols
    line_c = _hex(col["line"])
    text_c = _hex(col["text"])
    primary = _hex(col["primary"])

    # Column headers
    header_h = 0.18 * inch if col_labels else 0
    if col_labels:
        for i, lbl in enumerate(col_labels[:cols]):
            cx = inner_x + i * col_w
            c.setFillColor(_hex(col["light"]))
            c.rect(cx, inner_top - header_h, col_w, header_h, fill=1, stroke=0)
            c.setFillColor(primary)
            c.setFont("Helvetica-Bold", 7)
            c.drawCentredString(cx + col_w / 2, inner_top - header_h + 0.05 * inch, lbl.upper())

    # Vertical dividers
    c.setStrokeColor(line_c)
    c.setLineWidth(0.4)
    for i in range(1, cols):
        cx = inner_x + i * col_w
        c.line(cx, inner_top - header_h, cx, inner_bot)

    # Horizontal rows
    row_top = inner_top - header_h
    row_gap = 0.27 * inch
    ry = row_top - row_gap
    while ry > inner_bot:
        c.line(inner_x, ry, inner_x + inner_w, ry)
        ry -= row_gap


def render_printable_pdf(spec: dict, book: dict, output_path: Path, page_count: int) -> None:
    """Render the full printable PDF from a design spec."""
    c = canvas.Canvas(str(output_path), pagesize=letter)
    c.setTitle(spec["cover"]["title"])
    c.setAuthor(book["author"])

    _draw_cover(c, spec, book)

    for _ in range(page_count):
        _draw_content_page(c, spec, book)

    c.save()


# ---------------------------------------------------------------------------
# Step 3 — Style card for brand
# ---------------------------------------------------------------------------

def extract_style_card(spec: dict, book: dict) -> str:
    col = spec["colors"]
    sections = [s["label"] for s in spec["sections"]]
    return (
        f"Color palette: primary {col['primary']}, accent {col['accent']}, "
        f"light background {col['light']}. "
        f"Sections: {', '.join(sections)}. "
        f"Clean ReportLab layout, print-friendly, niche: {book['niche']}."
    )


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def build_printable_pdf(book: dict, output_dir: Path, brand_addendum: str = "") -> Path:
    printable = book["companion_printable"]
    page_count = printable["pages"]
    pdf_path = output_dir / "printable.pdf"
    spec_path = output_dir / "printable_spec.json"

    brief_path = output_dir / "printable_brief.txt"
    printable_brief = brief_path.read_text().strip() if brief_path.exists() else ""

    print(f"  Generating design spec...")
    spec = generate_design_spec(book, printable_brief, brand_addendum=brand_addendum)
    spec_path.write_text(json.dumps(spec, indent=2))
    print(f"  Sections: {[s['label'] for s in spec['sections']]}")

    print(f"  Rendering {page_count + 1} pages (cover + {page_count} content)...")
    render_printable_pdf(spec, book, pdf_path, page_count)

    # Save style card to brand_card.txt
    style_card = extract_style_card(spec, book)
    brand_card_path = output_dir / "brand_card.txt"
    existing = brand_card_path.read_text() if brand_card_path.exists() else ""
    existing = re.sub(r'\[STYLE\].*$', '', existing, flags=re.DOTALL).strip()
    brand_card_path.write_text(f"{existing}\n\n[STYLE]\n{style_card}".strip())

    import fitz
    page_total = len(fitz.open(str(pdf_path)))
    print(f"  Printable PDF: {pdf_path} ({page_total} pages)")
    return pdf_path


def rerender_pdf(spec_path: Path, pdf_path: Path, book: dict) -> None:
    """Re-render PDF from existing spec — no API calls."""
    import fitz
    spec = json.loads(spec_path.read_text())
    printable = book["companion_printable"]
    print(f"  Re-rendering from spec → {pdf_path.name}...")
    render_printable_pdf(spec, book, pdf_path, printable["pages"])
    print(f"  Done ({len(fitz.open(str(pdf_path)))} pages)")
