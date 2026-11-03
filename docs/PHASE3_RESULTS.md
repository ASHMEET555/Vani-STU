# Phase 3 Results Log

Baseline record for comparing future Phase 3 versions. Every number here was
produced by a script in this repo. Do not edit a version entry after it is
committed; add a new version section instead.

## Version 1 — 2026-11-03

- Branch: `phase3/vanistu-stu`
- Status: **baseline. Gate FAIL. Kept for comparison, not a pass.**
- Real clips: `real: pending recording` — no real-set numbers exist for V1.

### Commits (V1 pipeline)

```
75d11d9 docs(spec): pre-register phase 3 gates
8680b68 feat(stu): hankel filters and causal FFT conv
bb6e89b feat(stu): STULayer and VaniSTU
e24ae5b feat(train): training loop and losses
fe29f8f feat(gru): width-matched GRU baseline
964f7c9 feat(eval): frame metrics and premature-commit table
138d284 feat(bench): latency benchmark
db53bde feat(gatekeeper): validation-only calibration
3a6cb68 docs(phase3): record gate outcome
```

### Pre-registered gates (frozen in SPEC §12 before training)

| Gate | Target |
|---|---|
| Premature-commit rate, validation thinking pauses @900 ms | ≤ 0.05 |
| END recall, validation @900 ms | ≥ 0.80 |
| Reported only: synthetic END-vs-PAUSE F1 | ≥ 0.85 |
| Reported only: real END-vs-PAUSE F1 | ≥ 0.70 |

### Data

| Split | Clips | Voices | Sentences |
|---|---|---|---|
| train | 65 | en-IN-PrabhatNeural (27), en-IN-NeerjaNeural (20) | 47 |
| val | 23 | hi-IN-MadhurNeural (19) | 19 |
| test | 17 | hi-IN-SwaraNeural (14) | 14 |

Seed 42. Split by sentence id, voice-disjoint for speech clips.
`non_speech` clips (voice `none`) distributed across splits, exempt.
Source: `data/splits.json`. Features: 43-dim causal, `data/feat_stats.json`
(train-split log-F0 mean 4.918276040330083, std 0.4793395122044667).

### Training

AdamW lr 2e-3, weight decay 1e-4, cosine 30 epochs, batch 128, seed 42.
Loss: class-weighted CE on last 10 frames. Checkpoint: best val END F1 only.

| Model | Params | Best val END F1 | Checkpoint | Log |
|---|---|---|---|---|
| VaniSTU | 45124 | 0.8883 (epoch 3) | `checkpoints/best.pt` | `logs/train_stu.csv` |
| GRU H=102 | 45394 | 0.8873 | `checkpoints/gru_best.pt` | `logs/train_gru.csv` |

### Synthetic test — per-class, last-10 window frames

Source: `src/model/eval_frames.py`, full data in `eval/results/phase3.json`.

| Model | SPEECH F1 | NON_SPEECH F1 | THINKING_PAUSE F1 | END_OF_TURN F1 |
|---|---|---|---|---|
| VaniSTU | 0.9666 | 0.9945 | 0.2993 | 0.7214 |
| GRU | 0.967 | 1.0 | 0.522 | 0.736 |

Main error: THINKING_PAUSE frames predicted as END_OF_TURN
(STU confusion row `THINKING_PAUSE`: 182 correct, 764 as END_OF_TURN).

### Synthetic test — segment metrics (τ=0.8, n=3; 14 pause + 14 end segments)

| Duration | Model | Premature rate | END recall | END-vs-PAUSE F1 |
|---|---|---|---|---|
| 300 ms | STU | 0.1429 | 0.5000 | 0.6087 |
| 500 ms | STU | 0.2857 | 0.7857 | 0.7586 |
| 700 ms | STU | 0.2857 | 0.7857 | 0.7586 |
| 900 ms | STU | 0.2857 | 0.8571 | 0.8000 |
| 1200 ms | STU | 0.3571 | 0.8571 | 0.7742 |
| 300 ms | GRU | 0.5000 | 0.9286 | 0.7647 |
| 500 ms | GRU | 0.5000 | 0.9286 | 0.7647 |
| 700 ms | GRU | 0.5000 | 0.9286 | 0.7647 |
| 900 ms | GRU | 0.5000 | 0.9286 | 0.7647 |
| 1200 ms | GRU | 0.5000 | 0.9286 | 0.7647 |

Warning: only 14 + 14 test segments. These rates move by ~0.07 per segment.

### Benchmark (1 thread, batch 1, 100 warm-up + 1000 timed)

Source: `scripts/benchmark_stu.py`, printed values, not rounded into claims.

```
STU params: 45124
GRU params: 45394
STU filter buffer elements (s1+s2 phi): 7200
STU median ms: 1.4319000001705717 p90 ms: 2.013600002101157
GRU median ms: 3.2269999974232633 p90 ms: 4.228999998304062
Feature extraction ms per 20 ms hop (amortised): 0.02009950372174951
Gatekeeper check ms: 0.007203599998319987
T_total = T_feature + T_STU + T_gatekeeper ms: 1.4592031038906412
```

### Gatekeeper calibration (validation only)

Source: `scripts/tune_gatekeeper.py`. Grid τ ∈ {0.5,0.6,0.7,0.8,0.9},
n ∈ {2,3,5}, barge-in threshold ∈ {0.5,0.6,0.7,0.8,0.9}.
No grid point met both pre-registered gates on validation.
Best premature: 0.0 at τ=0.9, n=5 — but recall 0.3158 there.
Frozen config in `configs/default.yaml`: τ=0.7, n=5, barge-in 0.5
(validation premature @900 ms 0.1579, recall @900 ms 0.7368).

### Gate verdict V1

**FAIL.** Premature-commit rate 0.2857 on synthetic test @900 ms vs gate
≤ 0.05; validation grid also found no passing config. END recall passes
(0.8571 test / gate ≥ 0.80) but recall alone does not pass the gate.

Fallback (plan Phase 3 Step 8): use the STU as a noise/barge-in gate, with
text rules and a merge window for pauses. Do not rely on the STU
premature-commit decision alone.

### Known V1 weaknesses (targets for V2)

1. THINKING_PAUSE recall 0.19 (window frames) — model fires END inside pauses.
2. Only 4 synthetic voices; test = 1 held-out voice, 14 + 14 segments.
3. Premature-commit proxy in training log is frame-based, weaker than the
   segment metric in `eval_frames.py`.
4. No real-clip evaluation yet.
5. Feature per-hop time is amortised over full-clip extraction, not a true
   streaming per-hop measurement.

## Version comparison (fill in for V2+)

| Version | Date | Change | STU premature @900 | STU recall @900 | STU seg F1 @900 | THINKING_PAUSE F1 | Gate |
|---|---|---|---|---|---|---|---|
| V1 | 2026-11-03 | baseline STU as above | 0.2857 | 0.8571 | 0.8000 | 0.2993 | FAIL |
| V2 | | | | | | | |
