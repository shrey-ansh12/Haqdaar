"""Unit tests for Gemini cloud STT fallback (mocked; no network or real API key needed)."""

from __future__ import annotations

import wave
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import MagicMock

from core import voice


def _make_wav_bytes(duration_seconds: float, sample_rate: int = 8000) -> bytes:
    buf = BytesIO()
    n_frames = int(duration_seconds * sample_rate)
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00" * n_frames)
    return buf.getvalue()


def test_stt_mode_selection_local_cloud_none(monkeypatch) -> None:
    monkeypatch.setattr(voice, "WhisperModel", object())
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    assert voice.get_stt_mode() == "local"

    monkeypatch.setattr(voice, "WhisperModel", None)
    assert voice.get_stt_mode() == "cloud"

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert voice.get_stt_mode() == "none"


def test_cloud_stt_success_and_applies_normalization(monkeypatch) -> None:
    monkeypatch.setattr(voice, "WhisperModel", None)
    monkeypatch.setenv("GEMINI_API_KEY", "fake-key")
    monkeypatch.setenv("MODEL_NAME", "gemini-2.5-flash")

    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(
        text="मैं 19 साल की लडकी हूं, आप से, इंकम तुलाएग."
    )
    mock_genai = MagicMock()
    mock_genai.Client.return_value = mock_client
    monkeypatch.setattr(voice, "genai", mock_genai)

    wav = _make_wav_bytes(2.0)
    transcript, err = voice.transcribe_audio(wav, lang_hint="hi")

    assert err is None
    assert transcript is not None
    assert "UP se" in transcript
    assert "income" in transcript
    assert "2 lakh" in transcript
    assert "लड़की" in transcript


def test_cloud_stt_handles_429_timeout_and_empty_response(monkeypatch) -> None:
    monkeypatch.setattr(voice, "WhisperModel", None)
    monkeypatch.setenv("GEMINI_API_KEY", "fake-key")
    wav = _make_wav_bytes(1.0)

    for exc, expected_key in [
        (RuntimeError("429 RESOURCE_EXHAUSTED quota"), "voice_stt_quota"),
        (RuntimeError("Request timed out"), "voice_stt_timeout"),
    ]:
        mock_client = MagicMock()
        mock_client.models.generate_content.side_effect = exc
        mock_genai = MagicMock()
        mock_genai.Client.return_value = mock_client
        monkeypatch.setattr(voice, "genai", mock_genai)

        text, err = voice.transcribe_audio(wav, lang_hint="hi")
        assert text is None
        assert err == expected_key

    # Empty transcript from API
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(text="   ")
    mock_genai = MagicMock()
    mock_genai.Client.return_value = mock_client
    monkeypatch.setattr(voice, "genai", mock_genai)
    text, err = voice.transcribe_audio(wav, lang_hint="hi")
    assert text is None
    assert err == "voice_stt_empty"


def test_cloud_stt_caps_file_size_and_duration(monkeypatch) -> None:
    monkeypatch.setattr(voice, "WhisperModel", None)
    monkeypatch.setenv("GEMINI_API_KEY", "fake-key")

    oversized = b"\x00" * (voice.MAX_AUDIO_BYTES + 1)
    text, err = voice.transcribe_audio(oversized)
    assert text is None
    assert err == "voice_stt_too_large"

    too_long = _make_wav_bytes(voice.MAX_AUDIO_SECONDS + 2.0, sample_rate=4000)
    assert len(too_long) <= voice.MAX_AUDIO_BYTES
    text, err = voice.transcribe_audio(too_long)
    assert text is None
    assert err == "voice_stt_too_long"
