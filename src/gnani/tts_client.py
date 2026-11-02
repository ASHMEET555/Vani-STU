"""Gnani Timbre v2.5 TTS Client supporting SSE streaming and REST inference."""

import asyncio
import json
import logging
import time
from typing import AsyncGenerator, Dict, Optional
import httpx
from .cache import GnaniApiCache

logger = logging.getLogger(__name__)


class TimbreTTSClient:
    """Client for Gnani Timbre v2.5 Text-to-Speech service."""

    def __init__(
        self,
        api_key: str,
        sse_url: str = "https://api.vachana.ai/api/v1/tts/sse",
        rest_url: str = "https://api.vachana.ai/api/v1/tts/inference",
        ws_url: str = "wss://api.vachana.ai/api/v1/tts",
        default_voice: str = "Poorvi",
        default_model: str = "timbre-v2.5",
        default_language: str = "hi-IN",
        sample_rate: int = 8000,
        enable_cache: bool = True,
    ):
        self.api_key = api_key.strip()
        self.sse_url = sse_url
        self.rest_url = rest_url
        self.ws_url = ws_url
        self.default_voice = default_voice
        self.default_model = default_model
        self.default_language = default_language
        self.sample_rate = sample_rate
        self.cache = GnaniApiCache() if enable_cache else None

    def _get_headers(self) -> Dict[str, str]:
        return {
            "Content-Type": "application/json",
            "X-API-Key-ID": self.api_key,
        }

    async def stream_audio_sse(
        self,
        text: str,
        voice: Optional[str] = None,
        language: Optional[str] = None,
        speed: float = 1.0,
        sample_rate: Optional[int] = None,
    ) -> AsyncGenerator[bytes, None]:
        """
        Stream synthesized speech chunks via SSE.
        Yields raw binary audio chunks as they arrive.
        Checks disk cache first to conserve API credits.
        """
        v = voice or self.default_voice
        sp = max(0.85, min(1.15, float(speed)))

        # Check cache first
        if self.cache:
            cached_audio = self.cache.get_tts_audio(text, v, sp, self.default_model)
            if cached_audio:
                # Yield in chunks to preserve streaming semantics without API consumption
                chunk_size = 1024
                for i in range(0, len(cached_audio), chunk_size):
                    yield cached_audio[i : i + chunk_size]
                return

        payload = {
            "text": text,
            "voice": v,
            "model": self.default_model,
            "language": language or self.default_language,
            "speed": sp,
            "audio_config": {
                "sample_rate": sample_rate or self.sample_rate,
                "container": "wav",
            },
        }

        t_start = time.time()
        first_chunk_received = False
        headers = self._get_headers()
        headers["Accept"] = "text/event-stream"
        collected_chunks = []

        async with httpx.AsyncClient(timeout=30.0) as client:
            async with client.stream(
                "POST",
                self.sse_url,
                headers=headers,
                json=payload,
            ) as response:
                if response.status_code != 200:
                    err_body = await response.aread()
                    logger.error(
                        "Timbre SSE error %d: %s", response.status_code, err_body.decode(errors="ignore")
                    )
                    raise RuntimeError(
                        f"Timbre SSE failed ({response.status_code}): {err_body.decode(errors='ignore')}"
                    )

                async for line in response.aiter_lines():
                    if not line:
                        continue
                    if line.startswith("data:"):
                        data_str = line[5:].strip()
                        if not data_str or data_str == "[DONE]":
                            continue
                        try:
                            parsed = json.loads(data_str)
                            import base64
                            audio_b64 = parsed.get("audio") or parsed.get("audio_content")
                            if audio_b64:
                                chunk = base64.b64decode(audio_b64)
                            else:
                                chunk = b""
                        except Exception:
                            chunk = data_str.encode("utf-8")

                        if chunk:
                            if not first_chunk_received:
                                first_chunk_received = True
                                ttfc = (time.time() - t_start) * 1000
                                logger.info("Timbre TTS TTFC: %.2f ms", ttfc)
                            collected_chunks.append(chunk)
                            yield chunk

        # Cache complete synthesized audio
        if self.cache and collected_chunks:
            self.cache.save_tts_audio(text, v, sp, self.default_model, b"".join(collected_chunks))

    async def synthesize_rest(
        self,
        text: str,
        voice: Optional[str] = None,
        language: Optional[str] = None,
        speed: float = 1.0,
        sample_rate: Optional[int] = None,
    ) -> bytes:
        """
        Non-streaming REST synthesis for testing and baseline comparison.
        Returns the complete audio bytes.
        Checks disk cache first to conserve API credits.
        """
        v = voice or self.default_voice
        sp = max(0.85, min(1.15, float(speed)))

        if self.cache:
            cached_audio = self.cache.get_tts_audio(text, v, sp, self.default_model)
            if cached_audio:
                return cached_audio

        payload = {
            "text": text,
            "voice": v,
            "model": self.default_model,
            "language": language or self.default_language,
            "speed": sp,
            "audio_config": {
                "sample_rate": sample_rate or self.sample_rate,
                "container": "wav",
            },
        }

        t_start = time.time()
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                self.rest_url,
                headers=self._get_headers(),
                json=payload,
            )
            elapsed_ms = (time.time() - t_start) * 1000
            if resp.status_code != 200:
                logger.error("Timbre REST error %d: %s", resp.status_code, resp.text)
                raise RuntimeError(f"Timbre REST error ({resp.status_code}): {resp.text}")

            logger.info("Timbre REST synthesis completed in %.2f ms", elapsed_ms)
            content_type = resp.headers.get("content-type", "")
            if "json" in content_type:
                data = resp.json()
                import base64
                b64 = data.get("audio") or data.get("audio_content") or ""
                audio = base64.b64decode(b64)
            else:
                audio = resp.content

            if self.cache and audio:
                self.cache.save_tts_audio(text, v, sp, self.default_model, audio)
            return audio
