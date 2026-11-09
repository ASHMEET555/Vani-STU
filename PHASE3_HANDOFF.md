# Phase 3 Handoff: VaniSTU Final Iteration & Results

## 1. Final Result Summary
- **Model Architecture:** VaniSTU (2 STU layers, Hankel K=24, window L=150 @ 50 Hz, 43 causal features, 4 classes). 45,124 parameters.
- **Candidate Selected:** Rule v2 (loss regularized to penalize premature commit on validation).
- **Gatekeeper Settings:** $\tau = 0.6$, $n = 2$ consecutive frames (40 ms), barge-in threshold = 0.6. Frozen in `configs/final.yaml`.
- **Pre-registered Gates (SPEC §12):** Premature-commit rate @900 ms $\le 0.05$, END recall @900 ms $\ge 0.80$.
- **Gate Outcome:** **FAIL** on synthetic test (mean premature-commit 0.5000 > 0.05; mean END recall 0.9048 $\ge$ 0.80).
- **Operational Fallback in Force:** VaniSTU deployed as an acoustic noise and barge-in gate. Downstream text connective rules and 2.0 s merge window resolve thinking pauses.

## 2. Exact Test Metrics Table (Synthetic Test Set)
Evaluated single pass on test split (`eval/results/phase3_final.json`):

| Model Run | Premature @900 ms | END Recall @900 ms | END-vs-PAUSE F1 @900 ms | Frame-Level END F1 |
|---|---|---|---|---|
| Rule v2, Seed 42 | 0.6429 (9/14) | 1.0000 (14/14) | 0.7568 | 0.7639 |
| Rule v2, Seed 1 | 0.2857 (4/14) | 0.7857 (11/14) | 0.7586 | 0.6681 |
| Rule v2, Seed 2 | 0.5714 (8/14) | 0.9286 (13/14) | 0.7429 | 0.6976 |
| **Mean ± Std** | **0.5000 ± 0.1543** | **0.9048 ± 0.0891** | **0.7527 ± 0.0070** | **0.7099 ± 0.0400** |
| *Phase 3 v1 Baseline (STU)* | *0.2857* | *0.8571* | *0.8000* | *0.7214* |
| *Phase 3 ESC-50 Iteration* | *0.6429* | *0.8571* | *0.6857* | *0.6918* |
| *Phase 3 v1 Baseline (GRU)* | *0.5000* | *0.9286* | *0.7647* | *0.6826* |

## 3. Validation Summary Across Candidates (Mean Across Seeds 42, 1, 2)
Selected strictly on validation split (`eval/results/final_selection.json`):

| Candidate | Mean Val Best END F1 | Mean Val Premature@500 | Mean Val Premature@900 (grid best) | Mean Val END Recall@900 (grid best) | Decision |
|---|---|---|---|---|---|
| Rule v1 | 0.8514 ± 0.0058 | 0.1797 ± 0.0152 | 0.2807 | 0.8158 | Rejected (higher premature commit) |
| **Rule v2** | 0.7684 ± 0.0257 | 0.1294 ± 0.0241 | 0.1842 | 0.8158 | **Selected** (lowest premature rate with recall $\ge 0.80$) |

*Note:* Validation selection did not meet the premature gate (val premature@900 = 0.1842 > 0.05). Rule v2 was selected per pre-registration protocol as having the lowest premature commit among candidates with recall $\ge 0.80$.

## 4. Gatekeeper Settings per Run
- **Phase 3 v1 Baseline:** $\tau = 0.8, n = 3$, barge-in = 0.5 (`configs/default.yaml`)
- **Phase 3 ESC-50 Iteration:** $\tau = 0.7, n = 5$, barge-in = 0.5 (`eval/results/phase3_esc50.json`)
- **Phase 3 Final (Selected):** $\tau = 0.6, n = 2$, barge-in = 0.6 (`configs/final.yaml`)

## 5. Result Artifacts & Key Paths
- Specification: `SPEC.md` §12
- Frozen Configuration: `configs/final.yaml`
- Final Validation Selection: `eval/results/final_selection.json`
- Final Test Results: `eval/results/phase3_final.json`
- Checkpoints: `checkpoints/final/v2_seed42.pt`, `checkpoints/final/v2_seed1.pt`, `checkpoints/final/v2_seed2.pt`
- Training Logs: `logs/final/v2_seed42.csv`, `logs/final/v2_seed1.csv`, `logs/final/v2_seed2.csv`
- Baseline Results: `eval/results/phase3.json`, `eval/results/phase3_esc50.json`

## 6. Reproduction Commands
```bash
# 1. Run all candidate training runs (seeds 42, 1, 2 for v1 and v2)
python scripts/run_final_training.py

# 2. Select model and calibrate gatekeeper on validation only
python scripts/select_final.py

# 3. Evaluate selected model on test split (single pass)
python -m src.model.eval_frames --ckpt checkpoints/final/v2_seed42.pt --config configs/final.yaml --out eval/results/eval_v2_seed42.json --device auto
python -m src.model.eval_frames --ckpt checkpoints/final/v2_seed1.pt --config configs/final.yaml --out eval/results/eval_v2_seed1.json --device auto
python -m src.model.eval_frames --ckpt checkpoints/final/v2_seed2.pt --config configs/final.yaml --out eval/results/eval_v2_seed2.json --device auto

# 4. Aggregate metrics across seeds
python scripts/aggregate_final_results.py
```

## 7. Known Limitations
- **Synthetic Speech Only:** Training and test sets use synthetic TTS clips; real speech performance in `data/real/` is unmeasured.
- **Small Test Pause Support:** Test split contains 14 pause segments and 14 turn-end segments.
- **High Seed Variance:** Premature commit @900 ms ranges from 0.2857 (Seed 1) to 0.6429 (Seed 42).
- **Gate Outcome:** Pure acoustic END detection fails pre-registered gate ($\le 0.05$ premature commit). Hybrid architecture with text rules and merge window is necessary.
