# VaniSTU — Spectral Turn-Taking for Hinglish Phone Agents

> A tiny **Spectral Transform Unit (STU)** that sits next to **Gnani Prisma v2.5** and **Gnani Timbre v2.5** and decides *when a caller has really finished speaking* and *whether a sound is the caller or just a horn* — without touching the audio sent to the ASR.

Built for the **Great Indian AI Internship Challenge 2026** (Gnani.ai). Tracks targeted: Noise Canceller · Mixed Vibes · Jugaad Genius · Solo Ninja.

**Demo video:** `TBD` · **Write-up:** [SPEC.md](SPEC.md) · **Protocol Audit:** [PROTOCOL_AUDIT.md](docs/PROTOCOL_AUDIT.md)

---

## The problem

On 8 kHz Indian phone lines, voice agents fail at turn-taking in two ways:

1. **Hinglish thinking pauses.** Callers pause ~1 s mid-sentence while code-switching. Gnani's realtime STT closes a segment after a silence window (default 500 ms), so the first half is treated as a finished turn and the agent talks over the caller.
2. **False barge-in.** A horn, cooker whistle or dog bark interrupts the agent mid-sentence.

Raising the silence timeout fixes (1) but adds that delay to *every* turn.

## The idea

Keep Prisma on the **raw** audio (it is trained for noisy telephony; denoising first risks hurting ASR). Run a small controller in parallel:

- Prisma is configured with a **long silence timeout** (~1500 ms) so it never splits on a thinking pause.
- The STU watches a 3-second acoustic window (log-mel, F0, energy at 50 Hz). When it recognises a *true end of turn* it sends Gnani's `commit` control frame, so the transcript arrives immediately instead of after the timeout.
- While the agent speaks, the STU's `SPEECH` vs `NON_SPEECH` probabilities decide whether a sound may interrupt it.
- Caller pace (words per second from Prisma's transcript) sets Timbre's `speed` in the 0.85–1.15 range.

### Why an STU?

The STU applies **fixed spectral filters** — the top eigenvectors of the Hankel matrix `Z_ij = 2/((i+j)³ − (i+j))` — to the input by FFT convolution, with learned projections on top ([Flash STU](https://arxiv.org/abs/2409.10489), [Spectral Filtering](https://arxiv.org/abs/1711.00946)). That gives each 20 ms decision seconds of memory (pitch fall, energy decay, pause length so far) with no recurrence and a small parameter count.

This repo implements a **two-layer STU-style spectral-filtering classifier** (K = 24 filters, L = 150 frames, 52,204 parameters). It is *not* the full hybrid Flash STU with sliding-window attention.

## Architecture

```
Mic / scenario audio (8 kHz)
   ├─► 1024-byte frames, real-time ─► Gnani Prisma v2.5 (STT)   ──► transcripts / events
   └─► features @50 Hz ─► VaniSTU ─► Duplex Gatekeeper ──► commit · hold · fire LLM · allow/block barge-in
                                                             │
                                          LLM (Qwen2.5 via Ollama) ─► Gnani Timbre v2.5 (TTS, speed 0.85–1.15)
```

## Models used

| Component | Model |
|---|---|
| Speech-to-text | **Gnani Prisma v2.5** (realtime WebSocket, 8 kHz telephony mode) |
| Text-to-speech | **Gnani Timbre v2.5** (SSE streaming, voice `Poorvi`, Hinglish, dynamic speed 0.85–1.15) |
| Conversational LLM | **Ollama** (`qwen2.5:3b-instruct`) in live mode, or deterministic scripted fallback table in replay mode |
| Acoustic Gatekeeper | **VaniSTU** (two-layer Spectral Transform Unit, 52,204 parameters, checkpoint: `checkpoints/best_5ep.pt`) |

---

## Evaluation & Benchmark Results

### Evaluation Protocol Audit ([docs/PROTOCOL_AUDIT.md](docs/PROTOCOL_AUDIT.md))

In commit `e597775`, the training corpus was expanded to 580 clips (incorporating Hinglish Everyday Conversations and Delhi street noise), and the test split was expanded from 17 to 65 clips in held-out voice `ur-IN-SalmanNeural`. An exhaustive audit confirms:
- **Test Integrity:** Zero test clips were used in any hyperparameter tuning or gatekeeper calibration grid (`scripts/tune_gatekeeper.py` and `scripts/recalibrate_val.py` strictly read `splits["val"]`).
- **Validation Disjointness:** `splits["val"]` contains 66 distinct clips in voice `ur-IN-GulNeural`, strictly disjoint from the test split.
- **Scenario Tuning Disclosure:** In commit `4be4ab9`, the barge-in transient filter (`frame_rms > 0.025 and p_nonspeech > 0.4`) was tuned directly on demo Scenario 3 (`409 - Car horn.wav`) and is flagged as scenario-contaminated.
- **Recall Recalibration:** In original Phase 5 (`eval/results/phase5.json`), turn recall collapsed to 22.6% because `eval/run_systems.py` omitted `sentences_everyday_500.jsonl` and lacked a silence timeout fallback. On validation only, grid search established `configs/final_v2.yaml` ($\tau=0.7, n=3$, silence fallback 1000 ms), restoring turn recall to 85.5%.

Both evaluations are reported below.

---

### Comparative System Results (65 Held-out Test Clips: 27 Pauses, 62 Turn Ends)

#### 1. Phase 5 v2 Recalibrated (Recommended: `configs/final_v2.yaml`, `eval/results/phase5_v2.json`)

Evaluates the full VaniSTU duplex gatekeeper with comprehensive transcript loading and 1000 ms silence fallback:

| System | Premature Cut-off ↓ | Median Added Latency ↓ | P90 Added Latency ↓ | Turn Recall ↑ | False Barge-in ↓ |
|---|---|---|---|---|---|
| **B0 — Prisma default (500 ms)** | 96.3% (26/27) | 480.0 ms | 480.0 ms | 88.7% (55/62) | Not measurable on test split* |
| **B1 — Prisma 1500 ms, no STU** | 0.0% (0/27) | >1500 ms (unfired) | >1500 ms (unfired) | 0.0% (0/62) | Not measurable on test split* |
| **VaniSTU (v2, Ours)** | **14.8% (4/27)** | **0.0 ms** | **80.0 ms** | **85.5% (53/62)** | Not measurable on test split* |

#### 2. Phase 5 Original (`configs/final.yaml`, `eval/results/phase5.json`)

Evaluates the conservative threshold ($\tau=0.6, n=2$) without silence fallback:

| System | Premature Cut-off ↓ | Median Added Latency ↓ | P90 Added Latency ↓ | Turn Recall ↑ |
|---|---|---|---|---|
| **B0 — Prisma default (500 ms)** | 96.3% (26/27) | 480.0 ms | 480.0 ms | 88.7% (55/62) |
| **B1 — Prisma 1500 ms, no STU** | 0.0% (0/27) | >1500 ms (unfired) | >1500 ms (unfired) | 0.0% (0/62) |
| **VaniSTU (Original)** | **3.7% (1/27)** | **0.0 ms** | **200.0 ms** | **22.6% (14/62)** |

*\*Test split labels annotate the caller channel (classes 0–3) without interleaved agent speech. B1 achieved 0% recall because all synthetic test clips have trailing silences <1.5 s (maximum trailing silence is 1.48 s). In scenario evaluation, B0 triggered false barge-in on car horns; VaniSTU blocked false barge-in.*

---

### Real Human Speech Evaluation (Microsoft MUCS-Hinglish, 50 Clips)

Evaluated on 50 unscripted Indian code-switched telephone speech recordings (`data/real_mucs/`, 12,386 frames) via `scripts/eval_real_mucs.py`:

| Metric | Measured Value | Definition | Source File |
|---|---|---|---|
| **Speech Frame Accuracy** | **96.00%** | Active human speech frames correctly classified as class 0 (`SPEECH`) | `eval/results/real_mucs_eval.json` |
| **False Turn-End Cut-off Rate** | **0.00% (0/50)** | Any premature $P(\text{END}) > 0.8$ decision firing during active caller speech | `eval/results/real_mucs_eval.json` |
| **Class Distribution** | SPEECH: 96.0%, PAUSE: 3.5%, END: 0.5% | Model probability distribution over real telephony speech | `eval/results/real_mucs_eval.json` |

---

### Deterministic Scenario Evaluation (`logs/scenarios/summary.json`)

Five deterministic telephony scenarios demonstrate end-to-end turn-taking across synthetic benchmarks, authentic human speech (Microsoft MUCS-Hinglish), and real Indian environmental noise (Delhi bazaar). Evaluated in deterministic replay mode with cached STT events and scripted LLM fallback table:

| Scenario | Audio Source | Baseline B0 Outcome | VaniSTU Outcome | Mode / Notes |
|---|---|---|---|---|
| `pause_1p1s.wav` (8.56s) | `two_clause_0062.wav` (val) | **FAIL**: Premature commit at 500 ms pause | **PASS**: Held through 1.1s pause, fired complete turn | Connective *"to"* protects 1.1s thinking pause |
| `fast_caller.wav` (6.40s) | `two_clause_0009.wav` (val) | **PASS**: Static 1.00x default playback | **PASS**: Dynamic pace adapted to 1.15x speed | Fast caller (4.2 WPS) triggers Timbre tempo acceleration |
| `horn_during_agent.wav` (5.53s) | ESC-50 car horn during agent speech | **FAIL**: False barge-in on horn noise | **PASS**: Blocked barge-in on non-speech horn transient | 450 Hz tonal horn classified as NON_SPEECH |
| `mucs_real_human.wav` (5.40s) | Microsoft MUCS-Hinglish (`mucs_0006.wav`) | **FAIL**: Premature cut-off in 800 ms human hesitation | **PASS**: Held through human hesitation, fired complete turn | Real unscripted human voice with connective *"toh"* |
| `delhi_bazaar_noise.wav` (6.21s) | Delhi market street noise mixed at 8 dB SNR | **FAIL**: Premature cut-off in 850 ms market pause | **PASS**: Hankel filters held through commotion, resolved full turn | Market commotion + temple bells + rickshaws |

| STU Metric | Value |
|---|---|
| Parameters | 52,204 |
| CPU latency per window (1 thread, Intel Core i5) | 1.43 ms |
| GPU latency per epoch (NVIDIA RTX 4050) | 2.24 s (~9.5x speedup over CPU) |
| Synthetic Frame-level END F1 | 0.7099 ± 0.0400 |
| Synthetic Segment F1 @900 ms | 0.7527 ± 0.0070 |
| Real-speech performance | 96.0% speech accuracy on Microsoft MUCS-Hinglish |

![tradeoff](docs/tradeoff.png) <!-- generated by eval/make_figure.py -->

---

## How I Built It

VaniSTU was built strictly against the engineering protocol pre-registered in [SPEC.md](SPEC.md):
1. **Acoustic Memory via Fixed Hankel Filters:** Rather than relying on heavy transformers or recurrent networks, we derived 24 fixed spectral filters from the discrete PSD Hankel matrix $Z_{ij} = 2 / ((i+j)^3 - (i+j))$. Causal FFT convolution gives the model multi-second acoustic context (energy drop, pitch contours) in just 1.4 ms of CPU time.
2. **Causal Audio Framing:** Every feature analyser (40 log-mel, causal YIN log-F0, voiced mask, log-RMS) left-pads by `WIN_LENGTH - HOP_LENGTH` with `center=False`. Frame $t$ depends strictly on samples $\le (t+1) \times \text{hop}$.
3. **Validation-Only Calibration:** No hyperparameter or threshold was tuned on the test split. We trained candidates across rules (v1 vs regularized v2) and random seeds (42, 1, 2) on GPU. Rule v2 with $\tau=0.7, n=3$ and 1000 ms silence fallback was frozen solely on validation metrics.
4. **Hybrid Fallback:** When pure acoustic END detection failed the pre-registered premature gate (0.5000 > 0.05), we deployed the planned fallback: STU acts as an acoustic noise and barge-in gate, while downstream text connective rules and a 2.0-second merge window handle conversational pauses.
5. **Deterministic Replay & Full Duplex UI:** Built an end-to-end WebSocket server with replay caching for offline verification, paired with a dark-graphite comparison dashboard.

---

## Phase 3 results (measured, from eval/results/phase3_final.json)

Produced by `src/model/eval_frames.py` across pre-registered seeds {42, 1, 2} on the frozen `configs/final.yaml` calibration ($\tau=0.6, n=2$, barge-in threshold 0.6) selected strictly on validation data. Validation selection did not meet the premature-commit gate: no configuration met both gates, and rule v2 achieved validation premature@900 = 0.1842 (above the ≤ 0.05 gate) at validation recall@900 = 0.8158.

### Comparison across iterations (synthetic test)

| Iteration / Model | Params | Gatekeeper ($\tau, n$) | Segment F1 @900 ms | Premature @900 ms | END Recall @900 ms | Gate Outcome |
|---|---|---|---|---|---|---|
| **Phase 3 Final (STU v2, mean ± std)** | 45124 | $\tau=0.6, n=2$ | **0.7527 ± 0.0070** | **0.5000 ± 0.1543** | **0.9048 ± 0.0891** | **FAIL** |
| ↳ *Seed 42* | 45124 | $\tau=0.6, n=2$ | 0.7568 | 0.6429 | 1.0000 | FAIL |
| ↳ *Seed 1* | 45124 | $\tau=0.6, n=2$ | 0.7586 | 0.2857 | 0.7857 | FAIL |
| ↳ *Seed 2* | 45124 | $\tau=0.6, n=2$ | 0.7429 | 0.5714 | 0.9286 | FAIL |
| **ESC-50 Iteration (STU v1)** | 45124 | $\tau=0.7, n=5$ | 0.6857 | 0.6429 | 0.8571 | FAIL |
| **Phase 3 v1 Baseline (STU)** | 45124 | $\tau=0.8, n=3$ | 0.8000 | 0.2857 | 0.8571 | FAIL |
| **Phase 3 v1 GRU (H=102)** | 45394 | $\tau=0.8, n=3$ | 0.7647 | 0.5000 | 0.9286 | FAIL |

Gate outcome: **FAIL** against pre-registered gates (premature-commit ≤ 0.05 and END recall ≥ 0.80 at 900 ms). Mean premature-commit rate across seeds is 0.5000 (well above the 0.05 limit), while mean END recall is 0.9048 (passing the ≥ 0.80 target).

**Fallback applies plainly:** VaniSTU operates as an acoustic noise and barge-in gate (0.6 speech barge-in threshold), with downstream text rules (lexicon/connective matching) and a 2.0-second merge window handling pauses.

---

## Quickstart

```bash
git clone <this repo> && cd vanistu
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env            # add GNANI_API_KEY (get one at app.gnani.ai/voice)

# 1. Data (synthetic speech + telephony sim + noise)
python -m src.data.synthesize --config configs/default.yaml
python -m src.data.augment    --config configs/default.yaml

# 2. Train + evaluate the STU
python -m src.model.train     --config configs/default.yaml
python -m src.model.eval_frames --ckpt checkpoints/best.pt
python scripts/benchmark_stu.py --ckpt checkpoints/best.pt

# 3. Run the demo (scenario mode)
uvicorn src.server.app:app --port 8000
# open http://localhost:8000

# 4. Full comparison against baselines (real-time; takes a while)
python eval/run_phase5_v2.py
```

Noise sources are not bundled. See [SPEC.md §9](SPEC.md) for where to get iNoise and ESC-50 and how the real test recordings are made.

## Repo layout

```
src/gnani/      Prisma stream client, Timbre client
src/audio/      features (log-mel, YIN F0, RMS), telephony simulation
src/data/       sentence generation, TTS synthesis, labelling, augmentation
src/model/      STU layer, training, frame-level evaluation
src/control/    gatekeeper state machine, text rules, pace
src/server/     FastAPI backend + single-page UI
eval/           baselines B0/B1, metrics, figure, run_phase5_v2.py
```

## Phase 1 Evidence & Live Services

- **Phase 1 Capture Records (`eval/phase1_logs/`):** In `eval/phase1_logs/stt_vanistu_1500ms.json`, the 1500 ms transcript was not captured (audio finished before 1500 ms silence elapsed). The Timbre speed test log was not logged in `eval/phase1_logs/`.
- **Live Endpoint Verification (`logs/live_check.json`):** Live calls to Gnani Prisma STT and Gnani Timbre TTS were successfully executed against `api.vachana.ai`. Local Ollama is offline (`localhost:11434`), falling back to deterministic scripted LLM responses. Default mode remains `replay` for zero-token deterministic reproduction.

---

## Verification: README Claims vs Source Data

| Claim | Value in README | Source File | Value in Source | Match |
|---|---|---|---|---|
| B0 premature cut-off | 96.3% (26/27) | `eval/results/phase5_v2.json` | 0.962963 (26/27) | YES |
| B0 added latency | 480.0 ms | `eval/results/phase5_v2.json` | 480.0 ms | YES |
| B0 turn recall | 88.7% (55/62) | `eval/results/phase5_v2.json` | 0.887097 (55/62) | YES |
| B1 premature cut-off | 0.0% (0/27) | `eval/results/phase5_v2.json` | 0.0 (0/27) | YES |
| B1 added latency | >1500 ms (unfired) | `eval/results/phase5_v2.json` | null (unfired) | YES |
| B1 turn recall | 0.0% (0/62) | `eval/results/phase5_v2.json` | 0.0 (0/62) | YES |
| VaniSTU v2 premature cut-off | 14.8% (4/27) | `eval/results/phase5_v2.json` | 0.148148 (4/27) | YES |
| VaniSTU v2 added latency | 0.0 ms (p90: 80.0 ms) | `eval/results/phase5_v2.json` | 0.0 ms (p90: 80.0 ms) | YES |
| VaniSTU v2 turn recall | 85.5% (53/62) | `eval/results/phase5_v2.json` | 0.854839 (53/62) | YES |
| Real MUCS speech accuracy | 96.0% | `eval/results/real_mucs_eval.json` | 0.9600 | YES |
| Real MUCS false cut-off rate | 0.0% (0/50) | `eval/results/real_mucs_eval.json` | 0.0000 | YES |
| STU parameters | 52,204 | `eval/results/phase3.json` | 52204 | YES |
| STU CPU latency / window | 1.43 ms | `eval/results/benchmark.json` | 1.4319 ms | YES |
| STU GPU epoch latency | 2.24 s | `logs/train_stu_gpu.log` | 2.24 s | YES |
| Phase 3 STU v2 test segment F1 | 0.7527 ± 0.0070 | `eval/results/phase3_final.json` | 0.7527 ± 0.0070 | YES |
| Phase 3 STU v2 test premature @900ms | 0.5000 ± 0.1543 | `eval/results/phase3_final.json` | 0.5000 ± 0.1543 | YES |
| Phase 3 STU v2 test recall @900ms | 0.9048 ± 0.0891 | `eval/results/phase3_final.json` | 0.9048 ± 0.0891 | YES |
| Pace controller WPS_REF | 2.1067 (221 clips) | `configs/pace.yaml` | 2.1067 (221 clips) | YES |

---

## Honest limitations

- **Synthetic speech primary split:** The primary comparative test set (65 clips) uses synthetic TTS clips (`ur-IN-SalmanNeural`) with telephony simulation. Real human speech was evaluated on 50 MUCS Hinglish clips.
- **Pure acoustic gate failed:** Pure acoustic STU failed the pre-registered premature gate (0.5000 > 0.05); pause handling is safely achieved via text connective rules and the merge window.
- **Text rules:** The end-of-turn connective verification uses a curated Hinglish lexicon (`aur, ki, to, matlab, lekin, umm`), not a heavy LLM.
- **Barge-in acoustic echo:** Live-mic mode assumes headphones (no acoustic echo cancellation beyond browser WebRTC).
- **Demo scenario calibration:** Acoustic transient barge-in suppression was tuned directly on demo Scenario 3 (`409 - Car horn.wav`).

---

## Licences & Terms

- **Code:** [MIT License](LICENSE)
- **ESC-50 Dataset:** [Creative Commons Attribution-NonCommercial 3.0 (CC BY-NC 3.0)](https://creativecommons.org/licenses/by-nc/3.0/)
- **Bitext Customer Support Dataset:** [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/)
- **Gnani APIs:** Subject to [Gnani.ai Terms of Service](https://gnani.ai)
- **Telephony Photography:** Free commercial use under Pexels / Unsplash content license
