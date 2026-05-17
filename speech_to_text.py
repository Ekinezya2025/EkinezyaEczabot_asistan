"""Speech-to-text module using Whisper (moved under chatbot.voice_core)."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Any, Dict, Optional, Union

try:
    import whisper
except ModuleNotFoundError:
    whisper = None


class WhisperSTT:
    """Converts audio to text using local Whisper models."""

    def __init__(
        self,
        model_name: str = "base",
        language: str = "tr",
        task: str = "transcribe",
    ) -> None:
        self.model_name = model_name
        self.language = language
        self.task = task
        if whisper is None:
            raise RuntimeError(
                "openai-whisper is not installed. Install it with `pip install openai-whisper` "
                "and make sure FFmpeg is available in PATH."
            )
        self._model = whisper.load_model(model_name)

    def transcribe_file(
        self,
        audio_path: Union[str, Path],
        language: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Transcribe an audio file and return a normalized Whisper payload."""
        if shutil.which("ffmpeg") is None:
            raise RuntimeError(
                "FFmpeg is not installed or not in PATH. Install FFmpeg and restart the server."
            )

        path = Path(audio_path)
        if not path.exists() or not path.is_file():
            raise FileNotFoundError(f"Audio file not found: {path}")

        result = self._model.transcribe(
            str(path),
            language=language or self.language,
            task=self.task,
        )
        return {
            "text": (result.get("text") or "").strip(),
            "language": result.get("language"),
            "segments": result.get("segments", []),
            "raw": result,
        }

    def transcribe_bytes(
        self,
        audio_bytes: bytes,
        suffix: str = ".wav",
        language: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Transcribe raw audio bytes by writing to a temporary file first."""
        if not audio_bytes:
            raise ValueError("audio_bytes is empty")

        with tempfile.NamedTemporaryFile(delete=True, suffix=suffix) as tmp:
            tmp.write(audio_bytes)
            tmp.flush()
            return self.transcribe_file(tmp.name, language=language)
