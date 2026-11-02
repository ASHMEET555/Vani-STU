"""Gnani Prisma v2.5 Realtime STT Streaming Client via WebSocket."""

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Coroutine, Dict, Optional
import websockets

logger = logging.getLogger(__name__)

FRAME_BYTES = 1024  # 512 samples * 2 bytes/sample (s16le) = 64 ms at 8 kHz
FRAME_DURATION_SEC = 0.064  # 64 ms


@dataclass
class STTEvent:
    event_type: str  # connected, speech_start, processing, transcript, error, closed
    data: Dict[str, Any] = field(default_factory=dict)
    wall_clock_time: float = field(default_factory=time.time)
    text: Optional[str] = None
    audio_duration_ms: Optional[int] = None
    latency: Optional[float] = None
    segment_index: Optional[int] = None
    is_final: Optional[bool] = None


class PrismaSTTStream:
    """Realtime WebSocket streaming client for Gnani Prisma v2.5 STT."""

    def __init__(
        self,
        api_key: str,
        language_code: str = "en-IN",
        sample_rate: int = 8000,
        vad_threshold: float = 0.7,
        min_speech_ms: int = 200,
        min_silence_ms: int = 1500,
        model: Optional[str] = None,
        url: str = "wss://api.vachana.ai/stt/v3/stream",
        on_event: Optional[Callable[[STTEvent], Coroutine[Any, Any, None]]] = None,
    ):
        self.api_key = api_key
        self.language_code = language_code
        self.sample_rate = sample_rate
        self.vad_threshold = vad_threshold
        self.min_speech_ms = min_speech_ms
        self.min_silence_ms = min_silence_ms
        self.model = model
        self.url = url
        self.on_event = on_event

        self.ws: Optional[websockets.WebSocketClientProtocol] = None
        self._recv_task: Optional[asyncio.Task] = None
        self._audio_buffer = bytearray()
        self._is_running = False
        self._events_history = []
        self._last_send_time: Optional[float] = None

    @property
    def is_connected(self) -> bool:
        if self.ws is None:
            return False
        if hasattr(self.ws, "state"):
            return self.ws.state.name == "OPEN"
        return not getattr(self.ws, "closed", True)

    async def connect(self):
        """Establish WebSocket connection with specified telephony headers."""
        headers = {
            "x-api-key-id": self.api_key,
            "language_code": self.language_code,
            "x-sample-rate": str(self.sample_rate),
            "x-vad-threshold": str(self.vad_threshold),
            "x-min-speech-ms": str(self.min_speech_ms),
            "x-min-silence-ms": str(self.min_silence_ms),
            "x-idle-timeout-sec": "60",
        }
        if self.model:
            headers["model"] = self.model

        logger.info(
            "Connecting to Gnani STT %s (lang=%s, min_silence=%dms)",
            self.url,
            self.language_code,
            self.min_silence_ms,
        )

        # websockets connect with custom headers
        self.ws = await websockets.connect(
            self.url,
            additional_headers=headers,
            ping_interval=10,
            ping_timeout=10,
        )
        self._is_running = True
        self._recv_task = asyncio.create_task(self._receive_loop())

    async def _emit_event(self, event: STTEvent):
        self._events_history.append(event)
        if self.on_event:
            try:
                await self.on_event(event)
            except Exception as e:
                logger.error("Error in on_event callback: %s", e)

    async def _receive_loop(self):
        """Listen for server events: connected, speech_start, processing, transcript, error."""
        try:
            async for message in self.ws:
                t_recv = time.time()
                try:
                    payload = json.loads(message)
                except Exception:
                    payload = {"raw": message}

                event_type = payload.get("event") or payload.get("type", "unknown")
                event = STTEvent(
                    event_type=event_type,
                    data=payload,
                    wall_clock_time=t_recv,
                    text=payload.get("text"),
                    audio_duration_ms=payload.get("audio_duration_ms"),
                    latency=payload.get("latency"),
                    segment_index=payload.get("segment_index"),
                    is_final=payload.get("is_final"),
                )
                logger.debug("Prisma STT event: %s -> %s", event_type, payload)
                await self._emit_event(event)
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.error("WebSocket receive loop error: %s", e)
            await self._emit_event(
                STTEvent(event_type="error", data={"error": str(e)}, wall_clock_time=time.time())
            )
        finally:
            code = getattr(self.ws, "close_code", None)
            reason = getattr(self.ws, "close_reason", None)
            logger.info("WebSocket connection closed. code=%s, reason=%s", code, reason)
            await self._emit_event(
                STTEvent(event_type="closed", data={"code": code, "reason": reason}, wall_clock_time=time.time())
            )

    async def send_audio_chunk(self, pcm_bytes: bytes, enforce_realtime_pacing: bool = False):
        """
        Buffer PCM s16le bytes and transmit in exact 1024-byte frames (64 ms).
        If enforce_realtime_pacing is True, sleep to match 64 ms per frame cadence.
        """
        if not self.is_connected:
            code = getattr(self.ws, "close_code", None) if self.ws else None
            reason = getattr(self.ws, "close_reason", None) if self.ws else None
            raise RuntimeError(f"WebSocket is not connected (code={code}, reason={reason})")

        self._audio_buffer.extend(pcm_bytes)

        while len(self._audio_buffer) >= FRAME_BYTES:
            frame = bytes(self._audio_buffer[:FRAME_BYTES])
            del self._audio_buffer[:FRAME_BYTES]

            if enforce_realtime_pacing and self._last_send_time is not None:
                elapsed = time.time() - self._last_send_time
                wait_time = FRAME_DURATION_SEC - elapsed
                if wait_time > 0:
                    await asyncio.sleep(wait_time)

            if not self.is_connected:
                break
            await self.ws.send(frame)
            self._last_send_time = time.time()

    async def commit(self):
        """Send explicit commit control frame to immediately close the current utterance segment."""
        if not self.is_connected:
            raise RuntimeError("WebSocket is not connected")

        commit_msg = json.dumps({"type": "commit"})
        logger.info("Sending STT commit frame at %f", time.time())
        await self.ws.send(commit_msg)

    async def close(self):
        """Flush remaining buffer (pad if needed) and cleanly close socket."""
        self._is_running = False
        if self._audio_buffer and self.is_connected:
            pad_len = FRAME_BYTES - len(self._audio_buffer)
            self._audio_buffer.extend(b"\x00" * pad_len)
            try:
                await self.ws.send(bytes(self._audio_buffer))
            except Exception:
                pass
            self._audio_buffer.clear()

        if self._recv_task and not self._recv_task.done():
            self._recv_task.cancel()
            try:
                await self._recv_task
            except asyncio.CancelledError:
                pass

        if self.ws and self.is_connected:
            await self.ws.close()
            self.ws = None
