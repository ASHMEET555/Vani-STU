"""Acoustic feature extraction at 8 kHz (50 Hz frame rate): 40 log-mel, log-F0 (YIN), voiced flag, log-RMS -> 43 dims."""

from pathlib import Path
from typing import Optional, Tuple
import librosa
import numpy as np
import torch

SAMPLE_RATE = 8000
FRAME_RATE_HZ = 50
HOP_LENGTH = int(SAMPLE_RATE / FRAME_RATE_HZ)  # 160 samples = 20 ms
WIN_LENGTH = int(SAMPLE_RATE * 0.040)  # 320 samples = 40 ms
N_FFT = 512
N_MELS = 40
FMIN = 70.0
FMAX = 400.0
TOTAL_FEATURES = 43  # 40 mel + 1 log-F0 + 1 voiced + 1 log-RMS


class FeatureExtractor:
    """Extracts 43-dimensional acoustic features at 50 Hz frame rate for 8 kHz telephony audio."""

    def __init__(
        self,
        sample_rate: int = SAMPLE_RATE,
        hop_length: int = HOP_LENGTH,
        win_length: int = WIN_LENGTH,
        n_fft: int = N_FFT,
        n_mels: int = N_MELS,
        fmin: float = FMIN,
        fmax: float = FMAX,
        norm_stats_path: Optional[Path | str] = None,
    ):
        self.sample_rate = sample_rate
        self.hop_length = hop_length
        self.win_length = win_length
        self.n_fft = n_fft
        self.n_mels = n_mels
        self.fmin = fmin
        self.fmax = fmax

        self.mean: Optional[torch.Tensor] = None
        self.std: Optional[torch.Tensor] = None

        if norm_stats_path and Path(norm_stats_path).exists():
            self.load_norm_stats(norm_stats_path)

    def extract_features(self, audio: np.ndarray) -> np.ndarray:
        """
        Extract 43-dimensional features for audio array.
        Audio must be float32 in [-1.0, 1.0] at 8 kHz.
        Returns array of shape (T, 43).
        """
        if audio.ndim > 1:
            audio = audio.mean(axis=1)

        # Pad audio slightly so STFT and YIN produce matching frame counts
        pad_len = self.n_fft // 2
        padded_audio = np.pad(audio, (pad_len, pad_len), mode="reflect")

        # 1. 40 Log-mel spectrogram
        mel_spec = librosa.feature.melspectrogram(
            y=audio,
            sr=self.sample_rate,
            n_fft=self.n_fft,
            hop_length=self.hop_length,
            win_length=self.win_length,
            n_mels=self.n_mels,
            fmin=0.0,
            fmax=4000.0,
            power=2.0,
        )
        log_mel = np.log(np.maximum(mel_spec, 1e-6)).T  # (T, 40)
        n_frames = log_mel.shape[0]

        # 2. Log-F0 and Voiced Flag via YIN
        # librosa.yin returns F0 estimates per frame
        try:
            f0 = librosa.yin(
                audio,
                fmin=self.fmin,
                fmax=self.fmax,
                sr=self.sample_rate,
                frame_length=self.win_length,
                hop_length=self.hop_length,
            )
        except Exception:
            f0 = np.full(n_frames, self.fmin)

        # Align length if minor off-by-one occurs
        if len(f0) < n_frames:
            f0 = np.pad(f0, (0, n_frames - len(f0)), mode="edge")
        elif len(f0) > n_frames:
            f0 = f0[:n_frames]

        # Voiced flag: YIN threshold detection
        # Unvoiced frames in librosa.yin typically sit near bounds or have high error
        voiced_mask = (f0 > (self.fmin + 1.0)) & (f0 < (self.fmax - 1.0))
        voiced_flag = voiced_mask.astype(np.float32)

        # Log-F0: zero-out unvoiced frames, mean-normalize over voiced segments
        log_f0 = np.zeros_like(f0, dtype=np.float32)
        if np.any(voiced_mask):
            voiced_log = np.log(np.maximum(f0[voiced_mask], 1e-3))
            mean_voiced = np.mean(voiced_log)
            log_f0[voiced_mask] = voiced_log - mean_voiced

        # 3. Log-RMS energy
        rms = librosa.feature.rms(
            y=audio,
            frame_length=self.win_length,
            hop_length=self.hop_length,
        )[0]
        if len(rms) < n_frames:
            rms = np.pad(rms, (0, n_frames - len(rms)), mode="edge")
        elif len(rms) > n_frames:
            rms = rms[:n_frames]
        log_rms = np.log(np.maximum(rms, 1e-6))

        # Concatenate: (T, 40) + (T, 1) + (T, 1) + (T, 1) = (T, 43)
        features = np.column_stack([log_mel, log_f0, voiced_flag, log_rms]).astype(np.float32)
        return features

    def normalize(self, features: torch.Tensor | np.ndarray) -> torch.Tensor:
        """Apply z-score normalization using fitted train statistics."""
        if isinstance(features, np.ndarray):
            tensor = torch.from_numpy(features).float()
        else:
            tensor = features.float()

        if self.mean is not None and self.std is not None:
            normed = (tensor - self.mean) / torch.clamp(self.std, min=1e-5)
            return normed
        return tensor

    def load_norm_stats(self, path: Path | str):
        """Load normalization mean and std from disk."""
        stats = torch.load(path, map_location="cpu")
        self.mean = stats["mean"]
        self.std = stats["std"]

    def save_norm_stats(self, path: Path | str, mean: torch.Tensor, std: torch.Tensor):
        """Save fitted normalization mean and std to disk."""
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        torch.save({"mean": mean, "std": std}, path)
        self.mean = mean
        self.std = std
