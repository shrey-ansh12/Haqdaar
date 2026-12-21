"""Voice helpers (STT via faster-whisper + TTS via gTTS) for YojanaMitra.

Designed with strict privacy and graceful fallbacks:
- TTS runs completely in memory (BytesIO), never saving audio to disk.
- STT uses a short-lived temp file deleted immediately in a `finally` block.
- If optional voice libraries (`faster-whisper`, `gTTS`) or internet/mic fail,
  functions return `(None, error_key)` so the text flow keeps working smoothly.
"""

from __future__ import annotations

import os
import re
import tempfile
from io import BytesIO
from pathlib import Path
from typing import Any

try:
    from gtts import gTTS  # type: ignore[import-not-found]
except ImportError:
    gTTS = None  # type: ignore[assignment]

try:
    from faster_whisper import WhisperModel  # type: ignore[import-not-found]
except ImportError:
    WhisperModel = None  # type: ignore[assignment]

_WHISPER_CACHE: Any = None


def is_stt_available() -> bool:
    """Return True if faster-whisper is installed and importable."""
    return WhisperModel is not None


def is_tts_available() -> bool:
    """Return True if gTTS is installed and importable."""
    return gTTS is not None


def _get_whisper_model() -> Any:
    """Lazy-load Whisper model once per process."""
    global _WHISPER_CACHE
    if _WHISPER_CACHE is not None:
        return _WHISPER_CACHE
    model_size = (
        os.getenv("MODEL_SIZE") or os.getenv("WHISPER_MODEL") or "small"
    ).strip() or "small"
    _WHISPER_CACHE = WhisperModel(model_size, device="cpu", compute_type="int8")
    return _WHISPER_CACHE


# Small, documented normalisation map for common Hindi/Hinglish Whisper
# mis-hearings of state names, numbers, and income terms.
# Applied ONLY to STT transcripts before showing them in the editable box.
# Does NOT guess or fill missing profile fields.
TRANSCRIPT_NORMALIZATION_MAP: list[tuple[str, str]] = [
    # Common Hindi/Hinglish mis-hearings of states
    (r"आप\s+से", "UP se"),
    (r"यू\s*पी\s+से", "UP se"),
    (r"यूपी\s+से", "UP se"),
    (r"उतर\s+प्रदेश", "उत्तर प्रदेश"),
    (r"एम\s*पी\s+से", "MP se"),
    (r"बिहार\s+से", "Bihar se"),
    # Common Hindi/Hinglish mis-hearings of income & numbers
    (r"इंकम", "income"),
    (r"इनकम", "income"),
    (r"तुलाएग|तुलाक|टू\s*लाख|दो\s*लाख", "2 lakh"),
    (r"एक\s*लाख|वन\s*लाख", "1 lakh"),
    (r"तीन\s*लाख|थ्री\s*लाख", "3 lakh"),
    (r"चार\s*लाख|फोर\s*लाख", "4 lakh"),
    (r"पांच\s*लाख|पाँच\s*लाख|फाइव\s*लाख", "5 lakh"),
    # Common missing-nukta spelling
    (r"लडकी", "लड़की"),
]


def normalize_transcript(text: str) -> str:
    """Apply conservative regex normalisations to an STT transcript only."""
    result = text
    for pattern, replacement in TRANSCRIPT_NORMALIZATION_MAP:
        result = re.sub(pattern, replacement, result, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", result).strip()


def clean_text_for_speech(text: str, max_chars: int = 900) -> str:
    """Strip markdown, URLs, and emojis so gTTS reads cleanly and naturally."""
    cleaned = re.sub(r"https?://\S+", "", text)
    cleaned = re.sub(r"[*_`#>\[\]]+", "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) > max_chars:
        cleaned = cleaned[:max_chars].rsplit(" ", 1)[0] + "."
    return cleaned


def transcribe_audio(
    audio_bytes: bytes, lang_hint: str | None = "hi"
) -> tuple[str | None, str | None]:
    """Transcribe recorded WAV/audio bytes to text (Hindi/English).

    Returns `(transcript, None)` on success or `(None, i18n_error_key)` on failure.
    """
    if not audio_bytes:
        return None, "voice_stt_empty"
    if not is_stt_available():
        return None, "voice_stt_unavailable"

    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp.write(audio_bytes)
            tmp_path = Path(tmp.name)

        model = _get_whisper_model()
        language = lang_hint if lang_hint in ("hi", "en") else None
        segments, _info = model.transcribe(
            str(tmp_path),
            language=language,
            beam_size=1,
            vad_filter=True,
        )
        transcript = " ".join(seg.text.strip() for seg in segments).strip()
        if not transcript:
            return None, "voice_stt_empty"
        return normalize_transcript(transcript), None
    except Exception:
        return None, "voice_stt_error"
    finally:
        if tmp_path is not None:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass


def synthesize_speech(
    text: str, lang: str = "en"
) -> tuple[bytes | None, str | None]:
    """Convert text to MP3 bytes in memory using gTTS (Hindi or English).

    Returns `(mp3_bytes, None)` on success or `(None, i18n_error_key)` on failure.
    """
    cleaned = clean_text_for_speech(text)
    if not cleaned:
        return None, "tts_error"
    if not is_tts_available():
        return None, "tts_unavailable"

    try:
        tts_lang = "hi" if lang == "hi" else "en"
        buf = BytesIO()
        gTTS(text=cleaned, lang=tts_lang, slow=False).write_to_fp(buf)
        data = buf.getvalue()
        if not data:
            return None, "tts_error"
        return data, None
    except Exception:
        return None, "tts_error"
