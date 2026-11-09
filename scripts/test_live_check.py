"""Test live Gnani Prisma STT and Timbre TTS services without printing API keys."""

import asyncio
import json
import os
import sys
import time
from pathlib import Path
from dotenv import load_dotenv
import soundfile as sf

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))

load_dotenv()

from src.gnani.tts_client import TimbreTTSClient
from src.gnani.stt_stream import PrismaSTTStream, STTEvent


async def main():
    root = Path(__file__).resolve().parents[1]
    api_key = os.getenv("GNANI_API_KEY", "").strip()
    out_path = root / "logs" / "live_check.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    result = {
        "timestamp_utc": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
        "has_api_key": bool(api_key),
        "tts": {},
        "stt": {},
        "live_mode_verified": False,
    }

    if not api_key:
        result["error"] = "GNANI_API_KEY is not set."
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2)
        print("No API key. Wrote live_check.json")
        return

    # 1. Timbre TTS Live Test
    tts_client = TimbreTTSClient(api_key=api_key, enable_cache=False)
    test_text = "Namaste, VaniSTU turn taking system live test."
    t0 = time.time()
    try:
        audio_bytes = await tts_client.synthesize_rest(test_text, speed=1.0)
        dur_s = len(audio_bytes) / 16000.0  # 8000 Hz 16-bit PCM = 16000 bytes/sec
        result["tts"] = {
            "status": "success",
            "text": test_text,
            "bytes_received": len(audio_bytes),
            "estimated_duration_sec": round(dur_s, 2),
            "latency_ms": round((time.time() - t0) * 1000, 2),
        }
    except Exception as e:
        result["tts"] = {
            "status": "failed",
            "error": str(e),
            "latency_ms": round((time.time() - t0) * 1000, 2),
        }

    # 2. Prisma STT Live Test
    clip_path = root / "demo" / "scenarios" / "fast_caller.wav"
    audio_data, sr = sf.read(clip_path, dtype="int16")
    pcm_bytes = audio_data.tobytes()

    received_transcripts = []
    t_stt_start = time.time()

    async def on_stt_event(ev: STTEvent):
        if ev.text:
            received_transcripts.append(ev.text)

    stt_client = PrismaSTTStream(
        api_key=api_key,
        language_code="hi-IN",
        sample_rate=8000,
        min_silence_ms=1500,
        on_event=on_stt_event,
    )

    try:
        await asyncio.wait_for(stt_client.connect(), timeout=5.0)
        # Send audio in 1024-byte frames with simulated real-time spacing
        frame_bytes = 1024
        for i in range(0, len(pcm_bytes), frame_bytes):
            chunk = pcm_bytes[i : i + frame_bytes]
            await stt_client.send_audio_chunk(chunk)
            await asyncio.sleep(0.01)  # fast stream for live test

        # Send commit to force final transcript emission
        await stt_client.commit()
        # Wait up to 3 seconds for response
        await asyncio.sleep(2.0)
        await stt_client.close()

        final_transcript = " ".join(received_transcripts).strip()
        result["stt"] = {
            "status": "success",
            "audio_duration_sec": round(len(pcm_bytes) / 16000.0, 2),
            "transcript_count": len(received_transcripts),
            "transcript": final_transcript,
            "latency_ms": round((time.time() - t_stt_start) * 1000, 2),
        }
    except Exception as e:
        result["stt"] = {
            "status": "failed",
            "error": str(e),
            "latency_ms": round((time.time() - t_stt_start) * 1000, 2),
        }

    result["live_mode_verified"] = (
        result["tts"].get("status") == "success" and result["stt"].get("status") == "success"
    )

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)

    print("Live check finished:")
    print("TTS:", result["tts"].get("status"))
    print("STT:", result["stt"].get("status"))
    print("Verified:", result["live_mode_verified"])


if __name__ == "__main__":
    asyncio.run(main())
