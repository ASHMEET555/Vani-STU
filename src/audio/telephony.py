"""Telephony audio simulation: 8 kHz resampling, 300-3400 Hz bandpass, and µ-law companding."""

import numpy as np
from scipy.signal import butter, sosfilt


def butter_bandpass(lowcut=300.0, highcut=3400.0, fs=8000.0, order=5):
    """Design a Butterworth bandpass filter for telephone frequency range (300-3400 Hz)."""
    nyq = 0.5 * fs
    low = max(0.01, lowcut / nyq)
    high = min(0.99, highcut / nyq)
    sos = butter(order, [low, high], btype="band", output="sos")
    return sos


def apply_bandpass_filter(audio: np.ndarray, fs: float = 8000.0) -> np.ndarray:
    """Filter audio through telephone 300-3400 Hz bandpass."""
    sos = butter_bandpass(300.0, 3400.0, fs=fs, order=4)
    filtered = sosfilt(sos, audio)
    return filtered.astype(np.float32)


def mulaw_encode_decode(audio: np.ndarray, mu: int = 255) -> np.ndarray:
    """
    Simulate ITU-T G.711 standard µ-law telephony quantization distortion.
    Expects float32 audio normalized to [-1.0, 1.0].
    """
    clipped = np.clip(audio, -1.0, 1.0)
    # µ-law compression
    encoded = np.sign(clipped) * np.log1p(mu * np.abs(clipped)) / np.log1p(mu)
    # Quantize to 8-bit integer levels (-128 to 127)
    quantized = np.round(((encoded + 1.0) / 2.0) * 255.0) - 128.0
    quantized = np.clip(quantized, -128.0, 127.0)
    # µ-law expansion
    norm = quantized / 128.0
    decoded = np.sign(norm) * (1.0 / mu) * ((1.0 + mu) ** np.abs(norm) - 1.0)
    return decoded.astype(np.float32)


def simulate_telephony(
    audio: np.ndarray,
    orig_sr: int = 8000,
    target_sr: int = 8000,
    apply_gain_jitter: bool = True,
) -> np.ndarray:
    """
    Full telephony processing pipeline:
    1. Resample to 8 kHz
    2. Bandpass filter 300-3400 Hz
    3. µ-law companding (G.711)
    4. Random gain variation
    """
    import librosa

    # Ensure float32 in [-1.0, 1.0]
    if audio.dtype == np.int16:
        audio_f = audio.astype(np.float32) / 32768.0
    else:
        audio_f = audio.astype(np.float32)
        max_val = np.max(np.abs(audio_f))
        if max_val > 1.0:
            audio_f /= max_val

    # Resample if needed
    if orig_sr != target_sr:
        audio_f = librosa.resample(audio_f, orig_sr=orig_sr, target_sr=target_sr)

    # Apply 300-3400 Hz bandpass
    filtered = apply_bandpass_filter(audio_f, fs=target_sr)

    # Apply G.711 µ-law companding
    degraded = mulaw_encode_decode(filtered)

    # Apply random gain jitter (e.g. ±3 dB = factor 0.7 to 1.4)
    if apply_gain_jitter:
        gain_db = np.random.uniform(-3.0, 3.0)
        gain_linear = 10.0 ** (gain_db / 20.0)
        degraded = np.clip(degraded * gain_linear, -1.0, 1.0)

    return degraded
