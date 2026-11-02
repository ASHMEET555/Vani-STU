"""Noise augmentation and acoustic telephony noise generation for VaniSTU training.

Generates realistic telephony noise profiles (traffic rumble, transient horns, cooker whistles,
office background) and overlays them at SNR 5-15 dB, including:
- Transient horns inside thinking pauses (labels remain THINKING_PAUSE)
- Standalone noise clips for agent-speaking false barge-in testing (labeled NON_SPEECH)
"""

import json
import logging
from pathlib import Path
import random
import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def generate_telephony_traffic_noise(duration_sec: float, fs: int = 8000) -> np.ndarray:
    """Generate low-frequency urban traffic / vehicle rumble noise."""
    n_samples = int(duration_sec * fs)
    white = np.random.randn(n_samples).astype(np.float32)
    # Bandpass 80 Hz - 900 Hz for engine/road rumble
    sos = butter(3, [80.0 / (0.5 * fs), 900.0 / (0.5 * fs)], btype="band", output="sos")
    rumble = sosfilt(sos, white)
    return (rumble / (np.max(np.abs(rumble)) + 1e-6)).astype(np.float32)


def generate_horn_transient(duration_sec: float = 0.4, fs: int = 8000) -> np.ndarray:
    """Generate a dual-tone Indian vehicle horn transient (harmonic dual frequency ~380 Hz + 480 Hz)."""
    t = np.linspace(0, duration_sec, int(duration_sec * fs), endpoint=False)
    # Dual-tone horn typical of Indian autorickshaws / bikes
    tone1 = np.sin(2 * np.pi * 385.0 * t) + 0.5 * np.sin(2 * np.pi * 770.0 * t)
    tone2 = np.sin(2 * np.pi * 485.0 * t) + 0.4 * np.sin(2 * np.pi * 970.0 * t)
    envelope = np.ones_like(t)
    fade_len = int(0.03 * fs)
    envelope[:fade_len] = np.linspace(0, 1, fade_len)
    envelope[-fade_len:] = np.linspace(1, 0, fade_len)
    horn = (tone1 + tone2) * envelope
    return (horn / (np.max(np.abs(horn)) + 1e-6)).astype(np.float32)


def generate_cooker_whistle_transient(duration_sec: float = 0.6, fs: int = 8000) -> np.ndarray:
    """Generate pressure cooker whistle transient (~2200-2800 Hz noise hiss)."""
    n_samples = int(duration_sec * fs)
    white = np.random.randn(n_samples).astype(np.float32)
    sos = butter(3, [2000.0 / (0.5 * fs), 3200.0 / (0.5 * fs)], btype="band", output="sos")
    whistle = sosfilt(sos, white)
    return (whistle / (np.max(np.abs(whistle)) + 1e-6)).astype(np.float32)


def overlay_noise(signal: np.ndarray, noise: np.ndarray, snr_db: float) -> np.ndarray:
    """Mix additive noise into signal at specified SNR (dB)."""
    # Ensure noise matches exact length of signal
    if len(noise) < len(signal):
        noise = np.pad(noise, (0, len(signal) - len(noise)), mode="wrap")
    elif len(noise) > len(signal):
        noise = noise[: len(signal)]

    sig_power = np.mean(signal**2) + 1e-9
    noise_power = np.mean(noise**2) + 1e-9

    target_noise_power = sig_power / (10.0 ** (snr_db / 10.0))
    scale = np.sqrt(target_noise_power / noise_power)
    mixed = signal + noise * scale
    return np.clip(mixed, -1.0, 1.0).astype(np.float32)


def augment_clips(
    manifest_path: Path = Path("data/clips_manifest.jsonl"),
    output_dir: Path = Path("data"),
    num_agent_speaking_clips: int = 25,
):
    """
    Augment synthesized clips with traffic noise, horns inside pauses, and standalone
    non-speech noise clips for agent-speaking barge-in evaluation.
    """
    wav_dir = output_dir / "wav"
    labels_dir = output_dir / "labels"
    augmented_manifest = []

    with open(manifest_path, "r", encoding="utf-8") as f:
        clips = [json.loads(line) for line in f]

    random.seed(42)
    np.random.seed(42)

    logger.info("Applying noise overlays to %d speech clips...", len(clips))

    for clip in clips:
        wav_path = Path(clip["wav_path"])
        label_path = Path(clip["label_path"])

        if not wav_path.exists() or not label_path.exists():
            continue

        audio, sr = sf.read(wav_path)
        labels = np.load(label_path)
        duration_s = len(audio) / sr

        # 1. Overlay ambient background traffic rumble at SNR 10-18 dB
        traffic = generate_telephony_traffic_noise(duration_s, fs=sr)
        snr = random.uniform(10.0, 18.0)
        mixed = overlay_noise(audio, traffic, snr_db=snr)

        # 2. In 40% of clips, inject a transient horn burst
        # If two-clause, inject specifically inside the thinking pause!
        if clip.get("type") == "two_clause" and random.random() < 0.45:
            frames_a = clip.get("frames_a", 0)
            frames_pause = clip.get("frames_pause", 0)
            if frames_pause > 15:
                pause_sample_start = int((frames_a + 8) * 160)
                horn = generate_horn_transient(duration_sec=0.35, fs=sr)
                horn_len = min(len(horn), len(mixed) - pause_sample_start)
                if horn_len > 0:
                    mixed[pause_sample_start : pause_sample_start + horn_len] += horn[:horn_len] * 0.45
                    # NOTE: Label stays 2 (THINKING_PAUSE) because speech follows!

        # Save back augmented audio
        pcm_16 = (np.clip(mixed, -1.0, 1.0) * 32767).astype(np.int16)
        sf.write(wav_path, pcm_16, sr, subtype="PCM_16")
        augmented_manifest.append(clip)

    # 3. Create standalone NON_SPEECH clips (horns, cooker whistles, silence)
    # Labeled as 1 (NON_SPEECH) for agent speaking / false barge-in testing
    logger.info("Generating %d standalone NON_SPEECH clips for false barge-in testing...", num_agent_speaking_clips)
    for i in range(num_agent_speaking_clips):
        clip_id = f"non_speech_{i:04d}"
        duration_s = round(random.uniform(2.5, 4.0), 2)
        total_samples = int(duration_s * 8000)
        total_frames = int(np.ceil(total_samples / 160))

        # Base ambient silence
        bg = generate_telephony_traffic_noise(duration_s, fs=8000) * 0.05
        # Inject transient noise event (horn or whistle)
        if random.random() < 0.6:
            horn = generate_horn_transient(duration_sec=0.4, fs=8000)
            pos = random.randint(int(0.5 * 8000), total_samples - len(horn) - 100)
            bg[pos : pos + len(horn)] += horn * random.uniform(0.3, 0.7)
        else:
            whistle = generate_cooker_whistle_transient(duration_sec=0.5, fs=8000)
            pos = random.randint(int(0.5 * 8000), total_samples - len(whistle) - 100)
            bg[pos : pos + len(whistle)] += whistle * random.uniform(0.3, 0.6)

        pcm_16 = (np.clip(bg, -1.0, 1.0) * 32767).astype(np.int16)
        wav_path = wav_dir / f"{clip_id}.wav"
        label_path = labels_dir / f"{clip_id}.npy"

        # All frames are NON_SPEECH (Class 1)
        labels = np.ones(total_frames, dtype=np.int64)

        sf.write(wav_path, pcm_16, 8000, subtype="PCM_16")
        np.save(label_path, labels)

        augmented_manifest.append({
            "id": clip_id,
            "type": "non_speech",
            "voice": "none",
            "rate_pct": 0,
            "wav_path": str(wav_path.as_posix()),
            "label_path": str(label_path.as_posix()),
            "num_frames": total_frames,
            "duration_sec": duration_s,
        })

    # Save final augmented manifest
    with open(output_dir / "augmented_manifest.jsonl", "w", encoding="utf-8") as f:
        for entry in augmented_manifest:
            f.write(json.dumps(entry) + "\n")

    logger.info("Total augmented dataset: %d clips (speech + non-speech)", len(augmented_manifest))


def main():
    augment_clips()


if __name__ == "__main__":
    main()
