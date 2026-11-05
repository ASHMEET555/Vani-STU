"""Causality tests: perturbing audio after sample k must not change features
whose analysis window ends at or before k."""

import numpy as np

from src.audio.features import (
    HOP_LENGTH,
    LEFT_PAD,
    N_FFT,
    WIN_LENGTH,
    FeatureExtractor,
)

SR = 8000
K = 8000  # perturb everything from sample K onwards


def _pair(seed=0):
    rng = np.random.default_rng(seed)
    t = np.arange(SR * 3) / SR
    audio = (0.3 * np.sin(2 * np.pi * 120 * t) + 0.05 * rng.standard_normal(len(t))).astype(np.float32)
    perturbed = audio.copy()
    perturbed[K:] = (0.3 * np.sin(2 * np.pi * 220 * t[K:]) + 0.5 * rng.standard_normal(len(t) - K)).astype(np.float32)
    return audio, perturbed


def test_mel_causal():
    audio, perturbed = _pair()
    ext = FeatureExtractor(feat_stats_path=None)
    f1 = ext.extract_features(audio)
    f2 = ext.extract_features(perturbed)
    # Last mel frame whose N_FFT window ends at or before K (exclusive end).
    last = (K - (N_FFT - LEFT_PAD)) // HOP_LENGTH
    assert last > 10
    np.testing.assert_allclose(f1[: last + 1, :40], f2[: last + 1, :40], atol=1e-6)
    # Sanity: perturbation actually changes later mel frames.
    assert not np.allclose(f1[last + 5, :40], f2[last + 5, :40], atol=1e-6)


def test_f0_causal():
    audio, perturbed = _pair(seed=1)
    ext = FeatureExtractor(feat_stats_path=None)
    f1 = ext.extract_features(audio)
    f2 = ext.extract_features(perturbed)
    # Last YIN/RMS frame whose WIN_LENGTH window ends at or before K.
    last = (K - (WIN_LENGTH - LEFT_PAD)) // HOP_LENGTH
    assert last > 10
    # Columns 40=log-F0, 41=voiced flag, 42=log-RMS all derive from that window.
    np.testing.assert_allclose(f1[: last + 1, 40:], f2[: last + 1, 40:], atol=1e-6)
