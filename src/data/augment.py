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


class RealIndianNoiseBank:
    """Loads and serves real Indian ambient noises and acoustic transients from data/indian_noise/."""

    def __init__(self, noise_dir: Path = Path("data/indian_noise")):
        self.noise_dir = noise_dir
        self.manifest_path = noise_dir / "manifest.json"
        self.categories: dict[str, list[np.ndarray]] = {}

        if self.manifest_path.exists():
            try:
                with open(self.manifest_path, "r", encoding="utf-8") as f:
                    entries = json.load(f)
                for e in entries:
                    cat = e.get("noise_type") or e.get("category", "general")
                    safe_cat = e.get("safe_category", "")
                    wav_p = Path(e.get("wav_path", ""))
                    if wav_p.exists():
                        audio, sr = sf.read(wav_p)
                        if audio.ndim > 1:
                            audio = audio.mean(axis=1)
                        arr = audio.astype(np.float32)
                        self.categories.setdefault(cat, []).append(arr)
                        if safe_cat and safe_cat != cat:
                            self.categories.setdefault(safe_cat, []).append(arr)
                logger.info(
                    "RealIndianNoiseBank loaded %d unique noise categories across all native dataset classes.",
                    len(self.categories),
                )
            except Exception as ex:
                logger.warning("Could not load RealIndianNoiseBank: %s", ex)

    @property
    def is_available(self) -> bool:
        return len(self.categories) > 0

    def get_slice(self, category: str | None, duration_sec: float, fs: int = 8000) -> np.ndarray:
        """Extract a random slice from specified category or random available category."""
        target_len = int(duration_sec * fs)
        if not self.is_available:
            return generate_telephony_traffic_noise(duration_sec, fs=fs)

        if category and category in self.categories and len(self.categories[category]) > 0:
            pool = self.categories[category]
        else:
            # Pick from any category
            pool = random.choice(list(self.categories.values()))

        clip = random.choice(pool)
        if len(clip) >= target_len:
            max_start = len(clip) - target_len
            start = random.randint(0, max_start)
            return clip[start : start + target_len]
        else:
            # Tile clip if shorter
            reps = int(np.ceil(target_len / len(clip)))
            tiled = np.tile(clip, reps)
            return tiled[:target_len]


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
    Prefers real acoustic recordings from ajajali09/indian-noise-dataset when available.
    """
    wav_dir = output_dir / "wav"
    labels_dir = output_dir / "labels"
    augmented_manifest = []

    noise_bank = RealIndianNoiseBank(output_dir / "indian_noise")
    if noise_bank.is_available:
        logger.info("Using real Indian noise dataset for augmentation and barge-in clips.")
    else:
        logger.info("Real noise dataset not found; falling back to synthetic noise generators.")

    with open(manifest_path, "r", encoding="utf-8") as f:
        clips = [json.loads(line) for line in f]

    random.seed(42)
    np.random.seed(42)

    logger.info("Applying noise overlays to %d speech clips...", len(clips))

    ambient_categories = ["traffic_rickshaws", "street_crowd", "office_cafe"]

    for clip in clips:
        wav_path = Path(clip["wav_path"])
        label_path = Path(clip["label_path"])

        if not wav_path.exists() or not label_path.exists():
            continue

        audio, sr = sf.read(wav_path)
        duration_s = len(audio) / sr

        # 1. Overlay ambient background noise at SNR 10-18 dB
        if noise_bank.is_available:
            cat = random.choice(ambient_categories)
            bg_noise = noise_bank.get_slice(cat, duration_s, fs=sr)
        else:
            bg_noise = generate_telephony_traffic_noise(duration_s, fs=sr)

        snr = random.uniform(10.0, 18.0)
        mixed = overlay_noise(audio, bg_noise, snr_db=snr)

        # 2. In 40% of clips, inject a transient horn/bell burst
        # If two-clause, inject specifically inside the thinking pause!
        if clip.get("type") == "two_clause" and random.random() < 0.45:
            frames_a = clip.get("frames_a", 0)
            frames_pause = clip.get("frames_pause", 0)
            if frames_pause > 15:
                pause_sample_start = int((frames_a + 8) * 160)
                transient_dur = 0.35
                if noise_bank.is_available:
                    transient_cat = random.choice(["traffic_rickshaws", "temple_bells"])
                    transient_burst = noise_bank.get_slice(transient_cat, transient_dur, fs=sr)
                else:
                    transient_burst = generate_horn_transient(duration_sec=transient_dur, fs=sr)

                burst_len = min(len(transient_burst), len(mixed) - pause_sample_start)
                if burst_len > 0:
                    mixed[pause_sample_start : pause_sample_start + burst_len] += transient_burst[:burst_len] * 0.45
                    # NOTE: Label stays 2 (THINKING_PAUSE) because speech follows!

        # Save back augmented audio
        pcm_16 = (np.clip(mixed, -1.0, 1.0) * 32767).astype(np.int16)
        sf.write(wav_path, pcm_16, sr, subtype="PCM_16")
        augmented_manifest.append(clip)

    # 3. Create standalone NON_SPEECH clips using real Indian noise categories
    # Labeled as 1 (NON_SPEECH) for agent speaking / false barge-in testing
    logger.info("Generating %d standalone NON_SPEECH clips for false barge-in testing...", num_agent_speaking_clips)
    non_speech_cats = ["railways", "hospital", "traffic_rickshaws", "temple_bells", "office_cafe", "street_crowd"]

    for i in range(num_agent_speaking_clips):
        clip_id = f"non_speech_{i:04d}"
        duration_s = round(random.uniform(2.5, 4.0), 2)
        total_samples = int(duration_s * 8000)
        total_frames = int(np.ceil(total_samples / 160))

        if noise_bank.is_available:
            cat = non_speech_cats[i % len(non_speech_cats)]
            bg = noise_bank.get_slice(cat, duration_s, fs=8000)
        else:
            bg = generate_telephony_traffic_noise(duration_s, fs=8000) * 0.05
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
