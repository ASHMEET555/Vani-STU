"""Test parity between offline STU evaluation and server streaming evaluation."""

import json
from pathlib import Path
import numpy as np
import pytest
import soundfile as sf
import torch

from src.audio.features import FeatureExtractor
from src.model.eval_frames import clip_probs, WINDOW_SIZE
from src.model.stu import VaniSTU
from src.server.stu_runner import STURunner
from src.server.app import CallSession


def test_offline_vs_streaming_parity():
    # Load validation split to get a validation clip
    with open("data/splits.json", "r") as f:
        splits = json.load(f)
    val_cid = splits["val"][0]
    wav_path = f"data/wav/{val_cid}.wav"

    audio, sr = sf.read(wav_path)
    assert sr == 8000

    # 1. Exact offline path from eval_frames.py
    extractor = FeatureExtractor(feat_stats_path="data/feat_stats.json")
    norm = torch.load("data/norm_stats.pt", map_location="cpu", weights_only=False)
    extractor.mean = norm["mean"]
    extractor.std = norm["std"]

    model = VaniSTU()
    state = torch.load("checkpoints/final/v2_seed42.pt", map_location="cpu", weights_only=False)
    model.load_state_dict(state["state_dict"] if "state_dict" in state else state)
    model.eval()

    full_feats = extractor.extract_features(audio)
    offline_probs = clip_probs(model, full_feats, extractor, "cpu")

    # 2. Server path on the same clip
    runner = STURunner()
    server_probs = runner.process_full_clip(audio)

    # Probabilities must match within 1e-4
    assert len(offline_probs) == len(server_probs)
    max_diff = np.max(np.abs(offline_probs - server_probs))
    print(f"Server parity max difference: {max_diff:.8f}")
    assert max_diff < 1e-4
