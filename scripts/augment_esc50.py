"""Select ESC-50 barge-in negatives and augment train and val splits.

STEP 1: Select negatives (car_horn, siren, dog, engine, train, crying_baby),
        resample to 8 kHz mono, peak-normalize, and save to data/external/esc50_8k/.
STEP 2: Overlay negatives onto train and val splits at SNR 5-15 dB, random start time.
        Keep frame labels unchanged (no relabeling to NON_SPEECH).
        Save to data/wav_aug/ and data/labels_aug/ with _esc50 suffix.
        Create data/splits_aug.json and data/augmented_manifest_aug.jsonl.
STEP 3: Test split guard (no test clip derivation, byte-identical test entries).
"""

import csv
import json
import logging
from pathlib import Path
import random
import librosa
import numpy as np
import soundfile as sf

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger(__name__)

ESC50_AUDIO_DIR = Path("data/external/esc50/audio")
ESC50_CSV_PATH = Path("data/external/esc50/meta/esc50.csv")
ESC50_8K_DIR = Path("data/external/esc50_8k")

WAV_DIR = Path("data/wav")
LABELS_DIR = Path("data/labels")
WAV_AUG_DIR = Path("data/wav_aug")
LABELS_AUG_DIR = Path("data/labels_aug")

SPLITS_PATH = Path("data/splits.json")
SPLITS_AUG_PATH = Path("data/splits_aug.json")
MANIFEST_PATH = Path("data/augmented_manifest.jsonl")
MANIFEST_AUG_PATH = Path("data/augmented_manifest_aug.jsonl")

TARGET_CATEGORIES = {"car_horn", "siren", "dog", "engine", "train", "crying_baby"}
TARGET_SAMPLE_RATE = 8000
SEED = 42


def step1_select_negatives() -> list[Path]:
    """Select ESC-50 negatives, resample to 8kHz mono, peak normalize, and save."""
    logger.info("=== STEP 1: Select ESC-50 Negatives ===")
    if not ESC50_CSV_PATH.exists():
        raise FileNotFoundError(f"Missing {ESC50_CSV_PATH}")
    if not ESC50_AUDIO_DIR.exists():
        raise FileNotFoundError(f"Missing {ESC50_AUDIO_DIR}")

    ESC50_8K_DIR.mkdir(parents=True, exist_ok=True)

    kept_rows = []
    with open(ESC50_CSV_PATH, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row["category"] in TARGET_CATEGORIES:
                kept_rows.append(row)

    category_counts = {cat: 0 for cat in sorted(TARGET_CATEGORIES)}
    saved_files = []

    for row in kept_rows:
        filename = row["filename"]
        cat = row["category"]
        src_wav = ESC50_AUDIO_DIR / filename
        dst_wav = ESC50_8K_DIR / filename

        if not src_wav.exists():
            raise FileNotFoundError(f"Missing ESC-50 audio file: {src_wav}")

        audio, orig_sr = sf.read(src_wav)
        # Convert to mono if needed
        if audio.ndim > 1:
            audio = audio.mean(axis=1)

        # Resample to 8 kHz using librosa (same as telephony/synthesize)
        if orig_sr != TARGET_SAMPLE_RATE:
            audio = librosa.resample(audio.astype(np.float32), orig_sr=orig_sr, target_sr=TARGET_SAMPLE_RATE)
        else:
            audio = audio.astype(np.float32)

        # Peak normalisation to [-1.0, 1.0] (same as synthetic clips in telephony)
        max_val = np.max(np.abs(audio))
        if max_val > 0:
            audio = audio / max_val

        # Save as 16-bit PCM WAV at 8 kHz
        pcm_16 = (np.clip(audio, -1.0, 1.0) * 32767).astype(np.int16)
        sf.write(dst_wav, pcm_16, TARGET_SAMPLE_RATE, subtype="PCM_16")

        category_counts[cat] += 1
        saved_files.append(dst_wav)

    logger.info("ESC-50 negatives count per category:")
    for cat, count in sorted(category_counts.items()):
        logger.info(f"  {cat}: {count}")
    logger.info(f"Total resampled negatives saved to {ESC50_8K_DIR}: {len(saved_files)}")
    return sorted(saved_files)


def overlay_noise_snr(signal: np.ndarray, noise: np.ndarray, snr_db: float, start_sample: int) -> np.ndarray:
    """Overlay noise at a given start_sample with overall SNR_db."""
    sig_power = np.mean(signal**2) + 1e-9
    noise_power = np.mean(noise**2) + 1e-9
    target_noise_power = sig_power / (10.0 ** (snr_db / 10.0))
    scale = np.sqrt(target_noise_power / noise_power)

    mixed = signal.copy()
    avail = len(mixed) - start_sample
    chunk_len = min(len(noise), avail)
    mixed[start_sample : start_sample + chunk_len] += noise[:chunk_len] * scale
    return np.clip(mixed, -1.0, 1.0).astype(np.float32)


def step2_overlay_and_save(negative_files: list[Path]):
    """Overlay onto train and val clips only, saving augmented files."""
    logger.info("\n=== STEP 2: Overlay onto Train and Val Clips ===")
    WAV_AUG_DIR.mkdir(parents=True, exist_ok=True)
    LABELS_AUG_DIR.mkdir(parents=True, exist_ok=True)

    splits = json.loads(SPLITS_PATH.read_text(encoding="utf-8"))
    manifest = [json.loads(line) for line in MANIFEST_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    manifest_by_id = {c["id"]: c for c in manifest}

    rng = random.Random(SEED)
    aug_manifest_entries = list(manifest)  # start with originals

    splits_aug = json.loads(SPLITS_PATH.read_text(encoding="utf-8"))
    train_aug_ids = []
    val_aug_ids = []

    for split_name in ("train", "val"):
        clip_ids = splits[split_name]
        logger.info(f"Augmenting {len(clip_ids)} clips in split: {split_name}")
        for cid in clip_ids:
            orig_meta = manifest_by_id[cid]
            src_wav_path = Path(orig_meta["wav_path"])
            src_lab_path = Path(orig_meta["label_path"])

            signal, sr = sf.read(src_wav_path)
            orig_labels = np.load(src_lab_path)

            # Pick random negative (seeded with 42)
            neg_path = rng.choice(negative_files)
            noise, _ = sf.read(neg_path)

            # Draw SNR uniformly from 5-15 dB
            snr_db = rng.uniform(5.0, 15.0)

            # Pick random start time inside the clip
            sig_len = len(signal)
            max_start = max(0, sig_len - 800)  # at least 100 ms of overlay
            start_sample = rng.randint(0, max_start) if max_start > 0 else 0

            # Mix audio
            mixed_audio = overlay_noise_snr(signal, noise, snr_db, start_sample)

            aug_cid = f"{cid}_esc50"
            dst_wav_path = WAV_AUG_DIR / f"{aug_cid}.wav"
            dst_lab_path = LABELS_AUG_DIR / f"{aug_cid}.npy"

            # Save 16-bit PCM WAV
            pcm_16 = (np.clip(mixed_audio, -1.0, 1.0) * 32767).astype(np.int16)
            sf.write(dst_wav_path, pcm_16, sr, subtype="PCM_16")

            # Label rule: overlay does not change the existing frame labels.
            # A frame keeps its label of SPEECH, THINKING_PAUSE, END, or NON_SPEECH as it already was.
            # Only frames that were already NON_SPEECH, such as the agent-speaking and silent segments,
            # stay NON_SPEECH. Do not relabel any frame as NON_SPEECH because of the overlay.
            # Overlays placed inside pauses are allowed; they keep the pause label.
            aug_labels = orig_labels.copy()
            np.save(dst_lab_path, aug_labels)

            # Add to augmented manifest
            aug_meta = dict(orig_meta)
            aug_meta["id"] = aug_cid
            aug_meta["wav_path"] = str(dst_wav_path.as_posix())
            aug_meta["label_path"] = str(dst_lab_path.as_posix())
            aug_meta["augmented_from"] = cid
            aug_meta["overlay_esc50"] = neg_path.name
            aug_meta["snr_db"] = snr_db
            aug_meta["overlay_start_s"] = start_sample / sr
            aug_manifest_entries.append(aug_meta)

            if split_name == "train":
                train_aug_ids.append(aug_cid)
            else:
                val_aug_ids.append(aug_cid)

    splits_aug["train"] = sorted(splits["train"] + train_aug_ids)
    splits_aug["val"] = sorted(splits["val"] + val_aug_ids)
    splits_aug["test"] = list(splits["test"])  # copied unchanged

    if "counts" in splits_aug:
        splits_aug["counts"]["train"]["clips"] = len(splits_aug["train"])
        splits_aug["counts"]["val"]["clips"] = len(splits_aug["val"])
        splits_aug["counts"]["test"]["clips"] = len(splits_aug["test"])

    SPLITS_AUG_PATH.write_text(json.dumps(splits_aug, indent=2), encoding="utf-8")
    logger.info(f"Wrote {SPLITS_AUG_PATH}")

    with open(MANIFEST_AUG_PATH, "w", encoding="utf-8") as f:
        for entry in aug_manifest_entries:
            f.write(json.dumps(entry) + "\n")
    logger.info(f"Wrote {MANIFEST_AUG_PATH} ({len(aug_manifest_entries)} entries)")


def step3_test_split_guard():
    """Verify test split guard assertions."""
    logger.info("\n=== STEP 3: Test Split Guard ===")
    splits_orig = json.loads(SPLITS_PATH.read_text(encoding="utf-8"))
    splits_aug = json.loads(SPLITS_AUG_PATH.read_text(encoding="utf-8"))

    # 1. Test entries in splits_aug.json are byte-identical to splits.json
    orig_test_bytes = json.dumps(splits_orig["test"]).encode("utf-8")
    aug_test_bytes = json.dumps(splits_aug["test"]).encode("utf-8")
    assert orig_test_bytes == aug_test_bytes, "FAIL: Test entries in splits_aug.json are not byte-identical to splits.json!"
    assert splits_orig["test"] == splits_aug["test"], "FAIL: Test entries content mismatch!"
    logger.info("Guard PASS: test entries in splits_aug.json are byte-identical to splits.json.")

    # 2. Check that no augmented file derives from a test clip
    test_set = set(splits_orig["test"])
    aug_train_val = [cid for cid in splits_aug["train"] if cid.endswith("_esc50")] + [
        cid for cid in splits_aug["val"] if cid.endswith("_esc50")
    ]
    for cid in aug_train_val:
        base_id = cid[:-6]  # strip '_esc50'
        assert base_id not in test_set, f"FAIL: Augmented clip {cid} derives from test clip {base_id}!"
        assert not any(t == base_id for t in test_set), f"FAIL: Contamination from test clip in {cid}!"
    logger.info("Guard PASS: no augmented file derives from any test clip.")

    # 3. Print counts before and after augmentation
    logger.info("\nDataset item counts:")
    logger.info(f"  Train: before={len(splits_orig['train'])}, after={len(splits_aug['train'])}")
    logger.info(f"  Val:   before={len(splits_orig['val'])}, after={len(splits_aug['val'])}")
    logger.info(f"  Test:  before={len(splits_orig['test'])}, after={len(splits_aug['test'])}")


def main():
    negatives = step1_select_negatives()
    step2_overlay_and_save(negatives)
    step3_test_split_guard()


if __name__ == "__main__":
    main()
