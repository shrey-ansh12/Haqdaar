"""Voice helpers (STT via faster-whisper or Gemini cloud fallback + TTS via gTTS).

Designed with strict privacy and graceful fallbacks:
- Local STT (`faster-whisper`) is preferred whenever installed.
- If `faster-whisper` is not installed and `GEMINI_API_KEY` + `google-genai` are
  configured, audio is transcribed via Gemini (verbatim transcript only).
- TTS runs completely in memory (BytesIO), never saving audio to disk.
- Local STT uses a short-lived temp file deleted immediately in a `finally` block.
- If voice libraries, quota/429, timeout, or mic fail, functions return
  `(None, error_key)` so the text flow keeps working smoothly.
"""

from __future__ import annotations

import os
import re
import tempfile
import wave
from io import BytesIO
from pathlib import Path
from typing import Any, Literal

try:
    from gtts import gTTS  # type: ignore[import-not-found]
except ImportError:
    gTTS = None  # type: ignore[assignment]

try:
    from faster_whisper import WhisperModel  # type: ignore[import-not-found]
except ImportError:
    WhisperModel = None  # type: ignore[assignment]

try:
    from google import genai  # type: ignore[import-not-found]
    from google.genai import types as genai_types  # type: ignore[import-not-found]
except ImportError:
    genai = None  # type: ignore[assignment]
    genai_types = None  # type: ignore[assignment]

_WHISPER_CACHE: Any = None

# Quota-protection limits for audio uploads
MAX_AUDIO_BYTES = 2 * 1024 * 1024  # 2 MB
MAX_AUDIO_SECONDS = 30.0  # 30 seconds

_CLOUD_STT_PROMPT = (
    "Transcribe the spoken audio verbatim in the exact language spoken "
    "(Hindi, Hinglish, or English). Output ONLY the raw transcript with no "
    "commentary, quotes, labels, or translation."
)


def _get_config_value(key: str, default: str = "") -> str:
    """Read a config value from env vars, falling back to Streamlit secrets."""
    val = os.getenv(key)
    if val and val.strip():
        return val.strip()
    try:
        import streamlit as st

        if key in st.secrets:
            secret_val = str(st.secrets[key]).strip()
            if secret_val:
                return secret_val
    except Exception:
        pass
    return default


def is_local_stt_available() -> bool:
    """Return True if faster-whisper is installed and importable."""
    return WhisperModel is not None


def is_cloud_stt_available() -> bool:
    """Return True if google-genai is installed and GEMINI_API_KEY is configured."""
    return genai is not None and bool(_get_config_value("GEMINI_API_KEY", ""))


def get_stt_mode() -> Literal["local", "cloud", "none"]:
    """Return active STT backend: local faster-whisper > cloud Gemini > none."""
    if is_local_stt_available():
        return "local"
    if is_cloud_stt_available():
        return "cloud"
    return "none"


def is_stt_available() -> bool:
    """Return True if either local or cloud STT is available."""
    return get_stt_mode() != "none"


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


def _get_wav_duration_seconds(audio_bytes: bytes) -> float | None:
    """Return WAV duration in seconds if parseable, otherwise None."""
    try:
        with wave.open(BytesIO(audio_bytes), "rb") as wf:
            frames = wf.getnframes()
            rate = wf.getframerate()
            if rate > 0:
                return frames / float(rate)
    except Exception:
        return None
    return None


def _detect_audio_mime(audio_bytes: bytes) -> str:
    """Detect common recorded audio MIME types (defaults to audio/wav)."""
    if audio_bytes.startswith(b"RIFF") and b"WAVE" in audio_bytes[:12]:
        return "audio/wav"
    if audio_bytes.startswith(b"ID3") or audio_bytes[:2] in (b"\xff\xfb", b"\xff\xf3"):
        return "audio/mp3"
    if audio_bytes.startswith(b"OggS"):
        return "audio/ogg"
    if audio_bytes.startswith(b"\x1a\x45\xdf\xa3"):
        return "audio/webm"
    return "audio/wav"


def _classify_cloud_stt_error(exc: Exception) -> str:
    """Map cloud STT exceptions to friendly i18n error keys."""
    msg = f"{type(exc).__name__}: {exc}".lower()
    if any(tok in msg for tok in ("429", "quota", "rate limit", "resource_exhausted")):
        return "voice_stt_quota"
    if "timeout" in msg or "timed out" in msg or "deadline" in msg:
        return "voice_stt_timeout"
    return "voice_stt_error"


def _transcribe_with_gemini(audio_bytes: bytes) -> tuple[str | None, str | None]:
    """Transcribe audio bytes via Gemini API (verbatim transcript only)."""
    api_key = _get_config_value("GEMINI_API_KEY", "")
    if not api_key or genai is None or genai_types is None:
        return None, "voice_stt_unavailable"

    model_name = _get_config_value("MODEL_NAME", "gemini-2.5-flash")
    mime_type = _detect_audio_mime(audio_bytes)

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model_name,
            contents=[
                genai_types.Part.from_bytes(data=audio_bytes, mime_type=mime_type),
                _CLOUD_STT_PROMPT,
            ],
            config=genai_types.GenerateContentConfig(temperature=0.0, max_output_tokens=300),
        )
        transcript = (getattr(response, "text", None) or "").strip()
        if not transcript:
            return None, "voice_stt_empty"
        return normalize_transcript(transcript), None
    except Exception as exc:
        return None, _classify_cloud_stt_error(exc)


def transcribe_audio(
    audio_bytes: bytes, lang_hint: str | None = "hi"
) -> tuple[str | None, str | None]:
    """Transcribe recorded audio to text (local faster-whisper first, Gemini cloud fallback).

    Returns `(transcript, None)` on success or `(None, i18n_error_key)` on failure.
    """
    if not audio_bytes:
        return None, "voice_stt_empty"

    # Cap file size and WAV recording duration to protect free API quota
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        return None, "voice_stt_too_large"
    duration = _get_wav_duration_seconds(audio_bytes)
    if duration is not None and duration > MAX_AUDIO_SECONDS:
        return None, "voice_stt_too_long"

    # 1. Prefer local faster-whisper if installed
    if is_local_stt_available():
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

    # 2. Fall back to Gemini cloud STT when faster-whisper is not installed
    if is_cloud_stt_available():
        return _transcribe_with_gemini(audio_bytes)

    return None, "voice_stt_unavailable"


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
