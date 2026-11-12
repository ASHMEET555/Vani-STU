"""PyTorch Dataset for VaniSTU 150-frame sliding window training."""

import json
import logging
from pathlib import Path
from typing import List, Optional, Tuple
import numpy as np
import soundfile as sf
import torch
from torch.utils.data import Dataset
from src.audio.features import FeatureExtractor, compute_feat_stats

logger = logging.getLogger(__name__)

WINDOW_SIZE = 150  # 3.0 seconds at 50 Hz
TARGET_FRAMES = 10  # loss evaluated on last 10 frames
STRIDE = 5  # sliding window stride across frames


class VaniSTUDataset(Dataset):
    """
    Sliding window acoustic dataset for VaniSTU.
    Yields:
      - window: torch.Tensor of shape (150, 43)
      - target: torch.Tensor of shape (10,) representing the last 10 frame labels.
    """

    def __init__(
        self,
        samples: List[Tuple[np.ndarray, np.ndarray]],  # list of (features, labels)
        extractor: Optional[FeatureExtractor] = None,
        window_size: int = WINDOW_SIZE,
        target_frames: int = TARGET_FRAMES,
        stride: int = STRIDE,
    ):
        self.extractor = extractor
        self.window_size = window_size
        self.target_frames = target_frames

        # Generate sliding window indices
        self.windows = []
        for feat, lab in samples:
            T = feat.shape[0]
            if T < window_size:
                # Pad if clip is slightly shorter than 150 frames
                pad_len = window_size - T
                feat = np.pad(feat, ((0, pad_len), (0, 0)), mode="edge")
                # For labels, pad with the last label
                lab = np.pad(lab, (0, pad_len), mode="edge")
                T = window_size

            for start in range(0, T - window_size + 1, stride):
                end = start + window_size
                win_feat = feat[start:end]
                win_lab = lab[end - target_frames : end]  # last 10 frames
                self.windows.append((win_feat, win_lab))

    def __len__(self) -> int:
        return len(self.windows)

    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, torch.Tensor]:
        feat_np, lab_np = self.windows[idx]
        if self.extractor:
            feat_tensor = self.extractor.normalize(feat_np)
        else:
            feat_tensor = torch.from_numpy(feat_np).float()
        lab_tensor = torch.from_numpy(lab_np).long()
        return feat_tensor, lab_tensor


def prepare_datasets(
    manifest_path: Path = Path("data/augmented_manifest.jsonl"),
    norm_stats_path: Path = Path("data/norm_stats.pt"),
    splits_path: Path = Path("data/splits.json"),
    feat_stats_path: Path = Path("data/feat_stats.json"),
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
) -> Tuple[VaniSTUDataset, VaniSTUDataset, VaniSTUDataset, FeatureExtractor, torch.Tensor]:
    """
    Load clips, extract 43-dim features, compute train normalization statistics,
    and create train / val / test VaniSTUDataset splits.

    Splits come from data/splits.json (sentence- and voice-disjoint, see
    src/data/splits.py) when present. Fixed log-F0 statistics are computed on
    the training split only and saved to data/feat_stats.json, then loaded by
    the FeatureExtractor so train and inference use identical statistics.
    """
    splits_path = Path(splits_path)
    if splits_path.name == "splits_aug.json" and Path("data/augmented_manifest_aug.jsonl").exists() and manifest_path == Path("data/augmented_manifest.jsonl"):
        manifest_path = Path("data/augmented_manifest_aug.jsonl")

    with open(manifest_path, "r", encoding="utf-8") as f:
        clips = [json.loads(line) for line in f]
    by_id = {c["id"]: c for c in clips}

    if splits_path.exists():
        splits = json.loads(splits_path.read_text(encoding="utf-8"))
        split_ids = {name: [cid for cid in splits[name] if cid in by_id] for name in ("train", "val", "test")}
    else:
        import random

        ids = list(by_id)
        random.seed(42)
        random.shuffle(ids)
        n_train = int(len(ids) * train_ratio)
        n_val = int(len(ids) * val_ratio)
        split_ids = {
            "train": ids[:n_train],
            "val": ids[n_train : n_train + n_val],
            "test": ids[n_train + n_val :],
        }

    def load_audio(cid):
        c = by_id[cid]
        wav_path, lab_path = Path(c["wav_path"]), Path(c["label_path"])
        if not wav_path.exists() or not lab_path.exists():
            return None
        audio, sr = sf.read(wav_path)
        return audio, np.load(lab_path)

    feat_stats_path = Path(feat_stats_path)
    if feat_stats_path.exists():
        logger.info("Using cached train log-F0 statistics from %s", feat_stats_path)
    else:
        # Fixed log-F0 statistics from training-split audio only.
        train_audios = [loaded[0] for cid in split_ids["train"] if (loaded := load_audio(cid)) is not None]
        stats = compute_feat_stats(train_audios, path=feat_stats_path)
        logger.info("Saved train log-F0 statistics to %s: %s", feat_stats_path, stats)

    extractor = FeatureExtractor(feat_stats_path=feat_stats_path)
    feat_cache_dir = Path("data/features")
    feat_cache_dir.mkdir(parents=True, exist_ok=True)

    split_data = {}
    for name, ids in split_ids.items():
        items = []
        for cid in ids:
            loaded = load_audio(cid)
            if loaded is None:
                continue
            audio, labels = loaded
            cache_file = feat_cache_dir / f"{cid}.npy"
            if cache_file.exists():
                feat = np.load(cache_file)
            else:
                feat = extractor.extract_features(audio)
                np.save(cache_file, feat)

            min_len = min(feat.shape[0], labels.shape[0])
            items.append((feat[:min_len], labels[:min_len], cid))
        split_data[name] = items

    train_data = split_data["train"]
    val_data = split_data["val"]
    test_data = split_data["test"]

    # Compute normalization statistics across train set only
    all_train_feats = np.concatenate([item[0] for item in train_data], axis=0)
    mean = torch.from_numpy(np.mean(all_train_feats, axis=0)).float()
    std = torch.from_numpy(np.std(all_train_feats, axis=0)).float()
    extractor.save_norm_stats(norm_stats_path, mean, std)
    logger.info("Saved train normalisation statistics to %s", norm_stats_path)

    # Compute class weights for weighted CrossEntropyLoss
    all_train_labels = np.concatenate([item[1] for item in train_data], axis=0)
    class_counts = np.bincount(all_train_labels, minlength=4)
    total_samples = len(all_train_labels)
    # Inverse frequency weighting
    weights = total_samples / (4.0 * np.maximum(class_counts, 1.0))
    class_weights = torch.from_numpy(weights).float()

    logger.info("Class distribution in training set:")
    class_names = ["0: SPEECH", "1: NON_SPEECH", "2: THINKING_PAUSE", "3: END_OF_TURN"]
    for i, name in enumerate(class_names):
        logger.info("  %s: %d frames (weight: %.3f)", name, class_counts[i], class_weights[i].item())

    # Create PyTorch datasets
    train_dataset = VaniSTUDataset([item[:2] for item in train_data], extractor=extractor)
    val_dataset = VaniSTUDataset([item[:2] for item in val_data], extractor=extractor)
    test_dataset = VaniSTUDataset([item[:2] for item in test_data], extractor=extractor)

    logger.info(
        "Dataset window counts -> Train: %d, Val: %d, Test: %d (Window: %d, Stride: %d)",
        len(train_dataset),
        len(val_dataset),
        len(test_dataset),
        WINDOW_SIZE,
        STRIDE,
    )

    return train_dataset, val_dataset, test_dataset, extractor, class_weights
