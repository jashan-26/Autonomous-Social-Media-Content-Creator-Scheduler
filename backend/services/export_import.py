"""
backend/services/export_import.py - CSV & PDF Calendar Export / CSV Import
========================================================================
Generates clean CSV exports, minimalist editorial PDF content calendars
(via ReportLab), and imports bulk posts from CSV files.
"""

import csv
import io
from datetime import datetime
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


CSV_COLUMNS = [
    "id", "topic", "platform", "status", "caption", "hashtags",
    "call_to_action", "scheduled_at", "published_at", "recurrence", "tags",
]


def export_posts_csv(posts: List[Dict[str, Any]]) -> str:
    """Serialize posts into a UTF-8 CSV string."""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=CSV_COLUMNS)
    writer.writeheader()
    for p in posts:
        writer.writerow({
            "id": p.get("id", ""),
            "topic": p.get("topic", ""),
            "platform": p.get("platform", "All Platforms"),
            "status": p.get("status", "draft"),
            "caption": p.get("caption", ""),
            "hashtags": p.get("hashtags", ""),
            "call_to_action": p.get("call_to_action", ""),
            "scheduled_at": p.get("scheduled_at") or "",
            "published_at": p.get("published_at") or "",
            "recurrence": p.get("recurrence", "Once"),
            "tags": ", ".join(p.get("tags") or []),
        })
    return buf.getvalue()


def parse_posts_csv(csv_text: str) -> List[Dict[str, Any]]:
    """Parse uploaded CSV rows into post dictionaries ready for DB insertion."""
    buf = io.StringIO(csv_text.strip())
    reader = csv.DictReader(buf)
    parsed: List[Dict[str, Any]] = []
    for row in reader:
        topic = (row.get("topic") or "").strip()
        caption = (row.get("caption") or "").strip()
        if not topic and not caption:
            continue
        tags = [t.strip() for t in (row.get("tags") or "").split(",") if t.strip()]
        sched = (row.get("scheduled_at") or "").strip() or None
        status = (row.get("status") or ("scheduled" if sched else "draft")).strip().lower()
        if status not in ("draft", "review", "approved", "scheduled", "published"):
            status = "draft"
        parsed.append({
            "topic": topic or "Imported Post",
            "platform": (row.get("platform") or "LinkedIn").strip(),
            "status": status,
            "caption": caption or topic,
            "hashtags": (row.get("hashtags") or "").strip(),
            "call_to_action": (row.get("call_to_action") or "").strip(),
            "scheduled_at": sched,
            "recurrence": (row.get("recurrence") or "Once").strip() or "Once",
            "tags": tags,
        })
    return parsed


def export_calendar_pdf(posts: List[Dict[str, Any]], brand_name: str = "ASMSC") -> bytes:
    """Build a crisp editorial monochrome PDF content calendar."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "EditorialTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=18,
        textColor=colors.HexColor("#0E0E0E"),
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        "EditorialSub",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        textColor=colors.HexColor("#525252"),
        spaceAfter=16,
    )
    cell_style = ParagraphStyle(
        "Cell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#0E0E0E"),
    )

    elements = [
        Paragraph(f"{brand_name} — Content Calendar", title_style),
        Paragraph(f"Exported {datetime.now().strftime('%b %d, %Y at %I:%M %p')} · {len(posts)} posts", sub_style),
    ]

    table_data = [["Date / Slot", "Platform", "Status", "Topic & Caption Excerpt"]]
    for p in posts:
        dt_val = p.get("scheduled_at") or p.get("published_at") or p.get("created_at") or "Unscheduled"
        dt_short = str(dt_val)[:16].replace("T", " ")
        excerpt = (p.get("caption") or "")[:110].replace("\n", " ")
        topic = (p.get("topic") or "Untitled")[:50]
        table_data.append([
            Paragraph(dt_short, cell_style),
            Paragraph(p.get("platform", "All"), cell_style),
            Paragraph((p.get("status") or "draft").upper(), cell_style),
            Paragraph(f"<b>{topic}</b><br/>{excerpt}", cell_style),
        ])

    if len(table_data) == 1:
        table_data.append(["—", "—", "—", "No posts available in this range."])

    table = Table(table_data, colWidths=[105, 78, 70, 287], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0E0E0E")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#FAFAF7")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8.5),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D4D4CE")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#FAFAF7")]),
    ]))
    elements.append(table)
    doc.build(elements)
    return buf.getvalue()
