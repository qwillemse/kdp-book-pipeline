"""
Builds Etsy-ready printable PDF (US Letter, 8.5x11).
Visually polished: color headers, clear sections, usable layout.
"""

from pathlib import Path
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, PageBreak, KeepTogether
)

PAGE_W, PAGE_H = letter
MARGIN = 0.55 * inch
CONTENT_W = PAGE_W - 2 * MARGIN

# Color palette
ACCENT      = colors.HexColor("#2C5F8A")   # deep blue
ACCENT_LIGHT= colors.HexColor("#EBF2FA")   # pale blue fill
ACCENT2     = colors.HexColor("#E8734A")   # warm orange accent
DARK        = colors.HexColor("#1C1C1C")
MID         = colors.HexColor("#555555")
LIGHT_GRAY  = colors.HexColor("#F5F5F5")
LINE        = colors.HexColor("#DDDDDD")
WHITE       = colors.white


def styles():
    return {
        "page_title": ParagraphStyle("PageTitle", fontName="Helvetica-Bold",
            fontSize=11, textColor=WHITE, alignment=TA_LEFT, leading=14),
        "page_date": ParagraphStyle("PageDate", fontName="Helvetica",
            fontSize=9, textColor=colors.HexColor("#BBCCDD"), alignment=TA_RIGHT, leading=14),
        "section_label": ParagraphStyle("SectionLabel", fontName="Helvetica-Bold",
            fontSize=7.5, textColor=ACCENT, spaceBefore=10, spaceAfter=3,
            leading=10, wordWrap='LTR'),
        "body": ParagraphStyle("Body", fontName="Helvetica",
            fontSize=10, leading=14, textColor=DARK),
        "small": ParagraphStyle("Small", fontName="Helvetica",
            fontSize=8, leading=11, textColor=MID),
        "cover_title": ParagraphStyle("CoverTitle", fontName="Helvetica-Bold",
            fontSize=28, leading=34, alignment=TA_CENTER, textColor=DARK, spaceAfter=8),
        "cover_sub": ParagraphStyle("CoverSub", fontName="Helvetica",
            fontSize=13, leading=18, alignment=TA_CENTER, textColor=MID, spaceAfter=6),
        "cover_book": ParagraphStyle("CoverBook", fontName="Helvetica",
            fontSize=10, leading=14, alignment=TA_CENTER, textColor=colors.HexColor("#999999")),
    }


def header_bar(title: str, right_text: str, s: dict) -> Table:
    """Full-width colored header bar with title left, date/label right."""
    t = Table(
        [[Paragraph(title, s["page_title"]), Paragraph(right_text, s["page_date"])]],
        colWidths=[CONTENT_W * 0.65, CONTENT_W * 0.35]
    )
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), ACCENT),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LEFTPADDING", (0, 0), (0, -1), 10),
        ("RIGHTPADDING", (-1, 0), (-1, -1), 10),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    return t


def write_lines(label: str, count: int, s: dict, line_height: float = 0.30) -> list:
    """Labeled write-in lines."""
    items = [Paragraph(label.upper(), s["section_label"])]
    rows = [[""] for _ in range(count)]
    t = Table(rows, colWidths=[CONTENT_W])
    t.setStyle(TableStyle([
        ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE),
        ("BOTTOMPADDING", (0, 0), (-1, -1), int(line_height * 72 * 0.8)),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
    ]))
    items.append(t)
    return items


def checkbox_list(label: str, items_list: list, s: dict, cols: int = 1) -> list:
    """Labeled checkbox list, optionally in 2 columns."""
    flowables = [Paragraph(label.upper(), s["section_label"])]
    if cols == 2:
        pairs = []
        for i in range(0, len(items_list), 2):
            left = f"☐  {items_list[i]}"
            right = f"☐  {items_list[i+1]}" if i + 1 < len(items_list) else ""
            pairs.append([Paragraph(left, s["body"]), Paragraph(right, s["body"])])
        t = Table(pairs, colWidths=[CONTENT_W * 0.5, CONTENT_W * 0.5])
        t.setStyle(TableStyle([
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LINEBELOW", (0, 0), (-1, -1), 0.3, LINE),
        ]))
        flowables.append(t)
    else:
        for item in items_list:
            flowables.append(Paragraph(f"☐  {item}", s["body"]))
            flowables.append(Spacer(1, 4))
    return flowables


def rating_row(label: str, s: dict) -> Table:
    """A row with label + 1–5 circle rating."""
    circles = "○  ○  ○  ○  ○"
    t = Table(
        [[Paragraph(label, s["body"]), Paragraph(circles, s["body"])]],
        colWidths=[CONTENT_W * 0.6, CONTENT_W * 0.4]
    )
    t.setStyle(TableStyle([
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LINEBELOW", (0, 0), (-1, -1), 0.3, LINE),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
    ]))
    return t


# ─── PLANNER ─────────────────────────────────────────────────────────────────

def build_planner_pages(count: int, s: dict) -> list:
    """One planner page per day, everything fits on a single sheet."""
    story = []

    # Compact sub-styles to fit everything on one page
    tiny = ParagraphStyle("tiny", fontName="Helvetica", fontSize=7.5, leading=10, textColor=MID)
    label_s = ParagraphStyle("lbl", fontName="Helvetica-Bold", fontSize=7, leading=9,
                              textColor=ACCENT, spaceBefore=4, spaceAfter=2)

    am_times = ["6 AM", "7 AM", "8 AM", "9 AM", "10 AM", "11 AM", "12 PM"]
    pm_times = ["1 PM", "2 PM", "3 PM", "4 PM", "5 PM", "6 PM", "7 PM"]
    col_t = 0.48 * inch
    col_line = (CONTENT_W / 2) - col_t - 0.05 * inch

    for day in range(1, count + 1):
        items = []

        # ── Header bar ──────────────────────────────────────────────────────
        items.append(header_bar("DAILY FOCUS PLANNER", f"Day {day}  |  Date: ___________", s))

        # ── Check-in strip ──────────────────────────────────────────────────
        checkin = Table([[
            Paragraph("MOOD  ( ) Low  ( ) Med  ( ) High", tiny),
            Paragraph("ENERGY  ( ) Low  ( ) Med  ( ) High", tiny),
            Paragraph("SLEEP _____ hrs", tiny),
        ]], colWidths=[CONTENT_W/3]*3)
        checkin.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), ACCENT_LIGHT),
            ("TOPPADDING",    (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING",   (0, 0), (-1, -1), 6),
        ]))
        items.append(checkin)
        items.append(Spacer(1, 4))

        # ── Top 3 priorities ────────────────────────────────────────────────
        items.append(Paragraph("TODAY'S TOP 3 PRIORITIES", label_s))
        prio_data = [
            [Paragraph(n, s["small"]), ""]
            for n in ["#1", "#2", "#3"]
        ]
        pt = Table(prio_data, colWidths=[0.32*inch, CONTENT_W - 0.32*inch])
        pt.setStyle(TableStyle([
            ("LINEBELOW",     (1, 0), (1, -1), 0.5, LINE),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING",    (0, 0), (-1, -1), 2),
            ("BACKGROUND",    (0, 0), (0, -1), ACCENT_LIGHT),
        ]))
        items.append(pt)
        items.append(Spacer(1, 4))

        # ── 2-column schedule (AM left, PM right) ───────────────────────────
        items.append(Paragraph("SCHEDULE", label_s))

        def sched_col(times):
            rows = [[Paragraph(t, tiny), ""] for t in times]
            t = Table(rows, colWidths=[col_t, col_line])
            t.setStyle(TableStyle([
                ("LINEBELOW",     (1, 0), (1, -1), 0.4, LINE),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING",    (0, 0), (-1, -1), 1),
                ("BACKGROUND",    (0, 0), (0, -1), LIGHT_GRAY),
                ("ROWBACKGROUNDS",(1, 0), (1, -1), [WHITE, LIGHT_GRAY]),
            ]))
            return t

        sched_table = Table(
            [[sched_col(am_times), sched_col(pm_times)]],
            colWidths=[CONTENT_W/2, CONTENT_W/2]
        )
        sched_table.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING",  (1, 0), (1, -1), 6),
        ]))
        items.append(sched_table)
        items.append(Spacer(1, 4))

        # ── Brain dump + Reflection side by side ────────────────────────────
        def note_lines(n):
            rows = [[""] for _ in range(n)]
            t = Table(rows, colWidths=[CONTENT_W * 0.46])
            t.setStyle(TableStyle([
                ("LINEBELOW",     (0, 0), (-1, -1), 0.4, LINE),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING",    (0, 0), (-1, -1), 1),
            ]))
            return t

        ref_data = [
            [Paragraph("One win today:", tiny), ""],
            [Paragraph("Do differently:", tiny), ""],
            [Paragraph("Tomorrow's #1:", tiny), ""],
        ]
        ref_t = Table(ref_data, colWidths=[1.1*inch, (CONTENT_W*0.46) - 1.1*inch])
        ref_t.setStyle(TableStyle([
            ("LINEBELOW",     (1, 0), (1, -1), 0.5, LINE),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
            ("TOPPADDING",    (0, 0), (-1, -1), 2),
            ("FONTSIZE",      (0, 0), (-1, -1), 8),
        ]))

        bottom = Table(
            [[
                [Paragraph("BRAIN DUMP / NOTES", label_s), note_lines(8)],
                [Paragraph("END OF DAY REFLECTION", label_s), ref_t],
            ]],
            colWidths=[CONTENT_W * 0.52, CONTENT_W * 0.48]
        )
        bottom.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
        items.append(bottom)

        # ── Full-width extra notes to fill remainder of page ────────────────
        items.append(Spacer(1, 4))
        items.append(Paragraph("NOTES", label_s))
        extra_rows = [[""] for _ in range(6)]
        et = Table(extra_rows, colWidths=[CONTENT_W])
        et.setStyle(TableStyle([
            ("LINEBELOW",     (0, 0), (-1, -1), 0.4, LINE),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
            ("TOPPADDING",    (0, 0), (-1, -1), 1),
        ]))
        items.append(et)

        story += items
        story.append(PageBreak())
    return story


# ─── TRACKER ─────────────────────────────────────────────────────────────────

def build_tracker_pages(count: int, s: dict) -> list:
    story = []
    habit_labels = ["Habit 1", "Habit 2", "Habit 3", "Habit 4", "Habit 5"]
    days = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]

    for week in range(1, count + 1):
        items = []
        items.append(header_bar("WEEKLY HABIT TRACKER", f"Week {week}  |  Dates: ___________", s))
        items.append(Spacer(1, 10))

        # Habit grid
        header_row = [Paragraph("HABIT", s["section_label"])] + \
                     [Paragraph(d, s["section_label"]) for d in days] + \
                     [Paragraph("✓", s["section_label"])]
        rows = [header_row]
        for h in habit_labels:
            rows.append(
                [Paragraph(h, s["body"])] +
                [Paragraph("☐", s["body"]) for _ in days] +
                [Paragraph("", s["body"])]
            )

        col_w = [2.2 * inch] + [0.52 * inch] * 7 + [0.48 * inch]
        t = Table(rows, colWidths=col_w)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), ACCENT),
            ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("ALIGN", (1, 0), (-1, -1), "CENTER"),
            ("GRID", (0, 0), (-1, -1), 0.3, LINE),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, ACCENT_LIGHT]),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
        ]))
        items.append(t)
        items.append(Spacer(1, 12))

        # Weekly goal + score
        goal_table = Table(
            [[
                Paragraph("WEEKLY GOAL:", s["section_label"]),
                Paragraph("", s["body"]),
                Paragraph("COMPLETION:", s["section_label"]),
                Paragraph("___  / 35", s["body"]),
            ]],
            colWidths=[1.1 * inch, CONTENT_W * 0.5, 1.1 * inch, CONTENT_W * 0.2]
        )
        goal_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), ACCENT_LIGHT),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("BOX", (0, 0), (-1, -1), 0.5, LINE),
            ("LINEBELOW", (1, 0), (1, 0), 0.5, ACCENT),
        ]))
        items.append(goal_table)
        items.append(Spacer(1, 12))

        items += write_lines("Weekly Notes & Observations", 6, s)

        story.append(KeepTogether(items))
        story.append(PageBreak())
    return story


# ─── CHECKLIST ───────────────────────────────────────────────────────────────

def build_checklist_pages(count: int, s: dict) -> list:
    checklist_items = [
        "Put phone on Do Not Disturb",
        "Tidy workspace for tomorrow",
        "Review tomorrow's top priority",
        "Prepare clothes / bag for tomorrow",
        "Write down open loops (worries, tasks)",
        "10 min screen-free wind-down activity",
        "Dim lights at least 30 min before bed",
        "No caffeine check (after 2pm = ✗)",
        "Set a consistent wake-up alarm",
        "Identify tomorrow's #1 task",
        "Note one win from today",
        "Body scan or breathing exercise (5 min)",
    ]
    story = []
    for day in range(1, count + 1):
        items = []
        items.append(header_bar("ADHD EVENING WIND-DOWN", f"Day {day}  |  Date: ___________", s))
        items.append(Spacer(1, 8))

        # Quick check-in
        checkin = Table(
            [[
                Paragraph("MOOD  ○ Wired  ○ Neutral  ○ Calm", s["small"]),
                Paragraph("STRESS  ○ High  ○ Medium  ○ Low", s["small"]),
            ]],
            colWidths=[CONTENT_W / 2, CONTENT_W / 2]
        )
        checkin.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), ACCENT_LIGHT),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("BOX", (0, 0), (-1, -1), 0.5, LINE),
        ]))
        items.append(checkin)
        items.append(Spacer(1, 10))

        items.append(Paragraph("EVENING CHECKLIST", s["section_label"]))
        cl_rows = [[Paragraph(f"☐  {item}", s["body"])] for item in checklist_items]
        cl_t = Table(cl_rows, colWidths=[CONTENT_W])
        cl_t.setStyle(TableStyle([
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("LINEBELOW", (0, 0), (-1, -1), 0.3, LINE),
            ("ROWBACKGROUNDS", (0, 0), (-1, -1), [WHITE, LIGHT_GRAY]),
        ]))
        items.append(cl_t)
        items.append(Spacer(1, 10))

        items.append(Paragraph("REFLECTION", s["section_label"]))
        ref_rows = [
            ["One win today:", ""],
            ["Open loop to release:", ""],
            ["Tomorrow's #1:", ""],
            ["Grateful for:", ""],
        ]
        rt = Table(ref_rows, colWidths=[1.5 * inch, CONTENT_W - 1.5 * inch])
        rt.setStyle(TableStyle([
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("TEXTCOLOR", (0, 0), (0, -1), MID),
            ("LINEBELOW", (1, 0), (1, -1), 0.5, LINE),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 16),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
        ]))
        items.append(rt)

        story.append(KeepTogether(items))
        story.append(PageBreak())
    return story


# ─── LOG ─────────────────────────────────────────────────────────────────────

def build_log_pages(count: int, s: dict) -> list:
    story = []
    days = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN", "TOTAL"]

    for week in range(1, count + 1):
        items = []
        items.append(header_bar("CHICKEN KEEPER'S WEEKLY LOG", f"Week {week}  |  Dates: ___________", s))
        items.append(Spacer(1, 8))

        # Weather + flock size
        meta = Table(
            [[
                Paragraph("Season / Weather: ___________", s["small"]),
                Paragraph("Flock size: ___________", s["small"]),
                Paragraph("Avg temp: ___________", s["small"]),
            ]],
            colWidths=[CONTENT_W / 3] * 3
        )
        meta.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), ACCENT_LIGHT),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("BOX", (0, 0), (-1, -1), 0.5, LINE),
        ]))
        items.append(meta)
        items.append(Spacer(1, 10))

        # Egg production grid
        items.append(Paragraph("EGG PRODUCTION", s["section_label"]))
        egg_header = [Paragraph(d, s["section_label"]) for d in days]
        egg_data = [egg_header, [""] * 8]
        col_w = [CONTENT_W / 8] * 8
        et = Table(egg_data, colWidths=col_w)
        et.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), ACCENT),
            ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("GRID", (0, 0), (-1, -1), 0.3, LINE),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
        ]))
        items.append(et)
        items.append(Spacer(1, 10))

        items += write_lines("Flock Health Notes", 4, s)
        items.append(Spacer(1, 6))

        # Feed & supplies
        items.append(Paragraph("FEED & SUPPLIES", s["section_label"]))
        feed_rows = [
            ["Feed used (lbs):", "", "Water refills:", ""],
            ["Supplies bought:", "", "Next purchase:", ""],
        ]
        ft = Table(feed_rows, colWidths=[1.2 * inch, CONTENT_W * 0.27, 1.2 * inch, CONTENT_W * 0.27])
        ft.setStyle(TableStyle([
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("TEXTCOLOR", (0, 0), (0, -1), MID),
            ("TEXTCOLOR", (0, 0), (2, -1), MID),
            ("LINEBELOW", (1, 0), (1, -1), 0.5, LINE),
            ("LINEBELOW", (3, 0), (3, -1), 0.5, LINE),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
        ]))
        items.append(ft)
        items.append(Spacer(1, 6))
        items += write_lines("Observations & Actions", 3, s)

        story.append(KeepTogether(items))
        story.append(PageBreak())
    return story


# ─── COVER PAGE ──────────────────────────────────────────────────────────────

def build_cover_page(title: str, book_title: str, s: dict) -> list:
    return [
        Spacer(1, 1.8 * inch),
        HRFlowable(width="100%", thickness=3, color=ACCENT, hAlign="CENTER"),
        Spacer(1, 0.3 * inch),
        Paragraph(title, s["cover_title"]),
        Spacer(1, 0.2 * inch),
        HRFlowable(width="40%", thickness=1.5, color=ACCENT2, hAlign="CENTER"),
        Spacer(1, 0.3 * inch),
        Paragraph("Undated — Use any time, any year", s["cover_sub"]),
        Spacer(1, 0.8 * inch),
        Paragraph(f"Companion to: {book_title}", s["cover_book"]),
        PageBreak(),
    ]


# ─── DISPATCH ────────────────────────────────────────────────────────────────

BUILDERS = {
    "planner":   build_planner_pages,
    "tracker":   build_tracker_pages,
    "checklist": build_checklist_pages,
    "log":       build_log_pages,
}


def build_printable_pdf(book: dict, output_dir: Path) -> Path:
    printable = book["companion_printable"]
    ptype = printable["type"]
    target_pages = printable["pages"]

    s = styles()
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

    story = build_cover_page(printable["title"], book["title"], s)

    builder = BUILDERS.get(ptype)
    if not builder:
        raise ValueError(f"Unknown printable type: {ptype}")

    story += builder(target_pages - 1, s)
    doc.build(story)
    print(f"  Printable PDF: {pdf_path}")
    return pdf_path
