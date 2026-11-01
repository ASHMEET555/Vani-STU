"""Phase 1 Verification Script for Gnani Prisma STT & Timbre TTS."""

import asyncio
import io
import json
import os
import sys
import time
from pathlib import Path

import dotenv
import edge_tts
import numpy as np
import soundfile as sf

# Add workspace to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.audio.vad import SileroVAD
from src.gnani.stt_stream import PrismaSTTStream, STTEvent
from src.gnani.tts_client import TimbreTTSClient

dotenv.load_dotenv()


async def generate_test_hinglish_audio(output_wav: Path, pause_duration_s: float = 0.9) -> bytes:
    """Generate synthetic 8 kHz Hinglish audio: Clause A + silence pause + Clause B."""
    voice = "en-IN-NeerjaNeural"
    clause_a = "Bhaiya mera refund status"
    clause_b = "abhi tak update nahi hua"

    comm_a = edge_tts.Communicate(clause_a, voice)
    data_a = b""
    async for chunk in comm_a.stream():
        if chunk["type"] == "audio":
            data_a += chunk["data"]

    comm_b = edge_tts.Communicate(clause_b, voice)
    data_b = b""
    async for chunk in comm_b.stream():
        if chunk["type"] == "audio":
            data_b += chunk["data"]

    # Decode audio using soundfile
    audio_a, sr_a = sf.read(io.BytesIO(data_a))
    audio_b, sr_b = sf.read(io.BytesIO(data_b))

    # Convert to mono if stereo
    if audio_a.ndim > 1:
        audio_a = audio_a.mean(axis=1)
    if audio_b.ndim > 1:
        audio_b = audio_b.mean(axis=1)

    # Resample to 8000 Hz if needed
    import librosa
    if sr_a != 8000:
        audio_a = librosa.resample(audio_a.astype(np.float32), orig_sr=sr_a, target_sr=8000)
    if sr_b != 8000:
        audio_b = librosa.resample(audio_b.astype(np.float32), orig_sr=sr_b, target_sr=8000)

    # Trim leading and trailing silence
    audio_a, _ = librosa.effects.trim(audio_a, top_db=25)
    audio_b, _ = librosa.effects.trim(audio_b, top_db=25)

    # Insert pause
    pause_samples = int(8000 * pause_duration_s)
    silence = np.zeros(pause_samples, dtype=np.float32)

    combined = np.concatenate([audio_a, silence, audio_b, np.zeros(int(8000 * 0.8), dtype=np.float32)])
    combined_int16 = (np.clip(combined, -1.0, 1.0) * 32767).astype(np.int16)

    output_wav.parent.mkdir(parents=True, exist_ok=True)
    sf.write(output_wav, combined_int16, 8000, subtype="PCM_16")
    print(f"Generated test Hinglish clip at {output_wav} ({len(combined_int16)/8000:.2f} s)")
    return combined_int16.tobytes()


async def run_stt_test(
    api_key: str,
    pcm_bytes: bytes,
    min_silence_ms: int,
    send_commit_at_sec: float | None = None,
    test_name: str = "stt_test",
) -> list[STTEvent]:
    """Stream PCM audio through Prisma STT and collect events."""
    events: list[STTEvent] = []

    async def on_event(ev: STTEvent):
        events.append(ev)
        print(f"[{test_name}] Event {ev.event_type} at +{ev.wall_clock_time - t0:.3f}s: {ev.data}")

    stream = PrismaSTTStream(
        api_key=api_key,
        language_code="en-IN",
        sample_rate=8000,
        min_silence_ms=min_silence_ms,
        on_event=on_event,
    )

    t0 = time.time()
    await stream.connect()

    # Stream in 1024-byte frames every 64 ms (real-time cadence)
    frame_size = 1024
    total_frames = len(pcm_bytes) // frame_size

    commit_sent = False
    for i in range(total_frames):
        current_time_sec = (i * 512) / 8000.0
        chunk = pcm_bytes[i * frame_size : (i + 1) * frame_size]
        await stream.send_audio_chunk(chunk, enforce_realtime_pacing=True)

        if (
            send_commit_at_sec is not None
            and not commit_sent
            and current_time_sec >= send_commit_at_sec
        ):
            print(f"[{test_name}] >>> Sending commit frame at {current_time_sec:.2f}s")
            await stream.commit()
            commit_sent = True

    # Wait for trailing events
    await asyncio.sleep(2.0)
    await stream.close()
    return events


async def main():
    print("=" * 70)
    print("VaniSTU - Phase 1 Verification: Gnani STT & TTS Integration")
    print("=" * 70)

    api_key = os.getenv("GNANI_API_KEY", "").strip()
    if not api_key or api_key == "your_gnani_api_key_here":
        print("\n[WARNING] GNANI_API_KEY is not configured in .env!")
        print("Please set your valid API key in .env to run live API tests against Gnani.")
        print("Offline/local tests (Silero VAD, Edge TTS audio generation) will proceed.\n")

    logs_dir = Path("eval/phase1_logs")
    logs_dir.mkdir(parents=True, exist_ok=True)

    # 1. Generate test Hinglish clip (0.9s pause)
    test_wav = logs_dir / "hinglish_0.9s_pause.wav"
    pcm_bytes = await generate_test_hinglish_audio(test_wav, pause_duration_s=0.9)

    # 2. Test Silero VAD on the audio
    print("\n--- Testing Silero VAD at 8 kHz ---")
    vad = SileroVAD(threshold=0.5, sample_rate=8000)
    samples = np.frombuffer(pcm_bytes, dtype=np.int16)
    chunk_samples = 256  # 32 ms
    speech_chunks = 0
    total_chunks = len(samples) // chunk_samples
    for i in range(total_chunks):
        c = samples[i * chunk_samples : (i + 1) * chunk_samples]
        is_sp, _ = vad.is_speech(c)
        if is_sp:
            speech_chunks += 1
    print(f"Silero VAD analyzed {total_chunks} frames (32 ms each): {speech_chunks} speech frames detected.")

    if not api_key or api_key == "your_gnani_api_key_here":
        print("\nSkipping live Gnani API calls. Add GNANI_API_KEY to .env and re-run.")
        return

    # 3. Live STT Test: Baseline B0 (min_silence_ms=500)
    print("\n--- Testing Prisma STT at 500 ms silence timeout (B0 baseline) ---")
    events_500 = await run_stt_test(api_key, pcm_bytes, min_silence_ms=500, test_name="B0_500ms")
    with open(logs_dir / "stt_b0_500ms.json", "w") as f:
        json.dump([e.data for e in events_500], f, indent=2)

    # 4. Live STT Test: VaniSTU setting (min_silence_ms=1500)
    print("\n--- Testing Prisma STT at 1500 ms silence timeout (VaniSTU baseline) ---")
    events_1500 = await run_stt_test(api_key, pcm_bytes, min_silence_ms=1500, test_name="VaniSTU_1500ms")
    with open(logs_dir / "stt_vanistu_1500ms.json", "w") as f:
        json.dump([e.data for e in events_1500], f, indent=2)

    # 5. Live STT Test: Commit frame during pause
    print("\n--- Testing Prisma STT commit frame at 1500 ms timeout ---")
    events_commit = await run_stt_test(
        api_key, pcm_bytes, min_silence_ms=1500, send_commit_at_sec=1.6, test_name="Commit_Test"
    )
    with open(logs_dir / "stt_commit_test.json", "w") as f:
        json.dump([e.data for e in events_commit], f, indent=2)

    # 6. Live TTS Test: Timbre v2.5 speed variations
    print("\n--- Testing Timbre v2.5 TTS (SSE and speed variations) ---")
    tts_client = TimbreTTSClient(api_key=api_key)
    for speed in [0.85, 1.0, 1.15]:
        print(f"Synthesizing at speed {speed}...")
        try:
            chunks = []
            async for chunk in tts_client.stream_audio_sse(
                "Aapka refund initiate ho chuka hai, do din mein account mein aa jayega.",
                speed=speed,
            ):
                chunks.append(chunk)
            print(f"Received {len(chunks)} audio chunks for speed {speed}.")
        except Exception as e:
            print(f"Timbre TTS test error for speed {speed}: {e}")

    print("\nPhase 1 verification completed! Logs saved to eval/phase1_logs/")


if __name__ == "__main__":
    asyncio.run(main())
