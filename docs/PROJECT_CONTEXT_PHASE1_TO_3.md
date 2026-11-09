# Project Context — VaniSTU, Phases 0–3 (for agents and collaborators)

**Share this file with any agent taking over. It is the whole story up to Phase 3.**
Project: **VaniSTU** — spectral turn-taking controller for Hinglish telephony voice agents.
Stack: Gnani **Prisma v2.5** (realtime STT) + Gnani **Timbre v2.5** (TTS) + local STU controller.
Branch: `phase3/vanistu-stu` · PR: https://github.com/jusspatel/gnani-ai-hackathon/pull/1 (upstream `jusspatel/gnani-ai-hackathon`, base `master`, open, not merged)
Authoritative docs: `SPEC.md` (design, §7 model, §8 labels, §9 data, §10 gatekeeper, §12 gates), `IMPLEMENTATION_PLAN.md` (phase plan + Phase 3 status block), `docs/PHASE3_HANDOFF.md` (Phase 3 detail), `docs/PHASE3_RESULTS.md` (measured numbers log).
Status at handover: **Phases 0–3 done as a synthetic-data baseline. Phase 3 gate FAILED honestly. Real-data evaluation pending human recording. Phase 4 not started.**

---

## Problem (why this exists)

On 8 kHz Indian phone lines, voice agents make two turn-taking errors:

1. **Premature cut-off on Hinglish thinking pauses.** Caller pauses 0.6–1.2 s mid-sentence while code-switching. Gnani's realtime STT closes a segment after a silence window (default 500 ms), emits the first half as a finished turn, agent talks over the caller.
2. **False barge-in on noise.** Horn, cooker whistle, or dog bark during agent speech trips a VAD/energy detector and cuts the agent off.

## Core design decision (do not change without reading SPEC §2)

- Do **not** denoise audio. Send raw 8 kHz stream to Prisma untouched; it is trained for noisy telephony.
- Add an **out-of-band controller** (the STU) that decides when a turn really ended and whether a sound is the caller speaking.
- Prisma runs with a **long silence timeout (1500 ms)** so it never splits on a thinking pause.
- When the STU says "true end of turn", the backend sends Gnani's `{"type":"commit"}` frame so the final transcript arrives immediately instead of after the timeout.
- When the STU says "thinking pause", do nothing; Prisma keeps the segment open. A text rule (transcript ending in connective/filler) plus a 2.0 s merge window is the safety net (SPEC §10).
- Caller pace (words/sec from the Prisma transcript) maps to Timbre `speed` in 0.85–1.15.

---

## Phase 0 — Setup (done)

| Item | State |
|---|---|
| Repo, `git init`, skeleton per `IMPLEMENTATION_PLAN.md` | Done |
| Python env | `.venv/` (repo root), Python 3.13.2 locally; `requirements.txt` fully pinned (torch 2.15.0, torchaudio 2.11.1, librosa 1.0.0, edge-tts 7.3.1, silero-vad 6.2.3, pytest 9.2.0, etc.) |
| Verify | `.venv/Scripts/python.exe -c "import torch, librosa, edge_tts, silero_vad, pytest, yaml, matplotlib; print('ok')"` → `ok` |
| Secrets | `GNANI_API_KEY` in `.env` (never print it, never commit it) |
| Tests at Phase 0 baseline | Full suite later reached 14 passed; Phase 3 exit subset is 12 passed (below) |

Known hygiene debt (intentional, owner will clean): `.gitignore` was temporarily disabled in commit `fda969c`; data/checkpoint artifacts may be tracked; repo is private for now. **Do not "fix" git hygiene, run `git rm`, or untrack files unless the owner asks.**

## Phase 1 — Gnani plumbing (done, live-verified)

Goal: prove every external dependency works at 8 kHz before building on it.

| Component | File | What it does |
|---|---|---|
| Prisma STT stream client | `src/gnani/stt_stream.py` | Raw `websockets` client (Python SDK does not expose VAD headers). Headers: `x-api-key-id`, `language_code`, `x-sample-rate: 8000`, `x-vad-threshold: 0.7`, `x-min-speech-ms: 200`, `x-min-silence-ms` (parameter). Re-buffers arbitrary PCM into **exactly 1024-byte frames** (512 samples = **64 ms at 8 kHz**), optional real-time pacing (`enforce_realtime_pacing`). Async callbacks for `connected / speech_start / processing / transcript / error / closed`; `commit()` sends `{"type":"commit"}`; closing flushes a zero-padded final frame |
| Timbre TTS client | `src/gnani/tts_client.py` | SSE + REST to Timbre v2.5, `voice="Poorvi"`, `language="hi-IN"` (config), `speed` clipped to 0.85–1.15. Verified across 0.85 / 1.0 / 1.15 (commit `6f144ff`, incl. an httpx duplicate-header fix) |
| API cache | `src/gnani/cache.py` | Disk-based caching to minimise Gnani token consumption (commit `211d3b7`) |
| Silero VAD helper | `src/audio/vad.py` | 8 kHz speech/non-speech per 32 ms; baseline barge-in detector for systems B0/B1 |

### Live evidence (in `eval/phase1_logs/`, produced by `scripts/verify_phase1.py`)

| Test | Evidence file | Result |
|---|---|---|
| 0.9 s pause, `x-min-silence-ms=500` (baseline B0) | `stt_b0_500ms.json` | **Split proven:** two transcripts — `bhaiya mera refund status`, then `abhi tak update nahi hua` |
| Same clip, `x-min-silence-ms=1500` (VaniSTU setting) | `stt_vanistu_1500ms.json` | No split. Caveat: log contains zero transcripts (only `connected` + `speech_start`) — proves no premature split, does not by itself show the merged transcript |
| `commit` at 1500 ms | `stt_commit_test.json` | `commit()` works: transcript for segment 1 returned after the commit frame. Commit-to-transcript wall-clock latency was **not** saved (script drops timestamps) |
| Test clip | `hinglish_0.9s_pause.wav` | Synthetic 0.9 s-pause Hinglish clip used for all three STT tests |

### Phase 1 decisions (frozen)

| Decision | Value |
|---|---|
| STT language | **`en-IN`** (Latin-script output; `hi-IN` also tested). Server log confirms `language_code: "en-IN"`. This decides the Latin connective word list in the text rule |
| STT model | **Gnani Prisma v2.5** (default; do not switch to v3.0 casually) |
| TTS | **Gnani Timbre v2.5**, SSE (not WebSocket), voice `Poorvi` |
| `commit` fallback | Not needed — commit works. Fallback if it ever breaks: long timeout + text rule + merge window only (SPEC §13) |
| Config home | `configs/default.yaml` (STT 500 ms baseline / 1500 ms VaniSTU, frame 1024 B / 64 ms, gatekeeper values — see Phase 3 for the frozen tuned values) |

Note: the Phase 1 server-side log reports `sample_rate: 16000` in its `connected` config echo despite the 8 kHz client header. Recorded as observed; audio path works as tested.

## Phase 2 — Data and features (done, synthetic only)

Pipeline: sentences → edge-tts synthesis → stitch + labels → telephony sim → noise/augment → causal features → voice/sentence-disjoint splits.

| Step | File(s) | Detail |
|---|---|---|
| Sentences | `src/data/make_sentences.py`, `data/sentences.jsonl` | **400 lines: 300 two-clause + 100 single-clause.** Grounded in the Bitext customer-support intent dataset (commit `aac617d`), not purely LLM-invented. Clause A ends mid-thought (connective `aur, ki, toh, matlab, lekin…` or filler `umm`); clause B completes it. Topics: refunds, EMI, delivery, SIM/recharge, cards, appointments. Vocabulary sourced from external corpora, not hard-coded (commits `e782d63`, `e74c3e9`, `511fc05`; lexicon in `src/control/lexicon_db.py` / SQLite) |
| Synthesis | `src/data/synthesize.py` | edge-tts, **4 voices**: `en-IN-NeerjaNeural`, `en-IN-PrabhatNeural`, `hi-IN-MadhurNeural`, `hi-IN-SwaraNeural`; rate ±15 %. Silence trimmed by energy threshold before stitching |
| Stitch + labels | `src/data/synthesize.py`, `data/labels/*.npy` | A + pause U(0.4, 1.4) s + B + final silence U(0.5, 1.5) s. Frame labels at 50 Hz, SPEC §8 scheme: **first 150 ms of any trailing silence stays `SPEECH`** (8 frames). Classes: `0 SPEECH, 1 NON_SPEECH, 2 THINKING_PAUSE, 3 END_OF_TURN` |
| Telephony sim | `src/audio/telephony.py` | 8 kHz, 300–3400 Hz band-pass, µ-law round trip, random gain |
| Augment / hard negatives (v1 form) | `src/data/augment.py`, `data/augmented_manifest.jsonl` | Synthetic noise profiles (traffic rumble, transient horns, cooker whistles) overlaid; **25 `non_speech` clips** (silent user channel + noise → label `NON_SPEECH`). v1 did **not** use real ESC-50/iNoise recordings — ESC-50 was not available locally |
| Features | `src/audio/features.py` | **43-dim @ 50 Hz:** 40 log-mel (0–4 kHz, win 40 ms, n_fft 512, hop 20 ms) + log-F0 (YIN 70–400 Hz) + voiced flag + log-RMS. **Causal:** left-pad `WIN−HOP` and `center=False` for mel/YIN/RMS; frame t uses only audio at/before its frame end. **No per-utterance statistics:** log-F0 uses fixed train-split stats (`compute_feat_stats()`), saved to `data/feat_stats.json` (mean 4.9183, std 0.4793), loaded identically at train and inference time |
| Dataset | `src/data/dataset.py` | Sliding windows **(150, 43)** with **last-10-frame labels**, stride 5. Class-weighted CE weights from train frame counts. Consumes `data/splits.json` |
| Splits | `src/data/splits.py`, `data/splits.json` | Seed **42**, sentence-id grouped, **voice-disjoint** for speech clips. `non_speech` (voice `none`, no sentence) distributed and marked exempt |
| Control helpers (for Phase 4) | `src/control/pace.py`, `src/control/text_rules.py`, `src/control/lexicon_db.py` | Pace: `speed = clip(wps / WPS_REF, 0.85, 1.15)`, `WPS_REF` placeholder 2.8. Text rule: connective/filler list from `configs/default.yaml`, not hard-coded |
| Tests | `tests/test_labels.py`, `tests/test_features_causal.py` (+ `test_features.py`, `test_vad.py`, `test_control.py`) | Label boundaries ±1 frame; causality: perturbing audio after sample k leaves earlier features unchanged (atol 1e-6); split leakage asserted |

### Dataset as built (v1)

| Split | Clips | Voices | Sentences |
|---|---|---|---|
| train | 65 | Prabhat (27), Neerja (20) | 47 |
| val | 23 | Madhur (19) | 19 |
| test | 17 | Swara (14) | 14 |

Total on disk: 105 wav + 105 label files (80 speech + 25 non-speech). Train last-10 label histogram `{0: 16076, 1: 810, 2: 2815, 3: 3489}` — all four classes present. Windows: train 2319 / val 893 / test 741.

### The one thing Phase 2 did NOT deliver

**Real test set.** Spec asks for 25–30 recorded phone clips (~10 with real background noise), never trained on. State: `data/real/README.md` documents exactly what to record; `data/real/labels.csv` contains **only the header** (`clip_id,clause_end_s,final_end_s,noise_type`). **Zero real clips exist.** Recording is a human step and is the top open item (see §5 below). Anyone claiming real-speech performance from this repo is wrong.

Phase 2 deviations from the original plan text: sentence count is 300+100 (plan suggested ~150 pairs); text source is the Bitext dataset rather than one LLM generation pass; noise is synthetic rather than ESC-50/iNoise downloads. All three are recorded in commit `aac617d` and above.

## Phase 3 — STU model, training, evaluation (done; gate FAIL)

Full detail: `docs/PHASE3_HANDOFF.md`. This section is the summary.

### Pre-registration (Step 0, before any model code)

Committed first (`75d11d9`): gates frozen in SPEC §12 — premature-commit ≤ 0.05 @900 ms, END recall ≥ 0.80 @900 ms, reported-only F1 0.85 synthetic / 0.70 real. Seed 42, `data/splits.json` frozen. **These numbers must not be edited retroactively.**

### Model (Steps 1–2)

`src/model/stu.py`: `hankel_filters` (top-24 eigenvectors of the Hankel matrix, σ^0.25 scaling), `causal_fft_conv` (rfft/irfft, zero-padded 2L), two `STULayer`s (24→32, 32→32), linear input (43→24) and head (32→4). Verified in `tests/test_stu.py`: loop-oracle conv test (atol 1e-5), causality (atol 1e-6), `phi` is a buffer not a parameter, gradients flow, **params exactly 45,124**. GRU baseline `src/model/gru.py`: unidirectional, H=102, 45,394 params.

### Training / eval / calibration (Steps 3–7)

Both models: AdamW 2e-3, wd 1e-4, cosine 30 epochs, batch 128, seed 42, checkpoint on **validation END F1 only** (`src/model/train.py`, `losses.py`). Best val END F1: STU **0.8883**, GRU **0.8873**. Eval (`src/model/eval_frames.py` → `eval/results/phase3.json`, `docs/prob_timeline.png`): per-class metrics + segment metrics at 300/500/700/900/1200 ms. Benchmark (`scripts/benchmark_stu.py`): STU median **1.4319 ms**/window, GRU 3.2270 ms, 1 thread. Gatekeeper grid (`scripts/tune_gatekeeper.py`, validation only): no (τ, n) met both gates; frozen τ=0.7, n=5, barge-in 0.5 in `configs/default.yaml`.

### Gate outcome: FAIL (stated plainly)

Synthetic test @900 ms: STU premature **0.2857** (gate ≤ 0.05), recall 0.8571 (passes). Main failure mode: THINKING_PAUSE frames classified as END_OF_TURN (F1 0.2993; 764/946 confused). Fallback in force per plan Step 8: **STU as noise/barge-in gate, text rules + merge window for pauses.** Known v1 weaknesses (full list in `docs/PHASE3_RESULTS.md`): only 4 synthetic voices, test = 1 held-out voice with 14+14 segments, frame-based training proxy weaker than segment metric, amortised feature-time measurement, no real eval.

---

## 4. Repo map (what an agent needs)

```
SPEC.md                       design + frozen gates (§12) — do not edit gate numbers
IMPLEMENTATION_PLAN.md        phase plan; Phase 3 status block near end of Phase 3 section
README.md                     overview + Phase 3 measured-results table
docs/PHASE3_HANDOFF.md        Phase 3 detail, deviations, reproduce commands
docs/PHASE3_RESULTS.md        versioned results log (append v2, never rewrite v1)
docs/PROJECT_CONTEXT_PHASE1_TO_3.md   this file
configs/default.yaml          frozen gatekeeper config (τ=0.7, n=5, barge 0.5) — do not retune on test
src/gnani/                    Prisma STT stream, Timbre TTS, API cache
src/audio/                    causal features, telephony sim, Silero VAD
src/data/                     sentences, synthesis, augment, splits, dataset
src/model/                    STU, GRU, losses, train, eval_frames
src/control/                  pace, text rules, lexicon DB (Phase 4 gatekeeper builds on these)
scripts/verify_phase1.py      regenerates Phase 1 live evidence
scripts/benchmark_stu.py      latency benchmark (prints measured values only)
scripts/tune_gatekeeper.py    validation-only calibration
eval/phase1_logs/             Phase 1 live STT evidence (JSON + wav)
eval/results/phase3.json      machine-readable Phase 3 results; real = "pending recording"
checkpoints/                  best.pt (STU), gru_best.pt — chosen by val END F1 only
logs/train_stu.csv, train_gru.csv   per-epoch train loss, val END F1, premature proxy, lr
data/splits.json, feat_stats.json   frozen split + F0 stats (seed 42)
data/real/                    README (recording spec) + labels.csv (header only)
tests/                        test_stu, test_labels, test_features_causal, test_features, test_vad, test_control
```

Reproduce v1:

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe -m pytest tests/test_stu.py tests/test_features_causal.py tests/test_labels.py -q   # 12 passed
.venv/Scripts/python.exe -m src.model.train --model stu
.venv/Scripts/python.exe -m src.model.train --model gru
.venv/Scripts/python.exe -m src.model.eval_frames
.venv/Scripts/python.exe scripts/benchmark_stu.py
```

## 5. Rules for whoever continues (binding)

1. **Do not edit the frozen gates** in SPEC §12. A new experiment gets a new pre-registered section and a new results version (v2 in `docs/PHASE3_RESULTS.md`), committed *before* training.
2. **Never tune on test or real data.** Thresholds come from validation only; test/real are evaluated once, after freezing.
3. **Do not invent real clips or labels.** `data/real/` is recorded by a human per its README.
4. **Report measured numbers only.** Every metric sentence must trace to `eval/results/*.json`, `logs/*.csv`, or a script's printed output.
5. **No SpectFormer / transformer swap.** The STU is the project's architecture by plan; a GRU comparison already exists. Changing architecture = new pre-registered experiment.
6. **Do not touch `.gitignore` or untrack data/checkpoints/logs** unless the owner explicitly asks (private repo; hygiene cleanup is the owner's later task).
7. Features must stay causal; splits must stay sentence- and voice-disjoint; new voices go to exactly one split.

## 6. Open items, in order

| # | Item | Owner type |
|---|---|---|
| 1 | Record 25–30 real phone clips, fill `data/real/labels.csv` | Human |
| 2 | Run real-set evaluation (extend real path in `eval_frames.py`), log as v2 results | Agent, after #1 |
| 3 | Phase 3 v2 improvement attempt (more voices ≥8 with ≥2 per split, real ESC-50/iNoise hard negatives if downloadable, THINKING_PAUSE-focused training) under a new pre-registration | Agent |
| 4 | Phase 4: gatekeeper state machine (`src/control/gatekeeper.py`), FastAPI server + UI, scenario mode (plan Phase 4) | Agent |
| 5 | Phase 5: B0/B1/VaniSTU system comparison, figure, demo, submission | Agent + human |
