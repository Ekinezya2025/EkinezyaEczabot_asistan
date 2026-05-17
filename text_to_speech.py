"""Free text-to-speech module using Microsoft Edge TTS (moved under chatbot.voice_core)."""

from __future__ import annotations

import asyncio
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, Optional, Union

import edge_tts


class EdgeTTS:
    """Converts final validated RAG answer text into audio bytes via Edge TTS (free)."""

    def __init__(
        self,
        voice_id: Optional[str] = None,
        output_format: str = "audio-24khz-48kbitrate-mono-mp3",
        rate: Optional[str] = None,
        volume: Optional[str] = None,
        request_timeout_sec: int = 60,
    ) -> None:
        self.voice_id = voice_id or os.getenv("EDGE_TTS_VOICE", "tr-TR-EmelNeural")
        self.output_format = output_format
        self.rate = rate or os.getenv("EDGE_TTS_RATE", "+0%")
        self.volume = volume or os.getenv("EDGE_TTS_VOLUME", "+0%")
        self.request_timeout_sec = request_timeout_sec

        if not self.voice_id:
            raise ValueError("EDGE_TTS_VOICE is missing")

    async def _synthesize_async(
        self,
        final_answer_text: str,
        output_path: Optional[Union[str, Path]] = None,
    ) -> Dict[str, Any]:
        text = (final_answer_text or "").strip()
        if not text:
            raise ValueError("TTS input is empty")

        communicate = edge_tts.Communicate(
            text=text,
            voice=self.voice_id,
            rate=self.rate,
            volume=self.volume,
        )

        chunks: list[bytes] = []
        async for event in communicate.stream():
            if event.get("type") == "audio":
                chunks.append(event.get("data", b""))

        audio_bytes = b"".join(chunks)
        if not audio_bytes:
            raise RuntimeError("Edge TTS produced empty audio")

        saved_file: Optional[str] = None
        if output_path is not None:
            path = Path(output_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(audio_bytes)
            saved_file = str(path)

        return {
            "audio_bytes": audio_bytes,
            "content_type": "audio/mpeg",
            "saved_file": saved_file,
            "byte_length": len(audio_bytes),
            "provider": "edge-tts",
            "voice_id": self.voice_id,
        }

    def synthesize(
        self,
        final_answer_text: str,
        output_path: Optional[Union[str, Path]] = None,
    ) -> Dict[str, Any]:
        try:
            asyncio.get_running_loop()
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(
                    lambda: asyncio.run(self._synthesize_async(final_answer_text, output_path))
                )
                return future.result(timeout=self.request_timeout_sec + 30)
        except RuntimeError:
            return asyncio.run(self._synthesize_async(final_answer_text, output_path))


# ElevenLabs support removed — EdgeTTS is the single provider.
