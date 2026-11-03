# VaniSTU — Implementation Plan (5 days, solo)

Published deadline for the Great Indian AI Internship Challenge is 10 Nov 2026, 11:59 PM IST — **confirm on gnani.ai/internship**. This plan assumes 5 working days with a built-in buffer. If you have more time, spend it on the stretch items in Phase 6.

**Rules of the plan**

- Every phase ends with a checkable exit criterion. Do not start the next phase without it.
- Priorities: **P0** = submission fails without it · **P1** = strongly improves it · **P2** = only if time remains.
- Never hard-code a metric into the UI or README. Measure it.

---

## Phase 0 — Setup (≈2 h, start of Day 1)

- [ ] Python 3.10+, venv; `pip install torch torchaudio librosa soundfile numpy scipy edge-tts websockets httpx fastapi uvicorn silero-vad noisereduce pytest`
- [ ] `GNANI_API_KEY` from app.gnani.ai/voice → `.env` (never commit)
- [ ] Ollama + `qwen2.5:3b-instruct` (or `1.5b` if the GPU is tight); or choose an API LLM
- [ ] Repo skeleton (below), `git init`, `.gitignore` (data/, checkpoints/, .env)

```
vanistu/
  README.md  SPEC.md  IMPLEMENTATION_PLAN.md
  configs/default.yaml
  data/            (gitignored)  sentences.jsonl, wav/, labels/, real/
  src/
    gnani/stt_stream.py  gnani/tts_client.py
    audio/features.py  audio/telephony.py
    data/make_sentences.py  data/synthesize.py  data/augment.py  data/dataset.py
    model/stu.py  model/train.py  model/eval_frames.py
    control/gatekeeper.py  control/pace.py  control/text_rules.py
    server/app.py  server/static/index.html
  eval/run_systems.py  eval/metrics.py  eval/make_figure.py
  tests/test_stu.py  tests/test_labels.py
  scripts/benchmark_stu.py
```

**Exit:** `python -c "import torch, librosa, edge_tts"` works; `.env` loads.

---

## Phase 1 — Gnani plumbing and baseline (Day 1) — P0

**Goal:** prove every external dependency works at 8 kHz before building anything on top.

1. `stt_stream.py`: raw `websockets` client.
   - Headers: `x-api-key-id`, `language_code`, `x-sample-rate: 8000`, `x-vad-threshold: 0.7`, `x-min-speech-ms: 200`, `x-min-silence-ms` (parameter).
   - Re-buffer arbitrary PCM into **exactly 1024-byte frames**, send every **64 ms**.
   - Expose async callbacks for `speech_start`, `processing`, `transcript`, `error`; record wall-clock arrival times.
2. **Language decision:** record 3–4 Hinglish clips on your phone; run through `en-IN` and `hi-IN` (and optionally `prisma-v3.0` + `format=codemix`). Pick one; note the output script (decides the text-rule word list).
3. **`commit` test (critical):** speak, pause 1 s, then send `{"type":"commit"}` while `x-min-silence-ms=1500`. Confirm a transcript arrives promptly. Record how long it takes.
4. **Splitting demo (your motivating evidence):** same clip with a 0.9 s pause at `x-min-silence-ms=500` vs `1500`. Save both transcript logs — they go in the README.
5. `tts_client.py`: SSE call to Timbre v2.5 with `language="hi-en"`, `voice="Poorvi"`, `speed` at 0.85 / 1.0 / 1.15. Confirm audible difference; measure time-to-first-chunk. Test whether the WebSocket accepts `speed` (optional).
6. Baseline helper: Silero VAD wrapper (8 kHz) returning speech/non-speech per 32 ms.

**Exit:** logged evidence that (a) 0.9 s pause splits at 500 ms and not at 1500 ms, (b) `commit` works (or fallback chosen), (c) Timbre `speed` works, (d) language/model chosen.

**If `commit` fails:** switch design to long timeout + text-rule + merge window; STU becomes mainly the barge-in/noise gate. Update SPEC §2 accordingly.

---

## Phase 2 — Data and features (Day 2) — P0

1. **Sentences** (`make_sentences.py`): generate once with an LLM, store `data/sentences.jsonl`. Suggested prompt:

   > Generate 150 JSON lines for Indian customer-support calls in natural Hinglish (Latin script). Each: `{"a": "...", "b": "..."}` where `a` is an incomplete first part ending mid-thought (end ~half with a connective like *aur, ki, toh, matlab, lekin* and a few with a filler like *umm*), and `b` completes the sentence. Topics: refunds, EMI, delivery, SIM/recharge, bank cards, appointments. 5–10 words each part. No names, phone numbers or personal data.

   Also produce ~100 single-clause complete utterances, half of them questions. Optionally template-expand if you want more variety.
2. **Synthesis** (`synthesize.py`): `edge-tts`, 4–6 voices (list with `edge-tts --list-voices`), rate ±15 %. Trim leading/trailing silence by energy threshold **before** stitching.
3. **Stitching + labels:** A + pause U(0.4,1.4) + B + final silence U(0.5,1.5); write frame labels at 50 Hz using the 4-class scheme (SPEC §8: first 150 ms of trailing silence stay `SPEECH`).
4. **Telephony sim** (`telephony.py`): 8 kHz, 300–3400 Hz band-pass, µ-law round trip, random gain.
5. **Noise:** download iNoise (street/autorickshaw/railway) and ESC-50 (car horn, dog, siren). Overlay at SNR 5–15 dB; add transient horns at random times, including inside pauses; create "agent speaking" clips (silent user channel + noise bursts → label `NON_SPEECH`).
6. **Features** (`features.py`): 40 log-mel + log-F0 (YIN) + voiced flag + log-RMS at 50 Hz → 43-dim; compute and save normalisation stats.
7. **Real test set:** record 25–30 phone clips (include ~10 with real background noise). Label timestamps (clause end, final end) in CSV. **Never train on these.**
8. `tests/test_labels.py`: assert label boundaries match known stitch times to ±1 frame; assert no label leakage between splits (split by sentence and voice).

**Exit:** `Dataset[0]` returns `(150×43 window, 10 last-frame labels)`; class histogram printed and sane (all four classes present); real-clip labels loaded.

---

## Phase 3: STU model, training, and evaluation (Day 3), P0

**Scope.** VaniSTU is a two-layer Hankel-filter model with causal FFT convolution, a STU-style simplification. It is not a transformer and not SpectFormer. SpectFormer and Scattering ViT are vision architectures and are out of scope. The STU lineage used is Spectral Filtering (arXiv 1711.00946) for the theory, Spectral SSMs (arXiv 2312.06837) for the layer structure, and Flash STU (arXiv 2409.10489, `hazan-lab/flash-stu`) as a reference only. Do not import Flash STU and do not copy its CUDA or Triton code.

### Step 0: Pre-registration (before any training, 30 min)

1. Commit the frozen data and `data/splits.json`. Record the seed.
2. Add these gate numbers to SPEC §12 and commit them before training starts:
   - **Premature-commit rate** on validation thinking pauses at the 900 ms silence point: ≤ 5%.
   - **END recall** on validation at the 900 ms point: ≥ 0.80.
   - **Reported (not gating alone):** synthetic END-vs-PAUSE F1 ≥ 0.85, real END-vs-PAUSE F1 ≥ 0.70.
3. Do not edit these after training starts.

### Step 1: `src/model/stu.py`

```python
import torch, torch.nn as nn, torch.nn.functional as F

def hankel_filters(L: int = 150, K: int = 24) -> torch.Tensor:
    """Return (K, L) fixed spectral filters, descending eigenvalue order."""
    i = torch.arange(1, L + 1, dtype=torch.float64)
    s = i[:, None] + i[None, :]
    Z = 2.0 / (s**3 - s)                          # symmetric, PSD
    evals, evecs = torch.linalg.eigh(Z)           # ascending
    idx = torch.argsort(evals, descending=True)[:K]
    evals = evals[idx].clamp_min(1e-12)
    evecs = evecs[:, idx]
    return (evecs * evals**0.25).T.float()        # (K, L)

def causal_fft_conv(x: torch.Tensor, phi: torch.Tensor) -> torch.Tensor:
    """x: (B, L, C), phi: (K, L). Returns (B, L, K, C) with
    y[b,t,k,c] = sum_{tau<=t} phi[k,tau] * x[b,t-tau,c]."""
    B, L, C = x.shape
    n = 2 * L                                     # linear, not circular
    X = torch.fft.rfft(x, n=n, dim=1)             # (B, F, C)
    P = torch.fft.rfft(phi, n=n, dim=1)           # (K, F)
    Y = torch.fft.irfft(X[:, None] * P[None, :, :, None], n=n, dim=2)  # (B, K, 2L, C)
    return Y[:, :, :L].permute(0, 2, 1, 3)        # (B, L, K, C)

class STULayer(nn.Module):
    def __init__(self, in_dim: int, out_dim: int, K: int = 24, L: int = 150):
        super().__init__()
        self.register_buffer("phi", hankel_filters(L, K))   # buffer, not parameter
        self.W = nn.Parameter(torch.randn(K, in_dim, out_dim) / (K * in_dim) ** 0.5)
        self.skip = nn.Linear(in_dim, out_dim) if in_dim != out_dim else nn.Identity()
        self.norm = nn.LayerNorm(out_dim)

    def forward(self, x):
        y = causal_fft_conv(x, self.phi)                     # (B, L, K, C)
        z = torch.einsum("blkc,kco->blo", y, self.W)
        return self.norm(F.gelu(z) + self.skip(x))

class VaniSTU(nn.Module):
    def __init__(self, in_dim: int = 43, K: int = 24, L: int = 150, n_classes: int = 4):
        super().__init__()
        self.inp = nn.Linear(in_dim, 24)
        self.s1 = STULayer(24, 32, K, L)
        self.s2 = STULayer(32, 32, K, L)
        self.head = nn.Linear(32, n_classes)

    def forward(self, x):                                    # (B, L, 43) -> (B, L, 4)
        return self.head(self.s2(self.s1(self.inp(x))))
```

Notes:
- The "24" input width and the "24" filter count are different things. Keep them separate in naming.
- Expected trainable parameters: inp 1,056 + s1 19,296 + s2 24,640 + head 132 = **45,124**. Quote only the value `benchmark_stu.py` prints.

### Step 2: `tests/test_stu.py`, mandatory

1. **Hankel matrix:** symmetric before truncation; eigenvalues sorted descending and positive after truncation.
2. **Filter shape and buffer:** `phi.shape == (24, 150)`. `"phi"` is absent from `named_parameters()` and present in `state_dict()`.
3. **Convolution oracle:** compare `causal_fft_conv` against a naive double loop with L=16, K=4, random inputs, `atol=1e-5`. The loop is the oracle. Add `F.conv1d` only as a secondary check after the loop passes, since flip and padding conventions are easy to get wrong.
4. **Causality:** for random `t0`, perturb `x[:, t0:]` and assert `out[:, :t0]` is unchanged (`atol=1e-6`).
5. **Shape and stability:** output `(B, 150, 4)`, no NaN or Inf.
6. **Gradients:** after one backward pass, `W`, `inp.weight` and `head.weight` have non-zero gradients.
7. **Eigenvector sign:** eigenvectors have sign ambiguity. Compare against Flash STU's filters, if extracted for cross-checking, using `|phi|` or a fixed sign convention. A sign flip is not a bug.

`pytest tests/test_stu.py -q` must pass before Step 3.

### Step 3: Train (`src/model/train.py`)

- AdamW, lr 2e-3, weight decay 1e-4, cosine schedule over 30 epochs, batch 128, fixed seed.
- Loss: class-weighted cross-entropy, weights from training frame counts, applied to `logits[:, -10:]` and `labels[:, -10:]`. Defined in `model/losses.py`.
- Each epoch, on validation only:
  - **END F1** = F1 of class 3 over frames whose label is 2 or 3.
  - Premature-commit proxy at 500 ms.
- **Checkpoint selection:** highest validation END F1. Nothing else.
- Log train loss, val END F1, and learning rate per epoch to `logs/train_stu.csv`.

### Step 4: GRU baseline (`src/model/gru.py`), P2, run now because it is cheap

- Causal unidirectional GRU, input 43, hidden **H = 102**, linear head to 4.
- Parameter count: PyTorch GRU = 3·(H·(43+H) + 2H), plus head 4H+4. At H=102 this is 44,982 + 412 = **45,394**, within about 0.6% of the STU's 45,124. Verify by counting in the script. Do not assume.
- Same data, splits, loop, seed, loss, and checkpoint rule as the STU.
- Output: `checkpoints/gru_best.pt`, `logs/train_gru.csv`.

### Step 5: Evaluation (`src/model/eval_frames.py`)

- Per-class precision, recall, F1, and confusion matrix on the synthetic test set and on the real clips, reported separately.
- END-vs-PAUSE metrics at silence durations 300, 500, 700, 900, and 1200 ms, sliced from labels.
- **Premature-commit rate:** given threshold τ and consecutive-frame count n, a commit is premature if the END decision fires inside a THINKING_PAUSE segment before that pause ends. Rate = premature pauses / total thinking pauses, per silence duration.
- **END recall at 900 ms:** fraction of true END events where the decision fires within the first 900 ms of silence.
- Probability timeline for one real clip, saved to `docs/prob_timeline.png`. Reused in the README and UI.
- Write all numbers to `eval/results/phase3.json`. The README reads from this file.

### Step 6: Benchmark (`scripts/benchmark_stu.py`)

```python
import time, statistics, torch
torch.set_num_threads(1)
model.eval()
x = torch.randn(1, 150, 43)
with torch.no_grad():
    for _ in range(100):                       # warm-up, excluded
        model(x)
    ts = []
    for _ in range(1000):
        t0 = time.perf_counter(); model(x); ts.append(time.perf_counter() - t0)
ts_sorted = sorted(ts)
print("median ms:", statistics.median(ts) * 1e3, "p90 ms:", ts_sorted[900] * 1e3)
```

Also print:
- Trainable parameter count for both STU and GRU, and the filter buffer size in elements.
- Feature-extraction time per 20 ms hop.
- Controller total: `T_total = T_feature + T_STU + T_gatekeeper`, all on one thread.

Target: finish inside the 20 ms hop. Report the measured number even if it misses.

### Step 7: Gatekeeper calibration (validation only)

- `scripts/tune_gatekeeper.py` grid-searches τ ∈ {0.5, 0.6, 0.7, 0.8, 0.9}, n ∈ {2, 3, 5}, and the barge-in threshold on the horn and agent-speaking validation clips.
- Select the configuration that meets the pre-registered premature-commit and recall targets. Break ties by lower median latency.
- Write it to `configs/default.yaml` and freeze. Do not edit after the test run.

### Step 8: The gate (end of Day 3)

- Run each frozen checkpoint once on the synthetic test set and once on the real clips.
- Apply the pre-registered criteria from Step 0. Do not change them.
- **Pass:** proceed to Phase 4.
- **Fail:** spend at most 3 hours on more voices and rates, more hard negatives, and real-like augmentation. Then re-run Steps 3–8 once. If it still fails, use the STU as a noise and barge-in gate, with text rules and a merge window for pauses. Report the outcome honestly in the README.

### Phase 3 exit checklist

- [ ] `pytest tests/test_stu.py tests/test_features_causal.py tests/test_labels.py` passes
- [ ] Splits file and gate numbers committed before training
- [ ] Training log exists; best checkpoint chosen by validation END F1 only
- [ ] `eval/results/phase3.json` has synthetic and real per-class metrics and the per-duration premature-commit table
- [ ] `docs/prob_timeline.png` generated
- [ ] `benchmark_stu.py` output: parameters (STU and GRU), buffer size, median and p90 latency, feature time
- [ ] GRU baseline reported at matched width
- [ ] Gatekeeper config frozen in `configs/default.yaml`
- [ ] Gate outcome recorded (pass or fallback), stated honestly

**Agent instruction for Phase 3:** Use `hankel_filters`, `causal_fft_conv`, `STULayer`, and `VaniSTU` exactly as specified in Step 1. Verify the convolution against the loop oracle before any training. Keep all features causal. Checkpoint on validation END F1 only. Do not change pre-registered gates after training starts. Do not tune on test data.

### Phase 3 status — v1 baseline (2026-11-03, branch `phase3/vanistu-stu`)

Implemented and measured. Full handoff: `docs/PHASE3_HANDOFF.md`. Numbers log: `docs/PHASE3_RESULTS.md`, machine results: `eval/results/phase3.json`.

- Steps 0–7 done: gates pre-registered in SPEC §12 before training; STU + GRU trained (seed 42); eval, benchmark, validation-only gatekeeper calibration run.
- **Gate: FAIL.** Synthetic test premature-commit @900 ms = 0.2857 (gate ≤ 0.05); END recall @900 ms = 0.8571 (gate ≥ 0.80). No validation (τ, n) grid point met both gates. Fallback in force: STU as noise/barge-in gate, text rules + merge window for pauses.
- Real-clip evaluation **not done**: `data/real/labels.csv` has header only, pending human recording. No real-speech claim is made.
- Frozen for v1 and not to be edited retroactively: SPEC §12 gate numbers, `configs/default.yaml` (τ=0.7, n=5, barge-in 0.5, validation-calibrated).
- Next work (real data, by collaborators): record 25–30 real clips per `data/real/README.md`, label `data/real/labels.csv`, re-run `src/model/eval_frames.py` real path, add new results as v2 in `docs/PHASE3_RESULTS.md`. Do not retune on test or real data.
---

## Phase 4 — Gatekeeper, server, UI (Day 4) — P0

1. `text_rules.py`: connective/filler list loaded from config (Latin and, if relevant, Devanagari).
2. `pace.py`: words-per-second from transcript + `audio_duration_ms`; `speed = clip(wps/WPS_REF, 0.85, 1.15)`; calibrate `WPS_REF` as the median over your own clips.
3. `gatekeeper.py`: the state machine in SPEC §10 as a pure, unit-testable class fed with events (`stu_probs`, `transcript`, `speech_start`, `agent_audio_started`, …) emitting actions (`commit`, `fire_llm(text)`, `interrupt_tts`, `hold`). Unit-test with scripted event sequences (pause → resume → merge; horn during agent speech → no interrupt; question-final → commit).
4. `server/app.py`: FastAPI `/ws/call`
   - receives 8 kHz PCM; fans out to Prisma (1024-byte frames, real-time pace) and the feature/STU ring buffer;
   - runs STU every 20 ms hop; drives the gatekeeper; calls LLM then Timbre SSE; streams agent audio back;
   - emits telemetry JSON (probabilities, per-filter activations, state, timings) at ≥10 Hz.
5. **Scenario mode (P0):** pre-recorded clips (horn during agent speech, 1.1 s pause, fast caller) streamed through the same backend, so the demo is deterministic. Live mic (headphones) is **P1**.
6. `static/index.html` (single page, no build step): two columns — **Baseline (B0)** and **VaniSTU** — plus preset buttons, a canvas of filter activations, three probability bars, transcript panes, and a badge that shows **measured** values only (STU ms, speed applied, turn latency).
7. LLM: short Hinglish replies (system prompt: ≤ 2 sentences, no numerals — spell amounts in words, plain punctuation).

**Exit:** all three scenarios run end to end; B0 visibly fails and VaniSTU succeeds on at least two of them; telemetry matches what the logs say.

---

## Phase 5 — Evaluation run, demo, submission (Day 5) — P0

1. `eval/run_systems.py`: for B0, B1, VaniSTU stream each test clip in real time through Prisma, log: fire times, fired text, interrupt decisions. Keep concurrency at 1–2.
2. `eval/metrics.py` + `make_figure.py`: premature cut-off rate, added latency (median/p90), false barge-in rate, true barge-in recall. Produce **one figure**: cut-off rate vs median latency for B0, B1, VaniSTU, plus a results table.
3. P1: noisy vs denoised WER/CER on ~60 clips via Prisma REST (≤ 30 s clips).
4. Fill README result tables with the measured values; delete any claim you could not measure.
5. Record the 60-second demo (screen capture): problem in 5 s, B0 failing in 15 s, VaniSTU succeeding in 25 s, one results figure in 10 s, close with stack names in 5 s.
6. Write the short "how I built it" text from SPEC; list **every Gnani model used by name** (Prisma v2.5 for STT, Timbre v2.5 for TTS).
7. Tag a release, verify a fresh clone runs the scenario mode from the README quickstart, submit.

**Exit:** public repo, public demo link, submission form completed with time to spare (target: ≥ 6 h before the cut-off).

---

## Phase 6 — Stretch (only if ahead)

- GRU/CNN ablation table (if not done).
- Live-mic mode with headphones and echo handling.
- Prisma v3.0 comparison (`codemix`/`transliterate`) for the text rule.
- Tamil/regional code-switch example (Tanglish) for the Mixed Vibes angle.
- Timbre v3.0 audio tags (`<pauses>`) for more natural pacing.

---

## Daily time budget (approx.)

| Day | Focus | Hours |
|---|---|---|
| 1 | Phase 0 + 1 | 7–8 |
| 2 | Phase 2 | 7–8 |
| 3 | Phase 3 | 7–8 |
| 4 | Phase 4 | 8–9 |
| 5 | Phase 5 | 7–8 |

## Cut list (drop in this order if behind)

1. Live-mic mode → scenario mode only
2. Filter-activation canvas → keep the three probability bars only
3. WER/denoise experiment
4. GRU ablation
5. Fancy UI styling

**Never cut:** Gnani smoke tests, the real-recording test set, baselines B0/B1, the measured-numbers rule, the README.

## Submission checklist

- [ ] Repo public, `.env` not committed, README quickstart verified on a clean clone
- [ ] Models named: Gnani Prisma v2.5, Gnani Timbre v2.5
- [ ] All numbers in README/video were measured by `eval/` or `scripts/benchmark_stu.py`
- [ ] Demo video public (≈60 s) and link works logged-out
- [ ] Limitations section present
- [ ] Submitted ≥ 6 h before the deadline
