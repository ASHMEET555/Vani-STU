"""Gnani STT and TTS adapters supporting live and replay modes."""

import hashlib
import json
import logging
from pathlib import Path
from typing import Iterator, List, Optional, Tuple

logger = logging.getLogger(__name__)

DEFAULT_STT_CACHE_DIR = Path(__file__).resolve().parents[2] / "data" / "cache" / "gnani" / "stt"
DEFAULT_TTS_CACHE_DIR = Path(__file__).resolve().parents[2] / "data" / "cache" / "gnani" / "tts"


def hash_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def hash_text(text: str, voice: str, speed: float) -> str:
    key = f"{text.strip()}|{voice}|{speed:.2f}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


class ReplaySTTAdapter:
    """Replay STT adapter reading cached transcripts from data/cache/gnani/stt/."""

    def __init__(self, cache_dir: Optional[str | Path] = None):
        self.cache_dir = Path(cache_dir) if cache_dir else DEFAULT_STT_CACHE_DIR
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def get_events(self, clip_id_or_hash: str) -> List[dict]:
        cache_file = self.cache_dir / f"{clip_id_or_hash}.json"
        if not cache_file.exists():
            raise FileNotFoundError(
                f"Missing required STT cache entry in replay mode: {cache_file}. "
                "Replay adapter must not invent output."
            )
        with open(cache_file, "r", encoding="utf-8") as f:
            return json.load(f)

    def save_events(self, clip_id_or_hash: str, events: List[dict]):
        cache_file = self.cache_dir / f"{clip_id_or_hash}.json"
        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(events, f, indent=2)


class ReplayTTSAdapter:
    """Replay TTS adapter reading cached audio from data/cache/gnani/tts/."""

    def __init__(self, cache_dir: Optional[str | Path] = None):
        self.cache_dir = Path(cache_dir) if cache_dir else DEFAULT_TTS_CACHE_DIR
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def get_audio(self, text: str, voice: str = "Poorvi", speed: float = 1.0) -> bytes:
        h = hash_text(text, voice, speed)
        cache_file = self.cache_dir / f"{h}.pcm"
        if not cache_file.exists():
            # Check for default fallback audio
            default_file = self.cache_dir / "default.pcm"
            if default_file.exists():
                return default_file.read_bytes()
            raise FileNotFoundError(
                f"Missing required TTS cache entry in replay mode: {cache_file} for text {text[:30]!r}. "
                "Replay adapter must not invent output."
            )
        return cache_file.read_bytes()

    def save_audio(self, text: str, voice: str, speed: float, pcm_bytes: bytes):
        h = hash_text(text, voice, speed)
        cache_file = self.cache_dir / f"{h}.pcm"
        cache_file.write_bytes(pcm_bytes)
