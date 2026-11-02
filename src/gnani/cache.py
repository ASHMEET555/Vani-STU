"""Disk-based caching for Gnani API calls to prevent redundant token consumption."""

import hashlib
import json
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

CACHE_DIR = Path("eval/api_cache")


class GnaniApiCache:
    """Stores and retrieves Gnani STT and TTS responses on disk."""

    def __init__(self, cache_dir: Path = CACHE_DIR):
        self.cache_dir = Path(cache_dir)
        self.stt_cache_dir = self.cache_dir / "stt"
        self.tts_cache_dir = self.cache_dir / "tts"
        self.stt_cache_dir.mkdir(parents=True, exist_ok=True)
        self.tts_cache_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _hash_bytes(data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()

    @staticmethod
    def _hash_str(data: str) -> str:
        return hashlib.sha256(data.encode("utf-8")).hexdigest()

    # --- TTS Caching ---
    def get_tts_audio(self, text: str, voice: str, speed: float, model: str) -> Optional[bytes]:
        """Retrieve cached synthesized TTS audio if available."""
        key = self._hash_str(f"{text}|{voice}|{speed:.2f}|{model}")
        cache_file = self.tts_cache_dir / f"{key}.bin"
        if cache_file.exists():
            logger.info("Reusing cached TTS audio for '%s' (%s, speed=%.2f)", text[:30], voice, speed)
            return cache_file.read_bytes()
        return None

    def save_tts_audio(self, text: str, voice: str, speed: float, model: str, audio_bytes: bytes):
        """Save synthesized TTS audio to disk cache."""
        key = self._hash_str(f"{text}|{voice}|{speed:.2f}|{model}")
        cache_file = self.tts_cache_dir / f"{key}.bin"
        cache_file.write_bytes(audio_bytes)

    # --- STT Caching ---
    def get_stt_events(self, pcm_bytes: bytes, min_silence_ms: int) -> Optional[list]:
        """Retrieve cached STT events for the given audio bytes."""
        key = self._hash_bytes(pcm_bytes + f"|{min_silence_ms}".encode("utf-8"))
        cache_file = self.stt_cache_dir / f"{key}.json"
        if cache_file.exists():
            logger.info("Reusing cached STT transcript for audio hash %s...", key[:10])
            with open(cache_file, "r", encoding="utf-8") as f:
                return json.load(f)
        return None

    def save_stt_events(self, pcm_bytes: bytes, min_silence_ms: int, events: list):
        """Save STT transcript events to disk cache."""
        key = self._hash_bytes(pcm_bytes + f"|{min_silence_ms}".encode("utf-8"))
        cache_file = self.stt_cache_dir / f"{key}.json"
        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(events, f, indent=2)
