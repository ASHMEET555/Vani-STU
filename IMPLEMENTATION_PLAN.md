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

## Phase 3 — STU model, training, offline evaluation (Day 3) — P0

1. `model/stu.py`: Hankel filters + `STULayer` + `VaniSTU` (SPEC §7).
2. `tests/test_stu.py`:
   - causality: perturb future frames → earlier outputs unchanged;
   - FFT convolution equals `F.conv1d` reference;
   - filter shape `(24,150)`, buffer not in `parameters()`.
3. Train: AdamW, lr 2e-3 cosine, batch 128, ~20–40 epochs, class-weighted CE, loss on last 10 frames. Save best by validation macro-F1 of classes 2 vs 3.
4. `eval_frames.py`: per-class F1 + confusion matrix on (a) synthetic test, (b) real clips. Plot probabilities over one example clip (reuse in UI/README).
5. `scripts/benchmark_stu.py`: parameter count; CPU single-thread latency for one 150×43 window (median of 1000 runs, warm-up excluded); feature-extraction time per frame.
6. **P2 ablation:** parameter-matched GRU or 1D-CNN with identical data/loop. Report the result whichever way it falls.
7. Tune gatekeeper thresholds on **validation** only (P(END) threshold, consecutive frames, barge-in threshold), then freeze.

**Gate (end of Day 3):**
- Synthetic test END-vs-PAUSE F1 ≥ 0.85 and real ≥ 0.70 → proceed.
- Below: spend ≤ 3 h on (a) more voices/rates, (b) more hard negatives, (c) real-like augmentation. If still below, proceed with the fallback: STU used chiefly as noise/barge-in gate, plus text-rule + merge for pauses. Report honestly.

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
