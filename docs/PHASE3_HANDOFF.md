# Phase 3 Handoff — VaniSTU (v1 baseline)

Single context file for collaborators. Read this first, then the files it
points to. Branch: `phase3/vanistu-stu`. Date: 2026-11-03.
Status: **baseline complete, gate FAILED honestly, real-data step pending.**

> Data note: all training/eval speech in v1 is **synthetic** (edge-tts +
> telephony simulation + synthetic noise). No real recordings were available.
> Real-clip evaluation is the main open item and belongs to whoever picks
> this up next. No real-speech claim is made anywhere in v1.

---

## 1. The plan (what Phase 3 was supposed to build)

Source: `IMPLEMENTATION_PLAN.md` Phase 3, `SPEC.md` §7–§12.

Build a turn-taking controller for Hinglish telephony on Gnani Prisma v2.5 /
Timbre v2.5:

- **Model:** two-layer STU-style spectral-filtering classifier. Fixed Hankel
  filters `Z_ij = 2/((i+j)^3 - (i+j))`, top-K eigenvectors scaled by
  `sigma^0.25`, applied by **causal** FFT convolution. Learned projections
  on top. Not Flash STU, not a transformer, not SpectFormer (vision, out of
  scope per plan).
- **Input:** 43-dim causal features at 50 Hz (40 log-mel + log-F0 + voiced
  flag + log-RMS), 150-frame (3 s) window, 4 classes per SPEC §8:
  `0 SPEECH, 1 NON_SPEECH, 2 THINKING_PAUSE, 3 END_OF_TURN`.
- **Training:** AdamW lr 2e-3, wd 1e-4, cosine 30 epochs, batch 128, seed 42,
  class-weighted CE on last 10 frames, checkpoint on **validation END F1
  only**. GRU baseline at matched width (~45k params).
- **Pre-registered gates** (committed in SPEC §12 *before* training, frozen):
  premature-commit ≤ 0.05 @900 ms; END recall ≥ 0.80 @900 ms; reported-only
  F1 targets 0.85 synthetic / 0.70 real.
- **Gatekeeper:** τ (P(END) threshold), n (consecutive frames), barge-in
  threshold tuned on **validation only**, then frozen in config.
- **Rules that still bind v2+:** never tune on test or real data; never edit
  frozen gate numbers; add new experiments as new versions, not edits.

## 2. What was built

| Piece | File | Notes |
|---|---|---|
| Hankel filters + causal FFT conv | `src/model/stu.py` | Exact per plan Step 1. Conv verified against naive double-loop oracle (`tests/test_stu.py`, L=16, K=4, atol 1e-5) |
| `STULayer`, `VaniSTU` | `src/model/stu.py` | Trainable params **45,124** (asserted in test) |
| GRU baseline | `src/model/gru.py` | H=102, unidirectional. Params **45,394** |
| Loss | `src/model/losses.py` | Class-weighted CE, last 10 frames, weights from train frame counts |
| Training loop | `src/model/train.py` | `--model stu\|gru`. Logs `logs/train_{stu,gru}.csv`, checkpoints `checkpoints/{best,gru_best}.pt`, chosen by val END F1 only |
| Frame + segment eval | `src/model/eval_frames.py` | Per-class P/R/F1, confusion, durations 300/500/700/900/1200 ms, premature rate, END recall. Writes `eval/results/phase3.json`, `docs/prob_timeline.png` |
| Benchmark | `scripts/benchmark_stu.py` | 1 thread, 100 warm + 1000 timed, median/p90, params, buffer, feature time |
| Gatekeeper tuning | `scripts/tune_gatekeeper.py` | τ×n×barge grid, validation only. Output frozen in `configs/default.yaml` |
| Causal features | `src/audio/features.py` | `center=False` + left-pad framing; fixed train-split F0 stats in `data/feat_stats.json` (no per-utterance stats) |
| Splits | `src/data/splits.py`, `data/splits.json` | Seed 42. Sentence-id grouped, voice-disjoint (speech). Verified by test |
| Dataset | `src/data/dataset.py` | Consumes `splits.json`; computes train F0 stats; returns (150, 43) + last-10 labels |

Tests: `pytest tests/test_stu.py tests/test_features_causal.py tests/test_labels.py -q` → **12 passed**.

## 3. Changes on this branch (all commits, oldest first)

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
d2be482 feat(phase2): causal features, voice-disjoint splits, feat stats
08a960b docs(phase3): log version 1 baseline results
```

27 files changed vs `master` (`git diff --stat master...HEAD`): new
`src/model/*`, `scripts/benchmark_stu.py`, `scripts/tune_gatekeeper.py`,
`tests/test_stu.py`, `tests/test_features_causal.py`, `docs/PHASE3_RESULTS.md`,
`docs/prob_timeline.png`, `eval/results/phase3.json`, checkpoints + train
logs; modified `src/audio/features.py`, `src/data/dataset.py`,
`tests/test_labels.py`, `configs/default.yaml`, `SPEC.md`, `README.md`,
`requirements.txt` (pinned).

### Deviations / decisions worth knowing

1. **Phase 2 support committed late** (`d2be482`): causal features, splits,
   and feat stats were built during the Phase 2 audit-fix pass and committed
   with Phase 3 so the branch is self-contained and runnable.
2. **Test-set size is tiny:** test split = 17 clips, 1 voice
   (hi-IN-SwaraNeural), 14 pause + 14 end segments. Segment rates move
   ~0.07 per segment. Treat v1 metrics as directional only.
3. **Premature proxy in training logs is frame-based** (`premature_proxy_500ms`
   in `logs/train_stu.csv`); the binding metric is the segment metric in
   `eval/results/phase3.json`.
4. **Benchmark feature time is amortised** over full-clip extraction, not a
   true streaming per-hop measure.
5. **`.gitignore`, checkpoints/logs/data tracking:** repo hygiene was
   deliberately left alone in this branch (repo is private; owner will clean
   up later). Checkpoints and CSV logs are force-committed for
   reproducibility.

## 4. Results (v1, measured — full log in `docs/PHASE3_RESULTS.md`)

Training (best val END F1): STU **0.8883** (epoch 3), GRU 0.8873.

Synthetic test, segment metrics @900 ms (τ=0.8, n=3):

| Model | Params | Premature | END recall | END-vs-PAUSE F1 | Median ms/window |
|---|---|---|---|---|---|
| VaniSTU | 45,124 | 0.2857 | 0.8571 | 0.8000 | 1.4319 |
| GRU | 45,394 | 0.5000 | 0.9286 | 0.7647 | 3.2270 |

Per-class F1 (STU): SPEECH 0.9666, NON_SPEECH 0.9945, **THINKING_PAUSE
0.2993**, END_OF_TURN 0.7214. Main error: 764 of 946 THINKING_PAUSE frames
predicted END_OF_TURN (`eval/results/phase3.json` confusion matrix).

Gatekeeper: no validation grid point met both gates (best premature 0.0 at
τ=0.9/n=5 with recall 0.3158). Frozen: τ=0.7, n=5, barge-in 0.5.

### Gate verdict: FAIL

Premature-commit 0.2857 vs gate ≤ 0.05. Recall passes; the gate does not.
Fallback (plan Step 8, in force): **STU as noise/barge-in gate; text rules +
merge window for pauses.** Do not present v1 as a passing system.

## 5. What remains (for collaborators with real data)

1. Record 25–30 real phone clips per `data/real/README.md` (~10 with real
   background noise). Fill `data/real/labels.csv`
   (`clip_id, clause_end_s, final_end_s, noise_type`). Never train on these.
2. Extend the real path in `src/model/eval_frames.py` (v1 prints
   `real: pending recording` when the CSV is empty) and report real metrics
   separately from synthetic.
3. Improvement targets, in expected-value order: more voices (v1 had 4
   synthetic voices, test = 1 held-out voice), hard negatives inside pauses,
   THINKING_PAUSE class weighting / longer training. Log any rerun as **v2**
   in `docs/PHASE3_RESULTS.md` (comparison table is waiting there) with a
   pre-registered rule change in SPEC §12 *before* training.
4. Then Phase 4 (gatekeeper/server/UI) per `IMPLEMENTATION_PLAN.md`.

## 6. How to reproduce v1

```bash
python -m venv .venv && .venv/Scripts/activate   # or source .venv/bin/activate
pip install -r requirements.txt
pytest tests/test_stu.py tests/test_features_causal.py tests/test_labels.py -q
python -m src.model.train --model stu
python -m src.model.train --model gru
python -m src.model.eval_frames        # writes eval/results/phase3.json
python scripts/benchmark_stu.py
python scripts/tune_gatekeeper.py      # validation only; writes configs/default.yaml
```

References: `SPEC.md` §7 (model), §8 (labels), §9 (data), §10 (gatekeeper),
§12 (gates); `README.md` Phase 3 section; Flash STU arXiv 2409.10489 and
Spectral Filtering arXiv 1711.00946 (theory only — no code imported).
