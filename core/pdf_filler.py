"""In-memory draft application PDF generator for YojanaMitra (ReportLab).

No personal data is written to disk. Generated PDFs carry a prominent
watermark and banner:
  "DRAFT - for assistance only. Submit on the official portal."
Fields not provided by the user are intentionally left blank with a hint.
"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from core.i18n import field_label
from core.profile import Scheme, UserProfile

FONT_PATH = Path(__file__).resolve().parent.parent / "assets" / "fonts" / "NotoSansDevanagari-Regular.ttf"
DEVANAGARI_FONT_NAME = "NotoDevanagari"
WATERMARK_TEXT = "DRAFT - for assistance only. Submit on the official portal."
WATERMARK_HI = "ड्राफ्ट - केवल सहायता के लिए। आधिकारिक पोर्टल पर जमा करें।"

_FONT_REGISTERED = False


def ensure_devanagari_font() -> str:
    """Register the bundled Noto Sans Devanagari TTF once; return active font name."""
    global _FONT_REGISTERED
    if _FONT_REGISTERED and DEVANAGARI_FONT_NAME in pdfmetrics.getRegisteredFontNames():
        return DEVANAGARI_FONT_NAME
    if FONT_PATH.exists():
        try:
            pdfmetrics.registerFont(TTFont(DEVANAGARI_FONT_NAME, str(FONT_PATH)))
            _FONT_REGISTERED = True
            return DEVANAGARI_FONT_NAME
        except Exception:
            pass
    return "Helvetica"


def _has_devanagari(text: str) -> bool:
    return any("\u0900" <= ch <= "\u097f" for ch in text)


def _escape_xml(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _format_profile_value(value: Any, lang: str) -> str:
    if isinstance(value, bool):
        if lang == "hi":
            return "हाँ (Yes)" if value else "नहीं (No)"
        return "Yes" if value else "No"
    if isinstance(value, (int, float)):
        return f"{value:,.0f}" if float(value).is_integer() else f"{value:,.2f}"
    return str(value)


def _draw_watermark_and_footer(canvas: Any, doc: Any) -> None:
    """Draw diagonal DRAFT watermark and footer on every page."""
    canvas.saveState()
    page_w, page_h = A4

    # Diagonal light-red watermark
    canvas.setFillColor(colors.Color(0.85, 0.20, 0.20, alpha=0.14))
    canvas.setFont("Helvetica-Bold", 24)
    canvas.translate(page_w / 2, page_h / 2)
    canvas.rotate(38)
    canvas.drawCentredString(0, 12, "DRAFT - FOR ASSISTANCE ONLY")
    canvas.setFont("Helvetica-Bold", 15)
    canvas.drawCentredString(0, -12, "Submit on the official portal.")
    canvas.restoreState()

    # Running footer
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.grey)
    canvas.drawString(18 * mm, 10 * mm, WATERMARK_TEXT)
    canvas.drawRightString(page_w - 18 * mm, 10 * mm, f"Page {doc.page}")
    canvas.restoreState()


def generate_draft_pdf(
    scheme: Scheme,
    profile: UserProfile,
    lang: str = "en",
) -> bytes:
    """Generate a pre-filled draft application PDF in memory and return its bytes."""
    deva_font = ensure_devanagari_font()
    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=18 * mm,
        title=f"YojanaMitra DRAFT - {scheme.name_en}",
        author="YojanaMitra",
    )

    base_styles = getSampleStyleSheet()
    title_font = deva_font if (lang == "hi" or _has_devanagari(scheme.name_hi)) else "Helvetica-Bold"
    body_font = deva_font if lang == "hi" else "Helvetica"

    s_banner = ParagraphStyle(
        "Banner",
        parent=base_styles["Normal"],
        fontName=deva_font if lang == "hi" else "Helvetica-Bold",
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#991b1b"),
        alignment=1,
    )
    s_title = ParagraphStyle(
        "Title",
        parent=base_styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=15,
        leading=19,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=4,
    )
    s_title_hi = ParagraphStyle(
        "TitleHi",
        parent=base_styles["Heading2"],
        fontName=deva_font,
        fontSize=13,
        leading=18,
        textColor=colors.HexColor("#1e3a8a"),
        spaceAfter=8,
    )
    s_section = ParagraphStyle(
        "Section",
        parent=base_styles["Heading3"],
        fontName=body_font if lang == "hi" else "Helvetica-Bold",
        fontSize=11,
        leading=15,
        textColor=colors.HexColor("#0b5ed7"),
        spaceBefore=10,
        spaceAfter=4,
    )
    s_body = ParagraphStyle(
        "Body",
        parent=base_styles["Normal"],
        fontName=body_font,
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#1e293b"),
    )
    s_cell_hi = ParagraphStyle(
        "CellHi",
        parent=base_styles["Normal"],
        fontName=deva_font,
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#0f172a"),
    )
    s_cell_en = ParagraphStyle(
        "CellEn",
        parent=base_styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#0f172a"),
    )
    s_hint = ParagraphStyle(
        "Hint",
        parent=base_styles["Normal"],
        fontName=deva_font if lang == "hi" else "Helvetica-Oblique",
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#64748b"),
    )

    story: list[Any] = []

    # Prominent top DRAFT banner
    banner_txt = f"{WATERMARK_TEXT}<br/>{WATERMARK_HI}" if deva_font != "Helvetica" else WATERMARK_TEXT
    banner_tbl = Table([[Paragraph(banner_txt, s_banner)]], colWidths=[174 * mm])
    banner_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fee2e2")),
                ("BOX", (0, 0), (-1, -1), 1.2, colors.HexColor("#dc2626")),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(banner_tbl)
    story.append(Spacer(1, 8))

    # Scheme header (always show both EN and HI when Devanagari font is available)
    story.append(Paragraph(f"YojanaMitra — {_escape_xml(scheme.name_en)}", s_title))
    if deva_font != "Helvetica" and scheme.name_hi:
        story.append(Paragraph(_escape_xml(scheme.name_hi), s_title_hi))
    else:
        story.append(Spacer(1, 4))

    meta_text = (
        f"Category: {_escape_xml(scheme.category.replace('_', ' ').title())}  |  "
        f"Last verified: {_escape_xml(scheme.last_verified)}  |  "
        f"Official Portal: {_escape_xml(scheme.apply_url)}"
    )
    story.append(Paragraph(meta_text, s_hint))
    story.append(Spacer(1, 6))

    # Section 1: Application Details (driven by scheme.form_fields)
    sec1_title = "1. आवेदन विवरण (Application Draft Fields)" if lang == "hi" else "1. Application Draft Fields"
    story.append(Paragraph(sec1_title, s_section))

    profile_dict = profile.model_dump()
    fields_to_show = scheme.form_fields or ["name", "age", "gender", "state", "annual_income", "category"]

    table_data: list[list[Any]] = [
        [
            Paragraph("<b>Field</b>", s_cell_en),
            Paragraph("<b>Value (leave blank to fill later)</b>", s_cell_en),
        ]
    ]
    for field_name in fields_to_show:
        label_en = field_label(field_name, "en").title()
        label_hi = field_label(field_name, "hi")
        if deva_font != "Helvetica" and lang == "hi":
            lbl_para = Paragraph(f"{_escape_xml(label_hi)} ({_escape_xml(label_en)})", s_cell_hi)
        else:
            lbl_para = Paragraph(_escape_xml(label_en), s_cell_en)

        val = profile_dict.get(field_name)
        if val is None or (isinstance(val, str) and not val.strip()):
            hint_msg = (
                "______________________  (खाली — जमा करने से पहले भरें)"
                if lang == "hi"
                else "______________________  (Not provided — please fill before submission)"
            )
            val_para = Paragraph(hint_msg, s_hint)
        else:
            formatted = _format_profile_value(val, lang)
            val_style = s_cell_hi if _has_devanagari(formatted) else s_cell_en
            val_para = Paragraph(_escape_xml(formatted), val_style)
        table_data.append([lbl_para, val_para])

    details_tbl = Table(table_data, colWidths=[66 * mm, 108 * mm], repeatRows=1)
    details_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ]
        )
    )
    story.append(details_tbl)
    story.append(Spacer(1, 8))

    # Section 2: Required Documents Checklist
    sec2_title = "2. आवश्यक दस्तावेज़ (Required Documents Checklist)" if lang == "hi" else "2. Required Documents Checklist"
    story.append(Paragraph(sec2_title, s_section))
    for doc_item in scheme.required_documents:
        if lang == "hi" and deva_font != "Helvetica":
            line = f"[  ]  {_escape_xml(doc_item.name_hi)}  ({_escape_xml(doc_item.name_en)})"
            story.append(Paragraph(line, s_cell_hi))
        else:
            line = f"[  ]  {_escape_xml(doc_item.name_en)}"
            story.append(Paragraph(line, s_cell_en))
        story.append(Spacer(1, 2))

    # Section 3: How to Apply
    if scheme.how_to_apply:
        sec3_title = "3. आवेदन कैसे करें (How to Apply)" if lang == "hi" else "3. How to Apply (Official Steps)"
        story.append(Paragraph(sec3_title, s_section))
        for idx, step_text in enumerate(scheme.how_to_apply, start=1):
            story.append(Paragraph(f"{idx}. {_escape_xml(step_text)}", s_cell_en))
            story.append(Spacer(1, 2))

    story.append(Spacer(1, 8))
    story.append(Paragraph(f"Official Apply Link: {_escape_xml(scheme.apply_url)}", s_body))
    story.append(Paragraph(f"Official Source: {_escape_xml(scheme.source_url)}", s_body))
    story.append(Spacer(1, 6))
    story.append(
        Paragraph(
            "Reminder: YojanaMitra does NOT submit applications and stores NO personal data. "
            "Verify every field and submit directly on the official government portal.",
            s_hint,
        )
    )

    # Keep title_font referenced cleanly (avoid unused lint warning)
    _ = title_font

    doc.build(story, onFirstPage=_draw_watermark_and_footer, onLaterPages=_draw_watermark_and_footer)
    return buffer.getvalue()
