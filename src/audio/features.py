"""Acoustic feature extraction at 8 kHz (50 Hz frame rate): 40 log-mel, log-F0 (YIN), voiced flag, log-RMS -> 43 dims.

Causal framing: audio is left-padded by ``WIN_LENGTH - HOP_LENGTH`` and every
analyser runs with ``center=False``. Frame ``t`` therefore only uses samples
at or before its frame end ``(t + 1) * HOP_LENGTH`` (mel uses the ``N_FFT``
window, so its last used sample is ``t * HOP_LENGTH + N_FFT - LEFT_PAD``).
No statistic is computed over a whole utterance: log-F0 is normalised with
fixed training-split statistics loaded from ``data/feat_stats.json``.
"""

import json
from pathlib import Path
from typing import Iterable, Optional, Tuple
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
LEFT_PAD = WIN_LENGTH - HOP_LENGTH  # frame t ends at (t+1)*HOP_LENGTH
DEFAULT_FEAT_STATS_PATH = Path("data/feat_stats.json")
# Fallback until compute_feat_stats() has been run on the training split.
DEFAULT_LOG_F0_MEAN = 0.0
DEFAULT_LOG_F0_STD = 1.0


def save_feat_stats(stats: dict, path: Path | str = DEFAULT_FEAT_STATS_PATH) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(stats, indent=2), encoding="utf-8")
    return path


def load_feat_stats(path: Path | str = DEFAULT_FEAT_STATS_PATH) -> Tuple[float, float]:
    """Return (log_f0_mean, log_f0_std) saved by compute_feat_stats()."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return float(data["log_f0_mean"]), float(max(data["log_f0_std"], 1e-8))


def _raw_log_f0(audio: np.ndarray, sample_rate: int) -> Tuple[np.ndarray, np.ndarray]:
    """Causal YIN log-F0 (unnormalised) and voiced flag, one value per frame."""
    padded = np.pad(audio, (LEFT_PAD, 0), mode="constant")
    try:
        f0 = librosa.yin(
            padded,
            fmin=FMIN,
            fmax=FMAX,
            sr=sample_rate,
            frame_length=WIN_LENGTH,
            hop_length=HOP_LENGTH,
            center=False,
        )
    except Exception:
        n_frames = max(1, len(audio) // HOP_LENGTH)
        f0 = np.full(n_frames, FMIN)
    voiced = (f0 > (FMIN + 1.0)) & (f0 < (FMAX - 1.0))
    log_f0 = np.where(voiced, np.log(np.maximum(f0, 1e-3)), 0.0)
    return log_f0.astype(np.float64), voiced


def compute_feat_stats(
    audios: Iterable[np.ndarray],
    sample_rate: int = SAMPLE_RATE,
    path: Optional[Path | str] = DEFAULT_FEAT_STATS_PATH,
) -> dict:
    """Fixed log-F0 statistics over voiced frames of the given (training) audio.

    Call this on the training split only, then reuse the saved statistics at
    both train and inference time via FeatureExtractor(feat_stats_path=...).
    """
    voiced_logs = []
    for audio in audios:
        if audio.ndim > 1:
            audio = audio.mean(axis=1)
        log_f0, voiced = _raw_log_f0(audio.astype(np.float64), sample_rate)
        if np.any(voiced):
            voiced_logs.append(log_f0[voiced])
    if voiced_logs:
        all_logs = np.concatenate(voiced_logs)
        stats = {
            "log_f0_mean": float(np.mean(all_logs)),
            "log_f0_std": float(np.std(all_logs)) or 1.0,
            "n_voiced_frames": int(all_logs.size),
        }
    else:
        stats = {"log_f0_mean": DEFAULT_LOG_F0_MEAN, "log_f0_std": DEFAULT_LOG_F0_STD, "n_voiced_frames": 0}
    if path is not None:
        save_feat_stats(stats, path)
    return stats


class FeatureExtractor:
    """Extracts 43-dimensional causal acoustic features at 50 Hz for 8 kHz telephony audio."""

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
        feat_stats_path: Optional[Path | str] = DEFAULT_FEAT_STATS_PATH,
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

        self.log_f0_mean = DEFAULT_LOG_F0_MEAN
        self.log_f0_std = DEFAULT_LOG_F0_STD
        if feat_stats_path and Path(feat_stats_path).exists():
            self.log_f0_mean, self.log_f0_std = load_feat_stats(feat_stats_path)

        if norm_stats_path and Path(norm_stats_path).exists():
            self.load_norm_stats(norm_stats_path)

    def extract_features(self, audio: np.ndarray) -> np.ndarray:
        """
        Extract 43-dimensional features for audio array.
        Audio must be float32 in [-1.0, 1.0] at 8 kHz.
        Returns array of shape (T, 43). Frame t uses past and present audio only.
        """
        if audio.ndim > 1:
            audio = audio.mean(axis=1)
        audio = audio.astype(np.float64)

        # Causal framing: left-pad so frame t ends at (t+1)*hop, never center.
        padded_audio = np.pad(audio, (LEFT_PAD, 0), mode="constant")

        # 1. 40 Log-mel spectrogram (center=False on left-padded audio)
        mel_spec = librosa.feature.melspectrogram(
            y=padded_audio,
            sr=self.sample_rate,
            n_fft=self.n_fft,
            hop_length=self.hop_length,
            win_length=self.win_length,
            n_mels=self.n_mels,
            fmin=0.0,
            fmax=4000.0,
            power=2.0,
            center=False,
        )
        log_mel = np.log(np.maximum(mel_spec, 1e-6)).T  # (T, 40)
        n_frames = log_mel.shape[0]

        # 2. Log-F0 and voiced flag via causal YIN, fixed-stat normalisation
        raw_log_f0, voiced_mask = _raw_log_f0(audio, self.sample_rate)
        if len(raw_log_f0) < n_frames:
            raw_log_f0 = np.pad(raw_log_f0, (0, n_frames - len(raw_log_f0)), mode="edge")
            voiced_mask = np.pad(voiced_mask, (0, n_frames - len(voiced_mask)), mode="edge")
        elif len(raw_log_f0) > n_frames:
            raw_log_f0 = raw_log_f0[:n_frames]
            voiced_mask = voiced_mask[:n_frames]
        voiced_flag = voiced_mask.astype(np.float32)
        log_f0 = np.where(
            voiced_mask, (raw_log_f0 - self.log_f0_mean) / self.log_f0_std, 0.0
        ).astype(np.float32)

        # 3. Log-RMS energy (center=False on left-padded audio)
        rms = librosa.feature.rms(
            y=padded_audio,
            frame_length=self.win_length,
            hop_length=self.hop_length,
            center=False,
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
        try:
            torch.save({"mean": mean, "std": std}, path)
        except Exception:
            tmp_path = Path(path).with_suffix(".tmp.pt")
            try:
                torch.save({"mean": mean, "std": std}, tmp_path)
                import os
                os.replace(tmp_path, path)
            except Exception:
                pass
        self.mean = mean
        self.std = std
