# VaniSTU — Spectral Turn-Taking for Hinglish Phone Agents

> A tiny **Spectral Transform Unit (STU)** that sits next to **Gnani Prisma v2.5** and **Gnani Timbre v2.5** and decides *when a caller has really finished speaking* and *whether a sound is the caller or just a horn* — without touching the audio sent to the ASR.

Built for the **Great Indian AI Internship Challenge 2026** (Gnani.ai). Tracks targeted: Noise Canceller · Mixed Vibes · Jugaad Genius · Solo Ninja.

**Demo video:** `TBD` · **Write-up:** [SPEC.md](SPEC.md)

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

This repo implements a **two-layer STU-style spectral-filtering classifier** (K = 24 filters, L = 150 frames). It is *not* the full hybrid Flash STU with sliding-window attention.

## Architecture

```
Mic / scenario audio (8 kHz)
   ├─► 1024-byte frames, real-time ─► Gnani Prisma v2.5 (STT)   ──► transcripts / events
   └─► features @50 Hz ─► VaniSTU ─► Duplex Gatekeeper ──► commit · hold · fire LLM · allow/block barge-in
                                                             │
                                          LLM (Qwen2.5 via Ollama) ─► Gnani Timbre v2.5 (TTS, speed 0.85–1.15)
```

## Gnani models used

| Component | Model |
|---|---|
| Speech-to-text | **Gnani Prisma v2.5** (realtime WebSocket, 8 kHz) |
| Text-to-speech | **Gnani Timbre v2.5** (SSE, `language=hi-en`, `speed`) |

## Results

All values below are produced by `eval/` and `scripts/benchmark_stu.py`. **They are placeholders until the Phase 5 run.**

| System | Premature cut-off ↓ | Median added latency ↓ | False barge-in ↓ |
|---|---|---|---|
| B0 — Prisma default (500 ms) + Silero VAD | TBD | TBD | TBD |
| B1 — Prisma 1500 ms, no STU | TBD | TBD | TBD |
| **VaniSTU** | TBD | TBD | TBD |

| STU | Value |
|---|---|
| Parameters | TBD |
| CPU latency per window (1 thread) | TBD |
| END-vs-PAUSE frame F1 (synthetic / real) | TBD / TBD |

## Phase 3 results (measured, from eval/results/phase3_final.json)

Produced by `src/model/eval_frames.py` across pre-registered seeds {42, 1, 2} on the frozen `configs/final.yaml` calibration ($\tau=0.6, n=2$, barge-in threshold 0.6) selected strictly on validation data. Validation selection did not meet the premature-commit gate: no configuration met both gates, and rule v2 achieved validation premature@900 = 0.1842 (above the ≤ 0.05 gate) at validation recall@900 = 0.8158. Evaluated on synthetic test split; real-speech performance is unmeasured (`data/real/` clips pending human recording).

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

**Fallback applies plainly:** VaniSTU operates as an acoustic noise and barge-in gate (0.6 speech barge-in threshold), with downstream text rules (lexicon/connective matching) and a 2.0-second merge window handling pauses. Real-speech performance is unmeasured until `data/real/` audio is recorded. SpectFormer is out of scope per IMPLEMENTATION_PLAN Phase 3.

![tradeoff](docs/tradeoff.png) <!-- generated by eval/make_figure.py -->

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
python eval/run_systems.py && python eval/make_figure.py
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
eval/           baselines B0/B1, metrics, figure
```

## Honest limitations

- Training speech is synthetic; the real-recording test set is small (~25–30 clips from one speaker).
- The end-of-turn text rule is a hand-written list of Hinglish connectives, not a language model.
- The pace controller is a simple words-per-second heuristic.
- Barge-in in live-mic mode assumes headphones (no acoustic echo cancellation beyond the browser's).
- Gnani APIs are third-party hosted services; latency depends on network and load.

## Acknowledgements

Gnani.ai for Prisma and Timbre; Liu et al. for Flash STU; Hazan et al. for Spectral Filtering; Silero VAD; iNoise and ESC-50 datasets.

## License

MIT (code). Datasets and Gnani APIs are subject to their own terms.
