"""
Builds Etsy-ready printable PDF (US Letter, 8.5x11).
Type dispatches to the right layout: planner, tracker, checklist, log.
"""

from pathlib import Path
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, PageBreak
)

PAGE_W, PAGE_H = letter  # 8.5 x 11 inches
MARGIN = 0.6 * inch

ACCENT = colors.HexColor("#4A90D9")
LIGHT = colors.HexColor("#F0F4FA")
DARK = colors.HexColor("#1a1a1a")
GRAY = colors.HexColor("#888888")
LINE = colors.HexColor("#DDDDDD")


def base_styles():
    return {
        "title": ParagraphStyle("PT", fontName="Helvetica-Bold", fontSize=20, leading=26,
                                 alignment=TA_CENTER, textColor=DARK, spaceAfter=4),
        "subtitle": ParagraphStyle("PS", fontName="Helvetica", fontSize=11, leading=15,
                                    alignment=TA_CENTER, textColor=GRAY, spaceAfter=16),
        "section": ParagraphStyle("PH", fontName="Helvetica-Bold", fontSize=10,
                                   textColor=ACCENT, spaceBefore=10, spaceAfter=4),
        "label": ParagraphStyle("PL", fontName="Helvetica", fontSize=9,
                                 textColor=GRAY, spaceAfter=2),
        "body": ParagraphStyle("PB", fontName="Helvetica", fontSize=10, leading=14,
                                textColor=DARK),
    }


def line_row(label: str = "", height: float = 0.32) -> list:
    return [[label, ""]]


def make_line_table(rows: list[list], col_widths: list[float]) -> Table:
    t = Table(rows, colWidths=[w * inch for w in col_widths])
    t.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("TEXTCOLOR", (0, 0), (0, -1), GRAY),
        ("LINEBELOW", (1, 0), (1, -1), 0.5, LINE),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
    ]))
    return t


def build_cover_page(title: str, subtitle: str, styles: dict) -> list:
    return [
        Spacer(1, 2 * inch),
        Paragraph(title, styles["title"]),
        Spacer(1, 0.15 * inch),
        HRFlowable(width="40%", thickness=2, color=ACCENT, hAlign="CENTER"),
        Spacer(1, 0.15 * inch),
        Paragraph(subtitle, styles["subtitle"]),
        PageBreak(),
    ]


def build_planner_pages(count: int, styles: dict) -> list:
    """Daily planner pages: date, top priorities, schedule blocks, notes, reflection."""
    story = []
    for _ in range(count):
        story.append(Paragraph("TODAY'S FOCUS", styles["section"]))
        story.append(make_line_table([["Date:", ""], ["Energy level:", ""]], [1.2, 5.3]))
        story.append(Spacer(1, 8))

        story.append(Paragraph("TOP 3 PRIORITIES", styles["section"]))
        for i in range(1, 4):
            story.append(make_line_table([[f"{i}.", ""]], [0.3, 6.2]))
        story.append(Spacer(1, 8))

        story.append(Paragraph("SCHEDULE", styles["section"]))
        times = ["7:00", "8:00", "9:00", "10:00", "11:00", "12:00",
                 "1:00", "2:00", "3:00", "4:00", "5:00", "6:00", "7:00", "8:00"]
        rows = [[f"{t}", ""] for t in times]
        t = Table(rows, colWidths=[0.7 * inch, 6.0 * inch])
        t.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("TEXTCOLOR", (0, 0), (0, -1), GRAY),
            ("LINEBELOW", (1, 0), (1, -1), 0.3, LINE),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 1),
        ]))
        story.append(t)
        story.append(Spacer(1, 8))

        story.append(Paragraph("NOTES & BRAIN DUMP", styles["section"]))
        for _ in range(5):
            story.append(make_line_table([["", ""]], [0.3, 6.4]))

        story.append(Spacer(1, 8))
        story.append(Paragraph("END OF DAY REFLECTION", styles["section"]))
        story.append(make_line_table([
            ["What went well?", ""],
            ["What to do differently?", ""],
            ["Tomorrow's #1 priority:", ""],
        ], [1.8, 4.7]))

        story.append(PageBreak())
    return story


def build_tracker_pages(count: int, styles: dict) -> list:
    """Habit/progress tracker: weekly habit grid + notes."""
    story = []
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    habits = ["Habit 1", "Habit 2", "Habit 3", "Habit 4", "Habit 5"]

    for week in range(1, count + 1):
        story.append(Paragraph(f"WEEK {week}", styles["section"]))
        story.append(make_line_table([["Dates:", ""], ["Goal for this week:", ""]], [1.2, 5.3]))
        story.append(Spacer(1, 10))

        # Habit grid
        header = ["HABIT"] + days + ["✓"]
        rows = [header]
        for h in habits:
            rows.append([h] + ["☐"] * 7 + [""])

        col_widths = [2.0] + [0.6] * 7 + [0.5]
        t = Table(rows, colWidths=[w * inch for w in col_widths])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), LIGHT),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTNAME", (0, 1), (0, -1), "Helvetica"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("TEXTCOLOR", (0, 0), (-1, 0), DARK),
            ("GRID", (0, 0), (-1, -1), 0.3, LINE),
            ("ALIGN", (1, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(t)
        story.append(Spacer(1, 12))

        story.append(Paragraph("WEEKLY NOTES", styles["section"]))
        for _ in range(6):
            story.append(make_line_table([["", ""]], [0.3, 6.4]))

        story.append(PageBreak())
    return story


def build_checklist_pages(count: int, styles: dict) -> list:
    """Repeating checklist pages with checkbox rows."""
    items = [
        "Put phone on Do Not Disturb",
        "Tidy workspace for tomorrow",
        "Review tomorrow's priorities",
        "Prepare tomorrow's clothes / bag",
        "Write down any open loops (worries, tasks)",
        "10 min screen-free wind-down",
        "Dim lights at least 30 min before bed",
        "No caffeine after 2pm (check-in)",
        "Set a consistent wake time",
        "Identify tomorrow's #1 task",
        "Note one win from today",
        "Body scan / breathing exercise",
    ]
    story = []
    for _ in range(count):
        story.append(make_line_table([["Date:", ""], ["Mood before:", ""]], [1.0, 5.5]))
        story.append(Spacer(1, 8))
        story.append(Paragraph("EVENING CHECKLIST", styles["section"]))
        story.append(Spacer(1, 4))

        rows = [["☐  " + item, ""] for item in items]
        t = Table(rows, colWidths=[5.5 * inch, 1.0 * inch])
        t.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("LINEBELOW", (0, 0), (-1, -1), 0.3, LINE),
        ]))
        story.append(t)
        story.append(Spacer(1, 12))

        story.append(Paragraph("TONIGHT'S REFLECTION", styles["section"]))
        story.append(make_line_table([
            ["One win today:", ""],
            ["Open loop to release:", ""],
            ["Tomorrow's #1:", ""],
        ], [1.8, 4.7]))

        story.append(PageBreak())
    return story


def build_log_pages(count: int, styles: dict) -> list:
    """Weekly log for chicken keeping: egg count, health notes, feed, weather."""
    story = []
    for week in range(1, count + 1):
        story.append(Paragraph(f"WEEK {week}", styles["section"]))
        story.append(make_line_table([["Dates:", ""], ["Season / Weather:", ""]], [1.5, 5.0]))
        story.append(Spacer(1, 8))

        story.append(Paragraph("EGG PRODUCTION", styles["section"]))
        days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun", "Total"]
        rows = [days, [""] * 8]
        t = Table(rows, colWidths=[0.8 * inch] * 8)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), LIGHT),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.3, LINE),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(t)
        story.append(Spacer(1, 8))

        story.append(Paragraph("FLOCK HEALTH NOTES", styles["section"]))
        for _ in range(5):
            story.append(make_line_table([["", ""]], [0.3, 6.4]))

        story.append(Spacer(1, 6))
        story.append(Paragraph("FEED & SUPPLIES", styles["section"]))
        story.append(make_line_table([
            ["Feed used (lbs):", ""],
            ["Supplies purchased:", ""],
            ["Next purchase needed:", ""],
        ], [2.0, 4.5]))

        story.append(Spacer(1, 6))
        story.append(Paragraph("OBSERVATIONS & ACTIONS", styles["section"]))
        for _ in range(4):
            story.append(make_line_table([["", ""]], [0.3, 6.4]))

        story.append(PageBreak())
    return story


BUILDERS = {
    "planner": build_planner_pages,
    "tracker": build_tracker_pages,
    "checklist": build_checklist_pages,
    "log": build_log_pages,
}


def build_printable_pdf(book: dict, output_dir: Path) -> Path:
    printable = book["companion_printable"]
    ptype = printable["type"]
    target_pages = printable["pages"]

    styles = base_styles()
    pdf_path = output_dir / "printable.pdf"

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=letter,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=MARGIN,
        bottomMargin=MARGIN,
        title=printable["title"],
    )

    story = build_cover_page(printable["title"], book["title"], styles)

    builder = BUILDERS.get(ptype)
    if not builder:
        raise ValueError(f"Unknown printable type: {ptype}")

    # Estimate ~1 page per iteration for most types; adjust as needed
    story += builder(target_pages - 1, styles)

    doc.build(story)
    print(f"  Printable PDF: {pdf_path}")
    return pdf_path
