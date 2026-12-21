"""Unit tests for Phase 7: voice fallbacks, speech text cleaning, and i18n parity."""

from __future__ import annotations

from core import voice
from core.i18n import STRINGS, t


def test_i18n_en_hi_key_parity() -> None:
    en_keys = set(STRINGS["en"].keys())
    hi_keys = set(STRINGS["hi"].keys())
    assert en_keys == hi_keys, f"Mismatched i18n keys: {en_keys ^ hi_keys}"
    for key in en_keys:
        assert t(key, "en").strip()
        assert t(key, "hi").strip()


def test_clean_text_for_speech_strips_markdown_and_urls() -> None:
    raw = "**PM-KISAN** gives ₹6,000/yr! See https://pmkisan.gov.in/ for _details_."
    cleaned = voice.clean_text_for_speech(raw)
    assert "https://" not in cleaned
    assert "**" not in cleaned
    assert "_" not in cleaned
    assert "PM-KISAN" in cleaned


def test_transcribe_audio_empty_bytes() -> None:
    text, err = voice.transcribe_audio(b"")
    assert text is None
    assert err == "voice_stt_empty"


def test_transcribe_audio_graceful_fallback_when_unavailable(monkeypatch) -> None:
    monkeypatch.setattr(voice, "WhisperModel", None)
    text, err = voice.transcribe_audio(b"fake-wav-bytes", lang_hint="hi")
    assert text is None
    assert err == "voice_stt_unavailable"


def test_synthesize_speech_empty_text() -> None:
    audio, err = voice.synthesize_speech("   ", lang="en")
    assert audio is None
    assert err == "tts_error"


def test_synthesize_speech_graceful_fallback_when_unavailable(monkeypatch) -> None:
    monkeypatch.setattr(voice, "gTTS", None)
    audio, err = voice.synthesize_speech("Hello YojanaMitra", lang="en")
    assert audio is None
    assert err == "tts_unavailable"


def test_normalize_transcript_common_mishearings() -> None:
    raw = "मैं 19 साल की लडकी हूं, आप से, पापा किसान है, इंकम तुलाएग."
    norm = voice.normalize_transcript(raw)
    assert "UP se" in norm
    assert "income" in norm
    assert "2 lakh" in norm
    assert "लड़की" in norm


def test_normalize_transcript_does_not_invent_missing_fields() -> None:
    raw = "मैं 19 साल की हूं"
    assert voice.normalize_transcript(raw) == "मैं 19 साल की हूं"
