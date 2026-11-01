"""Unit test for Silero VAD wrapper at 8 kHz."""

import numpy as np
import pytest
from src.audio.vad import SileroVAD


def test_silero_vad_silence():
    vad = SileroVAD(threshold=0.5, sample_rate=8000)
    # 256 samples of pure silence
    silence = np.zeros(256, dtype=np.int16)
    is_speech, prob = vad.is_speech(silence)
    assert not is_speech
    assert prob < 0.2


def test_silero_vad_bytes_input():
    vad = SileroVAD(threshold=0.5, sample_rate=8000)
    # 512 bytes = 256 samples of s16le
    raw_bytes = bytes(512)
    is_speech, prob = vad.is_speech(raw_bytes)
    assert not is_speech
    assert prob < 0.2
