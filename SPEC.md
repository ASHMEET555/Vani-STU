# VaniSTU — Technical Specification (v2)

**Spectral turn-taking controller for Hinglish telephony voice agents, built on Gnani Prisma v2.5 (STT) and Gnani Timbre v2.5 (TTS).**

Target tracks: Noise Canceller · Mixed Vibes · Jugaad Genius · Solo Ninja (also *Small Town, Big Build* if your college/city qualifies).

> Status of numbers: every latency, parameter-count and accuracy figure in this document is a **target or placeholder** until measured in Phase 5. Do not publish a number you have not measured.

---

## 1. Problem

Voice agents on 8 kHz Indian phone lines make two turn-taking mistakes that no amount of ASR accuracy fixes:

1. **Premature cut-off on Hinglish thinking pauses.** Callers pause 0.6–1.2 s mid-sentence while code-switching ("Bhaiya, mera refund status… *[0.9 s]* …abhi tak update nahi hua"). Gnani's realtime STT closes a segment after a configurable silence window (default 500 ms), so the first half is emitted as a finished turn and the agent starts talking over the caller.
2. **False barge-in on non-speech noise.** While the agent is speaking, a horn, cooker whistle or dog bark trips an energy/VAD detector and the agent cuts itself off.

(Optional third issue, handled heuristically: fixed TTS speed regardless of how fast the caller talks.)

## 2. Core idea

Do **not** denoise the audio. Send the raw 8 kHz stream to Prisma untouched (it is trained for noisy narrow-band telephony) and add an **out-of-band controller** that decides *when a turn has really ended* and *whether a sound is the user speaking*.

The controller's model is a **Spectral Transform Unit (STU)**: a sequence model whose temporal filters are *fixed* eigenvectors of a Hankel matrix, applied by FFT convolution. It gives each 20 ms decision a ~3-second acoustic memory (pitch contour, energy decay, pause length so far) at very low cost.

### Key insight about Gnani's API (verified in docs)

- Realtime STT returns **only final transcripts, one per VAD-closed segment**; there are no partial hypotheses.
- Segment closing is controlled by `x-min-silence-ms` (default 500, range 100–2000).
- A client control frame `{"type":"commit"}` closes the open utterance **immediately**.

Therefore VaniSTU **owns the endpointing decision**:

| Piece | Setting |
|---|---|
| Prisma silence timeout | **High** (≈1500 ms) so Prisma never splits on a thinking pause |
| STU says "true end-of-turn" | Backend sends `commit` → transcript arrives fast |
| STU says "thinking pause" | Do nothing; Prisma keeps the segment open |
| Safety net | If STU misses, Prisma's own 1500 ms timer still closes the turn |

This yields the headline result: **a latency-vs-premature-cutoff trade-off curve** where Prisma-default is fast but cuts people off, Prisma-with-long-timeout is safe but slow, and VaniSTU is both.

## 3. Does this contain an STU? — Yes

The STU is the central model. Specifically implemented (following Flash STU, arXiv 2409.10489, Eq. 1–2, and Spectral Filtering, arXiv 1711.00946):

- Fixed filters Φ₁…Φ_K = top-K eigenvectors of the Hankel matrix **Z_ij = 2 / ((i+j)³ − (i+j))**, i,j = 1…L (note: *not* 1/(i+j+1), which is the Hilbert matrix).
- Filters scaled by σ_k^{1/4} (σ_k = eigenvalue), stored as a non-trainable buffer.
- Causal convolution of the input sequence with each filter via `rfft` / `irfft` (zero-padded to 2L).
- Learned projection (M) over the K filter outputs, non-linearity, norm, residual.

What it is **not**: the full hybrid Flash STU (no sliding-window attention) and no autoregressive extras. Describe it honestly as *"a two-layer STU-style spectral-filtering classifier"*. The README must say so.

Parameters: L = 150 frames (3.0 s at 50 Hz), K = 24.

## 4. Architecture

```
Browser / scripted scenario
   │ 8 kHz PCM
   ▼
FastAPI backend (/ws/call)
   ├─► [re-buffer to 1024-byte frames, real-time cadence] ──► Gnani Prisma v2.5  wss://api.vachana.ai/stt/v3/stream
   │                                                              │ transcript / speech_start / processing events
   ├─► 20 ms feature extractor ─► 150-frame ring buffer ─► VaniSTU (4-class) ─┐
   │                                                                          ▼
   │                                                           Duplex Gatekeeper (state machine)
   │                                                            • commit Prisma on true EOT
   │                                                            • verify completeness (text rule) / merge
   │                                                            • allow or block barge-in
   │                                                            • compute pace → speed
   │                                                                          │ fire
   │                                                                          ▼
   │                                                      LLM (Qwen2.5 via Ollama, or any API)
   │                                                                          ▼
   └◄── audio ◄── Gnani Timbre v2.5 (SSE, `speed` 0.85–1.15, language `hi-en`)
   └──► telemetry (probabilities, filter activations, timings) ──► UI
```

## 5. Gnani integration (verified facts)

**STT** — `wss://api.vachana.ai/stt/v3/stream`

- Headers (set by backend; browsers cannot): `x-api-key-id`, `language_code`, `x-sample-rate: 8000`, `x-vad-threshold: 0.7`, `x-min-speech-ms: 200`, `x-min-silence-ms: 1500`, optional `model`.
- Audio: raw PCM s16le mono, **exactly 1024 bytes per frame** (512 samples = **64 ms at 8 kHz**), sent at **real-time cadence** (no bursting).
- Events: `connected`, `speech_start`, `processing`, `transcript` (`text`, `audio_duration_ms`, `latency`, `segment_index`, `is_final`), `error`.
- Limits: 15-minute session cap; idle timeout 60 s (`x-idle-timeout-sec`).
- Language: Prisma v2.5 takes one language code or `indic-auto`. For Hinglish in Latin script try `en-IN` (accepts English–Hindi mixed audio, outputs Latin). **Day-1 decision:** compare `en-IN`, `hi-IN`, and (optionally) `model=prisma-v3.0` with `format=codemix` on your own clips and pick the one whose output suits the text rule. The challenge names Prisma v2.5, so default to it.
- The Python SDK does not expose VAD headers → use raw `websockets`.

**TTS** — Timbre v2.5

- REST `POST https://api.vachana.ai/api/v1/tts/inference`, SSE `POST .../api/v1/tts/sse`, WebSocket `wss://api.vachana.ai/api/v1/tts`. Header `X-API-Key-ID`.
- Body: `text`, `voice` (e.g. `Poorvi` Hinglish, `Nalini`, `Kaveri`, `Deepak`), `model: "timbre-v2.5"`, `language: "hi-en"`, `speed` (0.85–1.15), `audio_config` (`sample_rate`, `container`, …).
- `speed` is documented for REST/SSE. **Verify** the WebSocket accepts it before using it; default to SSE.
- Format numbers/amounts as spoken words (see Gnani's input-formatting guide).

## 6. Feature extraction (8 kHz, 50 Hz frame rate)

| Feature | Detail |
|---|---|
| Log-mel | 40 bins, 0–4 kHz, win 40 ms (n_fft 512), hop 20 ms. (64 bins leaves empty filters at 8 kHz.) |
| Log-F0 | `librosa.yin` (fmin 70, fmax 400), win 40 ms; per-utterance mean-normalised |
| Voiced flag | From YIN confidence threshold |
| Log-RMS | Per frame |

→ `n_feat = 43`. Per-feature normalisation statistics computed on the train set and stored with the checkpoint.

## 7. Model

```python
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F

def hankel_filters(L=150, K=24):
    i = np.arange(1, L + 1, dtype=np.float64)
    s = i[:, None] + i[None, :]
    Z = 2.0 / (s**3 - s)                      # Hankel, PSD
    sigma, phi = np.linalg.eigh(Z)            # float64
    sigma, phi = sigma[::-1][:K], phi[:, ::-1][:, :K]
    phi = phi * sigma**0.25                   # (L, K)
    return torch.tensor(phi.T.copy(), dtype=torch.float32)   # (K, L)

class STULayer(nn.Module):
    def __init__(self, d_in, d_out, L=150, K=24):
        super().__init__()
        self.L, self.K = L, K
        self.register_buffer("phi_f", torch.fft.rfft(hankel_filters(L, K), n=2 * L))  # (K, L+1)
        self.mix = nn.Linear(d_in * K, d_out)
        self.norm = nn.LayerNorm(d_out)
        self.skip = nn.Linear(d_in, d_out)

    def forward(self, u):                      # (B, L, d_in)
        x = torch.fft.rfft(u.transpose(1, 2), n=2 * self.L)            # (B, d_in, L+1)
        y = torch.fft.irfft(x.unsqueeze(2) * self.phi_f, n=2 * self.L)[..., : self.L]  # causal
        y = y.permute(0, 3, 1, 2).reshape(u.size(0), self.L, -1)       # (B, L, d_in*K)
        return self.norm(F.gelu(self.mix(y)) + self.skip(u))

class VaniSTU(nn.Module):
    def __init__(self, n_feat=43, d=24, n_cls=4):
        super().__init__()
        self.inp = nn.Linear(n_feat, d)
        self.l1, self.l2 = STULayer(d, 32), STULayer(32, 32)
        self.head = nn.Linear(32, n_cls)
    def forward(self, u):                      # per-frame logits (B, L, 4)
        return self.head(self.l2(self.l1(self.inp(u))))
```

This is a reference sketch: write a unit test that (a) checks causality (changing future frames must not change earlier outputs), (b) checks FFT conv against `F.conv1d` on a random input.

Expected size: roughly 40–50 K parameters. **Report the exact count.** Serving uses the output at the **last frame** of the 150-frame window, recomputed every 20 ms hop.

## 8. Classes and labels

| ID | Class | Meaning | Gatekeeper action |
|---|---|---|---|
| 0 | `SPEECH` | User speaking (also the first 150 ms of any trailing silence — no decision yet) | Keep listening; allow barge-in if sustained |
| 1 | `NON_SPEECH` | Silence or noise event with no user speech | Block false barge-in |
| 2 | `THINKING_PAUSE` | Silence ≥150 ms after a clause that is followed by more speech | Do not commit |
| 3 | `END_OF_TURN` | Silence ≥150 ms after the final clause | Send `commit` |

Because labels come from the stitching script, each frame is labelled exactly by construction.

**Important label design points**

- End-of-turn is **not always a falling pitch**: ~30 % of final clauses should be questions ("…check kar sakte hain?") with rising pitch, otherwise the model learns a shortcut that fails on real calls.
- Vary the pause: thinking pause uniform 0.4–1.4 s; final silence uniform 0.5–1.5 s. Never use identical durations for classes 2 and 3.
- Add hard cases: noise burst **inside** a thinking pause (label stays 2); noise burst in otherwise silent frames (label 1); filler words ("umm", "matlab", "woh") at the end of clause A.
- Training windows: 150 frames, stride ~5 frames, loss on the **last 10 frames** (matches serving). Class-weighted cross-entropy.

## 9. Synthetic data pipeline (no downloads for speech)

1. **Text:** ~300 two-clause Hinglish support utterances (clause A incomplete, ends in a connective or filler; clause B completes it) plus ~100 single-clause complete utterances (half questions). Generate once with any LLM (prompt in `IMPLEMENTATION_PLAN.md`); keep as `data/sentences.jsonl`.
2. **Speech:** `edge-tts` with 4–6 Indian voices (check `edge-tts --list-voices` for `hi-IN` / `en-IN`), random rate ±15 %. Alternative: Timbre v2.5 itself (uses API credits).
3. **Stitch:** A + pause + B + final silence; record exact boundaries (trim TTS leading/trailing silence with an energy threshold first, otherwise boundaries are off by 100–300 ms).
4. **Telephony simulation:** resample to 8 kHz, 300–3400 Hz band-pass, µ-law encode/decode, random gain.
5. **Noise:** overlay at SNR 5–15 dB. Sources: iNoise (autorickshaw, bus, highway, railway station, street; IEEE DataPort, may need a free account), ESC-50 (car horn, dog, siren, train), optionally ARTPARK-IISc Vaani-Noise-Event-Dataset (Hugging Face). Add transient horns at random times, including during pauses and during "agent speaking" (silent user channel).
6. **Real test set:** record 25–30 clips of yourself on a phone (Hinglish, with real thinking pauses, a few with background noise). Label by timestamps (Audacity labels → CSV). **This is the evaluation that matters;** never train on it.

Splits: train 70 % / val 15 % / synthetic test 15 % **split by sentence and voice**, not by clip.

## 10. Duplex gatekeeper (state machine)

```
LISTENING ──(STU: P(END) > 0.8 for 3 frames)──► COMMIT_SENT ──(transcript)──► VERIFY
   ▲                                                                            │
   │                                            text ends in connective/filler? │
   │                                  yes: HOLD (merge window 2.0 s) ◄──────────┤
   │                                  no : FIRE LLM ───────────────────────────►│
   └────────── new speech_start within merge window → merge segments ◄─ HOLD
FIRE → LLM → TTS (AGENT_SPEAKING)
AGENT_SPEAKING: on audio-level trigger, interrupt only if mean P(SPEECH) over last 200 ms > 0.7
```

- **Thresholds** (0.8 / 3 frames / 0.7 / 200 ms) are starting values; tune on the validation set, then freeze before touching the real test set.
- **Text rule:** the final transcript token(s) in a small set of connectives/fillers (`aur, ki, ke, toh, lekin, matlab, woh, mera, umm`, plus Devanagari equivalents if using `hi-IN`) → treat as incomplete. Keep the list in a config file.
- **Pace:** `wps = word_count / (audio_duration_ms / 1000)` from the last transcript; `speed = clip(wps / WPS_REF, 0.85, 1.15)` with `WPS_REF` calibrated on your own recordings (placeholder 2.8). Heuristic, documented as such.
- **Echo:** in scripted scenarios the user channel is separate, so there is no echo. In live-mic mode use headphones and browser `echoCancellation`.

## 11. Evaluation protocol

Systems:

| ID | Setup |
|---|---|
| **B0** | Prisma `x-min-silence-ms=500` (default); fire LLM on every segment; barge-in = Silero VAD |
| **B1** | Prisma `x-min-silence-ms=1500`, no STU; fire on every segment; barge-in = Silero VAD |
| **VaniSTU** | Prisma 1500 ms + STU commit + verify/merge; barge-in via STU |

Test sets: synthetic held-out clips at SNR 5/10/15 dB + the real recordings. Stream **in real time** (Prisma requires real-time cadence); keep concurrency low (session caps exist).

Metrics:

1. **Premature cut-off rate** — fraction of turns where the LLM fires before the true end of the final clause.
2. **Added latency** — true end of user speech → LLM fire (median, p90).
3. **False barge-in rate** — noise-injection trials (agent speaking, user silent): fraction where the agent is interrupted.
4. **True barge-in recall** — user genuinely interrupts: fraction detected within 400 ms.
5. **STU frame metrics** — per-class F1, confusion matrix (esp. 2 vs 3).
6. **Compute** — STU inference time per window, CPU single thread, batch 1; parameter count.
7. **Ablation (stretch):** a parameter-matched GRU or 1D-CNN. If it matches the STU, say so; the story is still the controller.
8. **Noise Canceller evidence (stretch):** Prisma REST WER/CER on ~60 noisy 8 kHz clips with vs without a spectral-gating denoiser (e.g. `noisereduce`), supporting "do not denoise before Prisma".

Target thresholds (go/no-go, not claims): STU END-vs-PAUSE frame F1 ≥ 0.85 on synthetic test, ≥ 0.70 on real; VaniSTU premature cut-off clearly below B0 and added latency clearly below B1.

## 12. Success criteria for the submission

- Working demo showing B0 vs VaniSTU side by side on three scripted scenarios (horn while agent speaks, 1.1 s Hinglish pause, fast caller).
- One results figure (cut-off rate vs latency for B0, B1, VaniSTU) with real measured numbers.
- Public repo with README, reproducible training script, and the exact model names used (Prisma v2.5, Timbre v2.5).
- 60-second demo video + short write-up of how it was built.

### Phase 3 pre-registered gates (frozen before training, seed 42)

- **Premature-commit rate** on validation thinking pauses at the 900 ms silence point: ≤ 5%.
- **END recall** on validation at the 900 ms point: ≥ 0.80.
- **Reported (not gating alone):** synthetic END-vs-PAUSE F1 ≥ 0.85, real END-vs-PAUSE F1 ≥ 0.70.

These numbers were committed before any Phase 3 model code or training. Do not edit them after training starts.

### Phase 3 final experiment

Pre-registered before Phase 3 final experiment training runs:

- **Data:** `splits_aug.json` (ESC-50 augmented train and val; test split unchanged).
- **Candidates:**
  - Rule v1: Checkpoint selection on validation END F1 only.
  - Rule v2: Checkpoint selection on $\max(\min(\text{val END F1}, 1 - \text{val premature@500}))$ subject to $\text{val premature@500} \le 0.10$.
  - Both trained on `splits_aug.json`.
- **Seeds:** 42, 1, 2. Report mean and std per metric.
- **Selection:** Choose the rule and checkpoint using validation metrics only (mean across seeds).
- **Gatekeeper:** Re-tune $\tau, n$ on validation only, using the existing grid, for the chosen model.
- **Test:** Evaluated once on test split, after everything above is frozen.
- **Gate:** Premature-commit rate at 900 ms $\le 0.05$ and END recall at 900 ms $\ge 0.80$, test mean across seeds. Gate numbers unchanged from v1.

## 13. Known risks and fallbacks

| Risk | Fallback |
|---|---|
| `commit` frame misbehaves at 8 kHz | Use the long silence timeout + text rule only; STU still gates barge-in |
| STU overfits synthetic voices | Add more voices/rates/noise; weight real-data validation; report honestly |
| STU no better than GRU | Keep STU as the architecture (it is the project's concept) but report the ablation truthfully |
| Timbre WebSocket ignores `speed` | Use SSE/REST |
| Prisma concurrency/rate limits slow evaluation | Reduce test clips; run sequentially overnight |
| Local LLM too slow | Switch to an API LLM behind the same interface |

## 14. Changes from the first draft

- Removed "hold Prisma's partial transcript" (no partials exist) → replaced by `commit` + long silence timeout + merge window.
- Fixed Hankel definition; dropped Hilbert matrix.
- 64 mel → 40 mel at 8 kHz; `pyin` → `yin`.
- Split the old Class 0 into `SPEECH` and `NON_SPEECH` so noise can actually be distinguished from the user.
- Dropped the learned pace head (no labels); pace now comes from transcript words/duration.
- Added 1024-byte / real-time framing requirement, honest latency reporting, real-recording test set, and baselines B0/B1.
- Replaced the unverifiable noise dataset with named, findable sources.
