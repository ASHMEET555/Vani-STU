"""Multi-voice Hinglish synthesis and exact frame-level label construction.

Uses edge-tts (free neural Indian voices), trims silence, stitches compound pauses,
applies telephony simulation, and creates 50 Hz frame labels (4-class).
"""

import asyncio
import io
import json
import logging
from pathlib import Path
import random
import edge_tts
import librosa
import numpy as np
import soundfile as sf
from src.audio.telephony import simulate_telephony

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

INDIAN_VOICES = [
    "en-IN-NeerjaNeural",
    "en-IN-PrabhatNeural",
    "hi-IN-MadhurNeural",
    "hi-IN-SwaraNeural",
]

FRAME_RATE_HZ = 50
FRAME_MS = 20
SAMPLES_PER_FRAME = 160  # at 8000 Hz: 160 samples = 20 ms
TRAILING_SPEECH_PAD_FRAMES = 8  # first 150-160 ms of silence stays SPEECH (Class 0)


async def synthesize_text_clip(text: str, voice: str, rate_pct: int = 0) -> np.ndarray:
    """Synthesize text to float32 8 kHz audio array with leading/trailing silence trimmed."""
    rate_str = f"{rate_pct:+d}%" if rate_pct != 0 else "+0%"
    comm = edge_tts.Communicate(text, voice, rate=rate_str)
    raw_mp3 = b""
    async for chunk in comm.stream():
        if chunk["type"] == "audio":
            raw_mp3 += chunk["data"]

    # Decode audio
    audio, orig_sr = sf.read(io.BytesIO(raw_mp3))
    if audio.ndim > 1:
        audio = audio.mean(axis=1)

    # Resample to 8000 Hz if needed
    if orig_sr != 8000:
        audio = librosa.resample(audio.astype(np.float32), orig_sr=orig_sr, target_sr=8000)
    else:
        audio = audio.astype(np.float32)

    # Trim leading and trailing silence (energy threshold 25 dB below peak)
    audio_trimmed, _ = librosa.effects.trim(audio, top_db=25)
    if len(audio_trimmed) == 0:
        audio_trimmed = np.zeros(160, dtype=np.float32)
    return audio_trimmed


def build_two_clause_clip(
    audio_a: np.ndarray,
    audio_b: np.ndarray,
    pause_sec: float,
    final_silence_sec: float,
) -> tuple[np.ndarray, np.ndarray, dict]:
    """
    Stitch A + thinking pause + B + final silence.
    Generates exact 50 Hz frame labels:
    - 0: SPEECH (spoken frames + first 150 ms of trailing silence)
    - 2: THINKING_PAUSE (pause frames >= 150 ms before Clause B)
    - 3: END_OF_TURN (silence frames >= 150 ms after final clause)
    """
    pause_samples = int(pause_sec * 8000)
    final_silence_samples = int(final_silence_sec * 8000)

    silence_pause = np.zeros(pause_samples, dtype=np.float32)
    silence_final = np.zeros(final_silence_samples, dtype=np.float32)

    # Combined raw audio
    full_audio = np.concatenate([audio_a, silence_pause, audio_b, silence_final])
    total_frames = int(np.ceil(len(full_audio) / SAMPLES_PER_FRAME))
    labels = np.zeros(total_frames, dtype=np.int64)

    # Frame boundaries
    frames_a = int(len(audio_a) / SAMPLES_PER_FRAME)
    frames_pause = int(pause_samples / SAMPLES_PER_FRAME)
    frames_b = int(len(audio_b) / SAMPLES_PER_FRAME)
    frames_final = int(final_silence_samples / SAMPLES_PER_FRAME)

    # 1. Clause A: Speech
    labels[:frames_a] = 0

    # 2. Thinking Pause: First 150 ms (8 frames) remain 0 (SPEECH); rest are 2 (THINKING_PAUSE)
    idx_pause_start = frames_a
    idx_pause_end = frames_a + frames_pause
    pause_speech_pad = min(TRAILING_SPEECH_PAD_FRAMES, frames_pause)
    labels[idx_pause_start : idx_pause_start + pause_speech_pad] = 0
    labels[idx_pause_start + pause_speech_pad : idx_pause_end] = 2

    # 3. Clause B: Speech
    idx_b_start = idx_pause_end
    idx_b_end = idx_b_start + frames_b
    labels[idx_b_start:idx_b_end] = 0

    # 4. Final Silence: First 150 ms remain 0 (SPEECH); rest are 3 (END_OF_TURN)
    idx_final_start = idx_b_end
    final_speech_pad = min(TRAILING_SPEECH_PAD_FRAMES, frames_final)
    labels[idx_final_start : idx_final_start + final_speech_pad] = 0
    labels[idx_final_start + final_speech_pad :] = 3

    meta = {
        "frames_a": frames_a,
        "frames_pause": frames_pause,
        "frames_b": frames_b,
        "frames_final": frames_final,
        "pause_sec": pause_sec,
        "final_silence_sec": final_silence_sec,
    }
    return full_audio, labels, meta


def build_single_clause_clip(
    audio: np.ndarray,
    final_silence_sec: float,
) -> tuple[np.ndarray, np.ndarray, dict]:
    """Stitch single clause + final silence."""
    final_silence_samples = int(final_silence_sec * 8000)
    silence_final = np.zeros(final_silence_samples, dtype=np.float32)

    full_audio = np.concatenate([audio, silence_final])
    total_frames = int(np.ceil(len(full_audio) / SAMPLES_PER_FRAME))
    labels = np.zeros(total_frames, dtype=np.int64)

    frames_speech = int(len(audio) / SAMPLES_PER_FRAME)
    labels[:frames_speech] = 0

    final_pad = min(TRAILING_SPEECH_PAD_FRAMES, total_frames - frames_speech)
    labels[frames_speech : frames_speech + final_pad] = 0
    labels[frames_speech + final_pad :] = 3

    meta = {
        "frames_speech": frames_speech,
        "frames_final": total_frames - frames_speech,
        "final_silence_sec": final_silence_sec,
    }
    return full_audio, labels, meta


async def process_dataset(
    sentences_file: Path = Path("data/sentences.jsonl"),
    output_dir: Path = Path("data"),
    max_clips: int = 250,
):
    """Synthesize corpus sentences, construct labels, and save to data/."""
    wav_dir = output_dir / "wav"
    labels_dir = output_dir / "labels"
    wav_dir.mkdir(parents=True, exist_ok=True)
    labels_dir.mkdir(parents=True, exist_ok=True)

    with open(sentences_file, "r", encoding="utf-8") as f:
        sentences = [json.loads(line) for line in f]

    # Select balanced subset up to max_clips
    random.seed(42)
    selected = sentences[:max_clips]
    manifest = []

    logger.info("Starting synthesis of %d clips using Indian neural voices...", len(selected))

    for idx, item in enumerate(selected):
        voice = random.choice(INDIAN_VOICES)
        rate_pct = random.randint(-15, 15)
        item_id = item["id"]

        try:
            if item["type"] == "two_clause":
                audio_a = await synthesize_text_clip(item["a"], voice, rate_pct)
                audio_b = await synthesize_text_clip(item["b"], voice, rate_pct)
                pause_s = round(random.uniform(0.4, 1.4), 2)
                final_s = round(random.uniform(0.5, 1.5), 2)
                audio_raw, labels, meta = build_two_clause_clip(audio_a, audio_b, pause_s, final_s)
            else:
                audio = await synthesize_text_clip(item["text"], voice, rate_pct)
                final_s = round(random.uniform(0.5, 1.5), 2)
                audio_raw, labels, meta = build_single_clause_clip(audio, final_s)

            # Apply telephony simulation (300-3400 Hz bandpass, µ-law, gain jitter)
            telephony_audio = simulate_telephony(audio_raw, orig_sr=8000, target_sr=8000)

            # Ensure lengths match exactly
            expected_samples = len(labels) * SAMPLES_PER_FRAME
            if len(telephony_audio) < expected_samples:
                telephony_audio = np.pad(telephony_audio, (0, expected_samples - len(telephony_audio)))
            elif len(telephony_audio) > expected_samples:
                telephony_audio = telephony_audio[:expected_samples]

            # Save wav and labels
            wav_path = wav_dir / f"{item_id}.wav"
            label_path = labels_dir / f"{item_id}.npy"

            # Save as 16-bit PCM WAV
            pcm_16 = (np.clip(telephony_audio, -1.0, 1.0) * 32767).astype(np.int16)
            sf.write(wav_path, pcm_16, 8000, subtype="PCM_16")
            np.save(label_path, labels)

            manifest_entry = {
                "id": item_id,
                "type": item["type"],
                "voice": voice,
                "rate_pct": rate_pct,
                "wav_path": str(wav_path.as_posix()),
                "label_path": str(label_path.as_posix()),
                "num_frames": len(labels),
                "duration_sec": len(telephony_audio) / 8000.0,
                **meta,
            }
            manifest.append(manifest_entry)

            if (idx + 1) % 25 == 0 or (idx + 1) == len(selected):
                logger.info("Synthesized %d/%d clips (%.1f s avg duration)", idx + 1, len(selected), manifest_entry["duration_sec"])

        except Exception as e:
            logger.error("Error synthesizing %s: %s", item_id, e)

    manifest_file = output_dir / "clips_manifest.jsonl"
    with open(manifest_file, "w", encoding="utf-8") as f:
        for m in manifest:
            f.write(json.dumps(m) + "\n")

    logger.info("Saved %d synthesized audio clips and labels to %s", len(manifest), manifest_file)
    return manifest


def main():
    asyncio.run(process_dataset(max_clips=150))


if __name__ == "__main__":
    main()
