"""VaniSTU: two-layer STU-style spectral-filtering classifier (see IMPLEMENTATION_PLAN Phase 3).

Not Flash STU, not a transformer, not SpectFormer: fixed Hankel spectral
filters applied by causal FFT convolution, with learned projections.
"""

import torch
import torch.nn as nn
import torch.nn.functional as F


def hankel_filters(L: int = 150, K: int = 24) -> torch.Tensor:
    """Return (K, L) fixed spectral filters, descending eigenvalue order."""
    i = torch.arange(1, L + 1, dtype=torch.float64)
    s = i[:, None] + i[None, :]
    Z = 2.0 / (s**3 - s)  # symmetric, PSD
    evals, evecs = torch.linalg.eigh(Z)  # ascending
    idx = torch.argsort(evals, descending=True)[:K]
    evals = evals[idx].clamp_min(1e-12)
    evecs = evecs[:, idx]
    return (evecs * evals**0.25).T.float()  # (K, L)


def causal_fft_conv(x: torch.Tensor, phi: torch.Tensor) -> torch.Tensor:
    """x: (B, L, C), phi: (K, L). Returns (B, L, K, C) with
    y[b,t,k,c] = sum_{tau<=t} phi[k,tau] * x[b,t-tau,c]."""
    B, L, C = x.shape
    n = 2 * L  # linear, not circular
    X = torch.fft.rfft(x, n=n, dim=1)  # (B, F, C)
    P = torch.fft.rfft(phi, n=n, dim=1)  # (K, F)
    Y = torch.fft.irfft(X[:, None] * P[None, :, :, None], n=n, dim=2)  # (B, K, 2L, C)
    return Y[:, :, :L].permute(0, 2, 1, 3)  # (B, L, K, C)
