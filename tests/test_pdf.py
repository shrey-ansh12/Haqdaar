"""Unit tests for Phase 5: in-memory draft PDF generation with Hindi font support."""

from __future__ import annotations

from io import BytesIO

from pypdf import PdfReader

from core.agent import YojanaMitraAgent
from core.eligibility import load_schemes
from core.pdf_filler import (
    DEVANAGARI_FONT_NAME,
    FONT_PATH,
    WATERMARK_TEXT,
    ensure_devanagari_font,
    generate_draft_pdf,
)
from core.profile import UserProfile


def test_devanagari_font_bundled_and_registered() -> None:
    assert FONT_PATH.exists(), "NotoSansDevanagari-Regular.ttf must be bundled in assets/fonts/"
    assert ensure_devanagari_font() == DEVANAGARI_FONT_NAME


def test_generate_draft_pdf_english_watermark_and_blank_hints() -> None:
    schemes = {s.id: s for s in load_schemes()}
    profile = UserProfile(age=42, state="Bihar", occupation="farmer")  # name intentionally missing
    pdf_bytes = generate_draft_pdf(schemes["pm_kisan"], profile, lang="en")

    assert pdf_bytes.startswith(b"%PDF")
    reader = PdfReader(BytesIO(pdf_bytes))
    assert len(reader.pages) >= 1
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert WATERMARK_TEXT in text
    assert "Bihar" in text
    assert "42" in text
    assert "Not provided" in text


def test_generate_draft_pdf_hindi_renders_devanagari() -> None:
    schemes = {s.id: s for s in load_schemes()}
    profile = UserProfile(
        name="सीता देवी",
        age=19,
        gender="female",
        state="Uttar Pradesh",
        annual_income=200000,
        category="sc",
        is_student=True,
    )
    pdf_bytes = generate_draft_pdf(schemes["nsp_post_matric_sc"], profile, lang="hi")
    assert pdf_bytes.startswith(b"%PDF")

    reader = PdfReader(BytesIO(pdf_bytes))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "DRAFT - FOR ASSISTANCE ONLY" in text
    # Verify Devanagari glyphs are actually encoded in the PDF text stream
    assert any("\u0900" <= ch <= "\u097f" for ch in text)


def test_agent_generate_form_pdf_tool() -> None:
    agent = YojanaMitraAgent()
    profile = UserProfile(age=42, state="Bihar")
    out, _, _ = agent.execute_tool("generate_form_pdf", {"scheme_id": "pm_kisan"}, profile)
    assert out["status"] == "ready"
    assert "name" in out["missing_form_fields"]
    assert "age" not in out["missing_form_fields"]
