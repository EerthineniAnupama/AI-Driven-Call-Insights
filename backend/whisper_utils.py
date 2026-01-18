import os
import logging
from typing import Tuple, List

# Lightweight, lazy Whisper loader. Model is loaded on first use.
MODEL_NAME = os.getenv("WHISPER_MODEL", "small")
_logger = logging.getLogger(__name__)

_model = None


def _load_model():
    global _model
    if _model is None:
        import whisper
        _logger.info(f"Loading Whisper model: {MODEL_NAME}")
        _model = whisper.load_model(MODEL_NAME)
    return _model


def transcribe_audio(path: str) -> Tuple[str, List[dict]]:
    """Transcribe audio file at `path`. Returns (transcript, segments)."""
    model = _load_model()
    result = model.transcribe(path)
    transcript = result.get("text", "")
    segments = result.get("segments", [])
    return transcript, segments
