"""Unit tests for frame-level label construction and stitch boundaries."""

import numpy as np
import pytest
from src.data.synthesize import (
    SAMPLES_PER_FRAME,
    TRAILING_SPEECH_PAD_FRAMES,
    build_single_clause_clip,
    build_two_clause_clip,
)


def test_two_clause_label_structure():
    # Simulate Clause A (100 frames = 16000 samples = 2.0 s)
    audio_a = np.ones(100 * SAMPLES_PER_FRAME, dtype=np.float32) * 0.1
    # Clause B (80 frames = 12800 samples = 1.6 s)
    audio_b = np.ones(80 * SAMPLES_PER_FRAME, dtype=np.float32) * 0.1
    pause_s = 0.8  # 40 frames
    final_s = 1.0  # 50 frames

    full_audio, labels, meta = build_two_clause_clip(audio_a, audio_b, pause_s, final_s)

    # 1. Total length sanity
    expected_frames = 100 + 40 + 80 + 50
    assert len(labels) == expected_frames

    # 2. Clause A frames are 0 (SPEECH)
    assert np.all(labels[:100] == 0)

    # 3. First 150ms (8 frames) of pause stay 0 (SPEECH)
    assert np.all(labels[100 : 100 + TRAILING_SPEECH_PAD_FRAMES] == 0)

    # 4. Remaining pause frames are 2 (THINKING_PAUSE)
    assert np.all(labels[100 + TRAILING_SPEECH_PAD_FRAMES : 140] == 2)

    # 5. Clause B frames are 0 (SPEECH)
    assert np.all(labels[140 : 140 + 80] == 0)

    # 6. Final silence starts with 8 frames of 0, followed by 3 (END_OF_TURN)
    assert np.all(labels[220 : 220 + TRAILING_SPEECH_PAD_FRAMES] == 0)
    assert np.all(labels[220 + TRAILING_SPEECH_PAD_FRAMES :] == 3)


def test_single_clause_label_structure():
    audio = np.ones(50 * SAMPLES_PER_FRAME, dtype=np.float32) * 0.1
    final_s = 0.6  # 30 frames

    full_audio, labels, meta = build_single_clause_clip(audio, final_s)
    expected_frames = 50 + 30
    assert len(labels) == expected_frames

    # Speech frames
    assert np.all(labels[:50] == 0)
    # Trailing pad stays 0
    assert np.all(labels[50 : 50 + TRAILING_SPEECH_PAD_FRAMES] == 0)
    # End of turn is 3
    assert np.all(labels[50 + TRAILING_SPEECH_PAD_FRAMES :] == 3)
