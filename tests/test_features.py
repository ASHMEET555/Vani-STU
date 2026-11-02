"""Unit tests for telephony simulation and 43-dim acoustic feature extractor."""

import numpy as np
import pytest
import torch
from src.audio.features import TOTAL_FEATURES, FeatureExtractor
from src.audio.telephony import mulaw_encode_decode, simulate_telephony


def test_telephony_simulation():
    # 1 second of 440 Hz sine wave at 8 kHz
    t = np.linspace(0, 1.0, 8000, endpoint=False)
    sine = np.sin(2 * np.pi * 440.0 * t).astype(np.float32)

    processed = simulate_telephony(sine, orig_sr=8000, target_sr=8000)
    assert len(processed) == 8000
    assert np.max(np.abs(processed)) <= 1.0
    assert processed.dtype == np.float32


def test_mulaw_roundtrip():
    audio = np.linspace(-1.0, 1.0, 1000, dtype=np.float32)
    decoded = mulaw_encode_decode(audio)
    # Distortion error within 8-bit logarithmic quantization limits (~0.08 max, <0.02 mean)
    assert np.all(np.abs(audio - decoded) < 0.08)
    assert np.mean(np.abs(audio - decoded)) < 0.02


def test_feature_extractor_shape():
    extractor = FeatureExtractor(sample_rate=8000)
    # 2 seconds of synthetic audio
    audio = np.random.randn(16000).astype(np.float32) * 0.2

    feats = extractor.extract_features(audio)
    assert feats.ndim == 2
    assert feats.shape[1] == TOTAL_FEATURES  # 43 dimensions
    assert feats.shape[0] > 0
    # At 50 Hz, 2 seconds is roughly ~100 frames
    assert 95 <= feats.shape[0] <= 105
