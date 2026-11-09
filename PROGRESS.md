# Phase 3 Final Iteration Progress

## Hardware & Baseline
- Device: NVIDIA GeForce RTX 4050 Laptop GPU (CUDA True, PyTorch 2.11.0+cu128)
- STU 1-epoch GPU time: ~2.24s (vs ~20-22s on CPU, ~10x speedup)

## Pre-registration
- Frozen in SPEC §12: Data `splits_aug.json`, candidates rule v1 and rule v2, seeds [42, 1, 2], selection on validation only. Commit: `5416b64`.

## Training Runs (Candidates x Seeds)

| Rule | Seed | Epochs | Best Val END F1 | Val Premature@500 | Checkpoint | Status |
|---|---|---|---|---|---|---|
| v1 | 42 | 30/30 | 0.8441 (ep 10) | 0.1923 | `checkpoints\final\v1_seed42.pt` | DONE |
| v1 | 1 | 30/30 | 0.8517 (ep 16) | 0.1584 | `checkpoints\final\v1_seed1.pt` | DONE |
| v1 | 2 | 30/30 | 0.8583 (ep 6) | 0.1886 | `checkpoints\final\v1_seed2.pt` | DONE |
| v2 | 42 | 30/30 | 0.7848 (ep 7) | 0.1483 | `checkpoints\final\v2_seed42.pt` | DONE |
| v2 | 1 | 30/30 | 0.7321 (ep 10) | 0.0953 | `checkpoints\final\v2_seed1.pt` | DONE |
| v2 | 2 | 30/30 | 0.7884 (ep 16) | 0.1446 | `checkpoints\final\v2_seed2.pt` | DONE |

## Validation-Only Selection & Calibration
- Selected Candidate: **Rule v2** (lower premature commit on validation: 0.1294 vs 0.1797)
- Frozen Config: `configs/final.yaml` ($\tau=0.6, n=2$, barge-in threshold 0.6)
- Selection Artifact: `eval/results/final_selection.json`. Commit: `6b723ed`.

## Test Evaluation (Single Pass)
- Evaluated candidates: Rule v2 (seeds 42, 1, 2) on synthetic test split (`eval/results/phase3_final.json`). Commit: `1d718b8`.
- Metrics @900 ms (mean ± std):
  - Premature-commit rate: 0.5000 ± 0.1543
  - END recall: 0.9048 ± 0.0891
  - END-vs-PAUSE F1: 0.7527 ± 0.0070
- Pre-registered gate outcome: **FAIL** (premature 0.5000 > 0.05).
- Status: **Fallback in force** (STU as noise/barge-in gate; text rules + merge window handle pauses). Real speech unmeasured.

## Completion & Handoff
- Phase 3 complete (fallback applied, gate FAIL).
- Branch pushed: `phase3-final` to `origin`.
- Tag created and pushed: `phase3-final-v1` (at commit `715b49f`).
- Handoff document: `PHASE3_HANDOFF.md`.
- Next step: Phase 4 (State machine, text rules, and barge-in integration).
