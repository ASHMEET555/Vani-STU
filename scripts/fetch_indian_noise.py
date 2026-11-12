"""Fetch a balanced subset of real Indian background noises from
Hugging Face dataset `ajajali09/indian-noise-dataset` across ALL 27 native categories.

Extracts 3 clips for every single category defined in the dataset:
 1. A Traffic noise
 2. Busy Traffic Sound Effects
 3. Café noise Moody Latin Background Music
 4. Classroom Noise
 5. complete traffic jam
 6. Condition of a Government Hospital in India
 7. Delhi Markets Temple Bells Rickshaws
 8. Engine Simulator
 9. Hindu devotees ringing temple bells in Nainital
10. INDIAN LAUGHING CROWD Street Restaurant
11. Indian Railways
12. India Street Scen Traffic Noise People Talking
13. Modified Car Sounds
14. Night Traffic on Indian city road.
15. Office Sound
16. People Talking
17. Powerful Temple Bell Shank Naad Sound
18. PUBLIC PLACE INDIAN CROWD
19. Relaxing Night Train Sound
20. Sights Sounds of India
21. Temple Crowd Sound
22. Traffic Noise
23. overlaped Café noise Moody Latin Background Music Classroom Noise
24. overlaped Delhi Markets Temple Bells Rickshaws India Street Scen Traffic Noise People Talking
25. overlaped Indian Railways People Talking
26. overlaped Indian Railways Traffic Noise
27. overlaped Traffic Noise People Talking

Converts each audio clip to 8 kHz mono 16-bit PCM standard telephony audio.
"""

import io
import json
import logging
from pathlib import Path
import random
import re
import tarfile
from huggingface_hub import hf_hub_download
import librosa
import numpy as np
import pandas as pd
import soundfile as sf
import sys

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.audio.telephony import simulate_telephony

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

REPO_ID = "ajajali09/indian-noise-dataset"
CLIPS_PER_CATEGORY = 3


def sanitize_filename(name: str) -> str:
    """Sanitize category string to safe folder/file name."""
    clean = re.sub(r"[^\w\s-]", "", name).strip()
    return re.sub(r"[-\s]+", "_", clean).lower()


def fetch_all_27_categories(
    output_dir: Path = Path("data/indian_noise"),
    clips_per_cat: int = CLIPS_PER_CATEGORY,
):
    output_dir.mkdir(parents=True, exist_ok=True)
    wav_dir = output_dir / "wav"
    wav_dir.mkdir(parents=True, exist_ok=True)

    logger.info("Loading metadata.csv from %s...", REPO_ID)
    meta_path = hf_hub_download(repo_id=REPO_ID, filename="metadata.csv", repo_type="dataset")
    df = pd.read_csv(meta_path)
    df["shard"] = df["id"] // 1000

    categories = sorted(df["noise_type"].unique().tolist())
    logger.info("Found %d native noise categories in dataset.", len(categories))

    # Priority shard selection to maximize already cached shards
    preferred_shards = {0, 1, 2, 7, 11, 15, 21, 23, 33, 36, 37, 72, 75, 78, 45, 84, 89, 95}

    random.seed(42)
    selected_clips = []

    for cat in categories:
        cat_df = df[df["noise_type"] == cat]
        # Prefer duration >= 2000 ms
        valid = cat_df[cat_df["duration_ms"] >= 2000]
        if len(valid) < clips_per_cat:
            valid = cat_df

        # Filter for rows in preferred shards if possible
        in_pref = valid[valid["shard"].isin(preferred_shards)]
        if len(in_pref) >= clips_per_cat:
            candidates = in_pref
        else:
            candidates = valid

        sampled_rows = candidates.sample(n=min(clips_per_cat, len(candidates)), random_state=42)
        for _, row in sampled_rows.iterrows():
            item = row.to_dict()
            item["category"] = cat
            item["safe_category"] = sanitize_filename(cat)
            selected_clips.append(item)

    logger.info("Selected %d clips across all %d categories.", len(selected_clips), len(categories))

    # Group required clips by tar shard
    shards_needed = {}
    for r in selected_clips:
        s_idx = int(r["shard"])
        shards_needed.setdefault(s_idx, []).append(r)

    logger.info("Extracting from %d tar shards: %s", len(shards_needed), sorted(shards_needed.keys()))

    manifest = []
    clip_counter = 0

    for shard_idx, items in sorted(shards_needed.items()):
        tar_filename = f"train/{shard_idx:05d}.tar"
        logger.info("Processing shard %s (%d clips)...", tar_filename, len(items))
        tar_path = hf_hub_download(repo_id=REPO_ID, filename=tar_filename, repo_type="dataset")

        with tarfile.open(tar_path) as tf:
            for item in items:
                raw_id = int(item["id"])
                wav_name = f"{raw_id:09d}.wav"
                try:
                    f = tf.extractfile(wav_name)
                    if f is None:
                        logger.warning("Could not find %s in %s", wav_name, tar_filename)
                        continue
                    audio_bytes = f.read()
                    audio_data, orig_sr = sf.read(io.BytesIO(audio_bytes))
                    if audio_data.ndim > 1:
                        audio_data = audio_data.mean(axis=1)

                    # Resample to 8000 Hz telephony standard
                    if orig_sr != 8000:
                        audio_8k = librosa.resample(audio_data.astype(np.float32), orig_sr=orig_sr, target_sr=8000)
                    else:
                        audio_8k = audio_data.astype(np.float32)

                    # Apply standard telephony simulation (bandpass 300-3400 Hz)
                    audio_telephony = simulate_telephony(audio_8k, orig_sr=8000, target_sr=8000)

                    clip_id = f"noise_{item['safe_category']}_{clip_counter:03d}"
                    out_wav_path = wav_dir / f"{clip_id}.wav"

                    # Save 16-bit PCM WAV
                    pcm_16 = (np.clip(audio_telephony, -1.0, 1.0) * 32767).astype(np.int16)
                    sf.write(out_wav_path, pcm_16, 8000, subtype="PCM_16")

                    manifest.append({
                        "id": clip_id,
                        "noise_type": item["category"],
                        "safe_category": item["safe_category"],
                        "original_id": item["id"],
                        "shard": shard_idx,
                        "duration_sec": round(len(audio_telephony) / 8000.0, 3),
                        "wav_path": str(out_wav_path.as_posix()),
                        "source": REPO_ID,
                    })
                    clip_counter += 1

                except Exception as e:
                    logger.error("Failed processing %s: %s", wav_name, e)

    manifest_file = output_dir / "manifest.json"
    with open(manifest_file, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    cat_counts = pd.Series([m["noise_type"] for m in manifest]).value_counts()
    logger.info("Successfully fetched %d noise clips covering %d categories:", len(manifest), len(cat_counts))
    for c, cnt in cat_counts.items():
        logger.info("  - %s: %d clips", c, cnt)

    return manifest


if __name__ == "__main__":
    fetch_all_27_categories()
