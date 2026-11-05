"""Unit tests for frame-level label construction and stitch boundaries."""

import json
from pathlib import Path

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


def test_splits_no_sentence_or_voice_leakage():
    splits_path = Path("data/splits.json")
    manifest_path = Path("data/augmented_manifest.jsonl")
    if not splits_path.exists() or not manifest_path.exists():
        pytest.skip("splits/manifest not generated yet")
    splits = json.loads(splits_path.read_text(encoding="utf-8"))
    clips = {
        c["id"]: c
        for c in (json.loads(l) for l in manifest_path.read_text(encoding="utf-8").splitlines() if l.strip())
    }
    seen_sentences: dict[str, str] = {}
    seen_voices: dict[str, str] = {}
    all_ids = []
    for split in ("train", "val", "test"):
        for cid in splits[split]:
            all_ids.append(cid)
            clip = clips[cid]
            if clip["type"] == "non_speech" or clip.get("voice") in (None, "none"):
                continue  # no sentence, no voice; exempt per splits.py
            sid = clip["id"]  # one synthesized clip per sentence id
            assert seen_sentences.setdefault(sid, split) == split, f"sentence {sid} in multiple splits"
            voice = clip["voice"]
            assert seen_voices.setdefault(voice, split) == split, f"voice {voice} in multiple splits"
    assert len(all_ids) == len(set(all_ids)), "clip id appears in multiple splits"
    assert set(all_ids) == set(clips), "splits do not cover exactly the manifest clips"
