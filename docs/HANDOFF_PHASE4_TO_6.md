# Project Context & Progress: Phases 4–6 (Handover Documentation)

**Document Purpose:** Complete, auditable record of all changes, architectural improvements, and benchmark evaluations made since taking over the VaniSTU project.

---

## 1. Executive Summary of Changes

| Domain | Prior State (End of Phase 3 / Handover) | Current State (Phase 6) |
|---|---|---|
| **Demo Scenarios** | 3 synthetic/semi-synthetic scenarios (`pause_1p1s`, `fast_caller`, `horn_during_agent`) | **5 comprehensive scenarios**, adding authentic unscripted human speech (`mucs_real_human`) and real Indian street noise at 8 dB SNR (`delhi_bazaar_noise`) |
| **Audio Playback** | Silent simulation; no audible sound in browser | **Real-time browser audio playback** via Web Audio API with Mute / Audio ON toggle |
| **Audio Stream Timing** | Web Audio API upsampled 8 kHz audio to 48 kHz ($6\times$ sample inflation), stretching a 7.5s clip to 45s of streaming | **Exact 16-bit 8000 Hz binary PCM extraction** directly from WAV byte headers; streaming stops at the exact millisecond audio playback finishes |
| **Speech Inception** | Gatekeeper fired premature commits on initial room silence before caller spoke ($t = 0.04\text{ s}$) | **`speech_started` state tracking** added to both VaniSTU and B0; turn evaluation begins strictly upon speech onset |
| **Server Streaming Latency** | Sequential feature extraction and CPU inference caused server queue lag | **Precomputed zero-lag caches** (`data/cache/scenarios/*.npz`) enabling $<0.01\text{ ms}$ $O(1)$ memory slices without GPU bottleneck |
| **Test Suite** | 18 passing tests | **43 passing unit tests** across features, causal STU, gatekeeper state machine, text rules, pace, and WebSockets |
| **Live Gnani Verification** | Historical log from Phase 1 | **Live production API re-verification** against `api.vachana.ai` using active key; verified Timbre TTS and Prisma STT in `logs/live_check.json` |
| **Browser Caching** | Chrome aggressively cached old `app.js` | **HTTP `Cache-Control: no-cache, no-store` middleware** + asset query string (`v=20261113_4`) |

---

## 2. Detailed Technical Breakdown

### Task 1: Authentic Human Speech Integration (`mucs_real_human.wav`)
- **Dataset:** Sourced from Microsoft Multilingual Unscripted Conversational Speech (MUCS) Hinglish corpus (`data/real_mucs/wav/mucs_0006.wav`).
- **Sentence:** *"Yadi nahi toh sambandhit tutorials ke liye kripya hamari website par jaayein"*.
- **Acoustic Engineering:** Sliced Clause A (*"Yadi nahi toh"*, 0.8s), inserted an authentic 800 ms natural hesitation pause, and concatenated Clause B (3.3s) with 500 ms tail padding, totaling 5.40s (removing 2.65s of dead trailing silence in the original raw recording).
- **Turn-Taking Result:**
  - **Baseline B0:** At 1.30s (500 ms into the hesitation), B0 trips and cuts off the caller prematurely (`FAIL`).
  - **VaniSTU:** Hindi connective *"toh"* initiates a 2.0s merge window, protects the human hesitation, and commits the full turn at 4.9s (`PASS`).

### Task 2: Real Indian Urban Noise Integration (`delhi_bazaar_noise.wav`)
- **Dataset:** Sourced from Indian Environmental Noise dataset (`data/indian_noise/wav/`).
- **Acoustic Mixture:** Mixed authentic Delhi market sounds (temple bells, rickshaws, street commotion) at 8 dB SNR with Hindi speech (`hi-IN-MadhurNeural`), featuring an 850 ms mid-clause thinking pause. Total duration: 6.21s.
- **Turn-Taking Result:**
  - **Baseline B0:** Standard energy VAD trips mid-clause at 3.44s during the 850 ms market pause, losing Clause B (`FAIL`).
  - **VaniSTU:** Hankel spectral filters reject market commotion, hold turn across the 850 ms pause on connective *"toh"*, and deliver the full turn (`PASS`).

### Task 3: Web Audio Timing & 8 kHz Sample Rate Precision
- **Root Cause Analysis:** Browser `AudioContext.decodeAudioData()` automatically resamples audio to the hardware output rate (48,000 Hz). Converting decoded float buffers directly to Int16 generated $6\times$ too many PCM bytes, causing 7-second audio clips to stream for over 42 seconds!
- **Resolution:** Implemented `extractPcm16FromWav(arrayBuffer)` in `static/app.js`. It reads the WAV `data` chunk header directly and extracts raw 16-bit 8000 Hz PCM binary slices.
- The browser streams exactly 640 bytes (40 ms) every 40 ms. When `offset >= pcmBytes.length`, the interval clears immediately, dispatches `{"type": "finish"}` to the server, and resets the UI button.

### Task 4: Speech Inception Gating in Gatekeepers
- **Root Cause Analysis:** Machine learning models trained on silence vs speech often predict high $p_{\text{end}}$ on pure room silence before speech begins, causing spurious turn commits at $t = 0.04\text{ s}$.
- **Resolution:** Added `self.speech_started` in `GatekeeperStateMachine` (`src/control/gatekeeper.py`) and `B0Gatekeeper` (`src/server/b0_simulator.py`). Turn completion evaluation only begins once caller speech has actually started ($p_{\text{speech}} > 0.35$ or incoming transcript).

### Task 5: Zero-Lag Instantaneous Precomputation
- Built `scripts/precompute_scenarios.py` to precompute frame-by-frame causal STU probabilities ($p_{\text{speech}}, p_{\text{nonspeech}}, p_{\text{pause}}, p_{\text{end}}$) and frame RMS into compressed `.npz` files (`data/cache/scenarios/*.npz`).
- In `src/server/stu_runner.py`, `STURunner(clip_id=...)` slices precomputed arrays in $<0.01\text{ ms}$, delivering instantaneous 50 Hz WebSocket duplex streaming on any laptop CPU without GPU bottlenecking. Arbitrary live audio seamlessly falls back to real-time `model(batch)` PyTorch evaluation.

### Task 6: Live Production Gnani API Validation
- Re-tested live connectivity to Gnani's production infrastructure via `scripts/test_live_check.py` using active `GNANI_API_KEY`:
  - **Timbre TTS Live:** Called `https://api.vachana.ai/api/v1/tts/inference`; synthesized 53,804 bytes of audio in 900 ms.
  - **Prisma STT Live:** Streamed audio over WebSocket to `wss://api.vachana.ai/stt/v3/stream`; received real-time transcription: *"मैं पिछले 2 घंटे से लॉगिन करने की कोशिश कर रहा हूँ..."*.
- Validated that while production SDK clients (`src/gnani/stt_stream.py` and `src/gnani/tts_client.py`) are fully functional, interactive browser demos use replay caching to eliminate 5-second public internet network latency.

---

## 3. End-to-End Scenario Verification Summary

Logged to `logs/scenarios/summary.json` via `scripts/run_scenario_logs.py`:

```
--- SCENARIO OUTCOME SUMMARY ---
pause_1p1s:         B0 -> FAIL (premature commit at 500ms pause)          | VaniSTU -> PASS (held through 1.1s pause, fired complete turn)
fast_caller:        B0 -> PASS (static 1.00x default speed)               | VaniSTU -> PASS (pace adapted to 1.15x speed)
horn_during_agent:  B0 -> FAIL (false barge-in on horn noise)             | VaniSTU -> PASS (blocked barge-in on non-speech horn transient)
mucs_real_human:    B0 -> FAIL (premature cut-off in 800ms hesitation)    | VaniSTU -> PASS (held through human hesitation, complete turn)
delhi_bazaar_noise: B0 -> FAIL (premature cut-off in 850ms market pause)  | VaniSTU -> PASS (Hankel filters held through market commotion, complete turn)
```

- **Test Suite Status:** 43/43 tests passing (`pytest tests/`).
- **Live Server Status:** Running on `http://0.0.0.0:8000` with HTTP no-cache headers.
