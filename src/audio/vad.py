"""Silero VAD wrapper for 8 kHz telephony audio (32 ms frame window = 256 samples)."""

import numpy as np
import torch
from silero_vad import load_silero_vad


class SileroVAD:
    """
    Silero VAD wrapper operating at 8 kHz.
    Window size for 8 kHz: 256 samples (32 ms).
    """

    def __init__(self, threshold: float = 0.5, sample_rate: int = 8000):
        if sample_rate not in (8000, 16000):
            raise ValueError("Silero VAD only supports 8000 or 16000 Hz sample rate")
        self.sample_rate = sample_rate
        self.threshold = threshold
        self.window_size_samples = 256 if sample_rate == 8000 else 512
        self.window_size_bytes = self.window_size_samples * 2  # s16le

        self.model = load_silero_vad()
        self.model.eval()
        self.reset()

    def reset(self):
        """Reset internal recurrent states of Silero VAD model."""
        self.model.reset_states()

    def is_speech(self, chunk: np.ndarray | torch.Tensor | bytes) -> tuple[bool, float]:
        """
        Evaluate speech probability for a single 32 ms chunk (256 samples at 8 kHz).
        Returns: (is_speech: bool, prob: float)
        """
        if isinstance(chunk, bytes):
            audio = np.frombuffer(chunk, dtype=np.int16).astype(np.float32) / 32768.0
            tensor = torch.from_numpy(audio)
        elif isinstance(chunk, np.ndarray):
            if chunk.dtype == np.int16:
                tensor = torch.from_numpy(chunk.astype(np.float32) / 32768.0)
            else:
                tensor = torch.from_numpy(chunk.astype(np.float32))
        elif isinstance(chunk, torch.Tensor):
            tensor = chunk.float()
        else:
            raise TypeError(f"Unsupported chunk type: {type(chunk)}")

        if tensor.ndim == 1:
            tensor = tensor.unsqueeze(0)

        # Ensure exact window size (pad or slice if necessary)
        if tensor.shape[-1] < self.window_size_samples:
            pad = torch.zeros(tensor.shape[0], self.window_size_samples - tensor.shape[-1])
            tensor = torch.cat([tensor, pad], dim=-1)
        elif tensor.shape[-1] > self.window_size_samples:
            tensor = tensor[..., : self.window_size_samples]

        with torch.no_grad():
            prob = self.model(tensor, self.sample_rate).item()

        return (prob >= self.threshold, prob)
