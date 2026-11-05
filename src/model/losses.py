"""Class-weighted cross-entropy on the last 10 frames (IMPLEMENTATION_PLAN Phase 3 Step 3)."""

import numpy as np
import torch
import torch.nn.functional as F


def class_weights_from_labels(labels: np.ndarray, n_classes: int = 4) -> torch.Tensor:
    """Inverse-frequency weights from training frame counts."""
    counts = np.bincount(np.asarray(labels).ravel(), minlength=n_classes).astype(np.float64)
    total = counts.sum()
    weights = total / (n_classes * np.maximum(counts, 1.0))
    return torch.from_numpy(weights).float()


def weighted_last10_loss(logits: torch.Tensor, targets: torch.Tensor, weights: torch.Tensor) -> torch.Tensor:
    """logits: (B, L, 4) full-window logits; targets: (B, 10) last-frame labels."""
    return F.cross_entropy(logits[:, -10:].reshape(-1, logits.shape[-1]), targets.reshape(-1), weight=weights.to(logits.device))
