"""Tests for VaniSTU Hankel filters and causal FFT convolution.

The naive double loop is the oracle for causal_fft_conv.
"""

import torch

from src.model.stu import causal_fft_conv, hankel_filters


def _hankel_Z(L=150):
    i = torch.arange(1, L + 1, dtype=torch.float64)
    s = i[:, None] + i[None, :]
    return 2.0 / (s**3 - s)


def test_hankel_symmetric_before_truncation():
    Z = _hankel_Z()
    assert torch.allclose(Z, Z.T, atol=1e-12)


def test_hankel_eigenvalues_sorted_descending_positive():
    L, K = 150, 24
    Z = _hankel_Z(L)
    evals = torch.linalg.eigvalsh(Z)  # ascending
    top = evals.flip(0)[:K]
    assert torch.all(top > 0)
    assert torch.all(top[:-1] >= top[1:])
    phi = hankel_filters(L, K)
    # Row norms equal sigma_k**0.25 (eigenvectors are unit-norm).
    norms = phi.norm(dim=1)
    assert torch.allclose(norms, top.float() ** 0.25, atol=2e-3)


def test_causal_fft_conv_vs_naive_loop_oracle():
    torch.manual_seed(0)
    B, L, K, C = 2, 16, 4, 3
    x = torch.randn(B, L, C, dtype=torch.float64)
    phi = torch.randn(K, L, dtype=torch.float64)
    y = causal_fft_conv(x, phi)
    assert y.shape == (B, L, K, C)
    ref = torch.zeros(B, L, K, C, dtype=torch.float64)
    for b in range(B):
        for t in range(L):
            for k in range(K):
                for tau in range(t + 1):
                    ref[b, t, k] += phi[k, tau] * x[b, t - tau]
    assert torch.allclose(y, ref, atol=1e-5)
