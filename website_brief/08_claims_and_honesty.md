# Claims & Honesty Guidelines for Website Copy

Every factual statement intended for the VaniSTU public website must adhere strictly to the classification below. No marketing exaggeration or unmeasured claims are permitted.

---

### 1. SUPPORTED Claims (Verified with Source Files)

| Claim | Allowed Statement / Value | Exact Source File |
| :--- | :--- | :--- |
| **Premature Cut-off Reduction (v2)** | VaniSTU v2 reduced premature cut-offs to 14.8% (4/27 pauses) compared to baseline B0 at 96.3% (26/27 pauses) on the expanded 65-clip held-out test split. | `eval/results/phase5_v2.json` |
| **High Turn Recall (v2)** | VaniSTU v2 achieves 85.5% turn recall (53/62 turns) with silence fallback and full transcript integration (recalibrated from Phase 5 original 22.6%). | `eval/results/phase5_v2.json`, `configs/final_v2.yaml` |
| **Zero Added Turn Latency** | VaniSTU achieves 0.0 ms median added latency (p90: 80.0 ms in v2) beyond true turn end on the test split. | `eval/results/phase5_v2.json` |
| **Baseline B0 Failures** | Default Prisma (500 ms) cuts off callers on 96.3% (26/27) of thinking pauses with 480.0 ms added latency, and falsely interrupts on car horn noise in scenario tests. | `eval/results/phase5_v2.json`, `logs/scenarios/summary.json` |
| **Baseline B1 Failures** | Prisma with 1500 ms silence timeout avoids pause cut-offs (0/27) but has 0.0% turn recall on this test split (0/62, fails to fire because clips terminate before 1500 ms silence). | `eval/results/phase5_v2.json` |
| **Real Human MUCS Evaluation** | Evaluated on 50 real Indian code-switched human recordings from `dianavdavidson/MUCS-Hinglish`: achieved 96.0% speech frame accuracy and 0.0% false turn-end cutoff rate during active caller speech. | `eval/results/real_mucs_eval.json` |
| **STU Parameter Efficiency** | VaniSTU contains exactly 52,204 parameters (spectral + prosodic Hankel filtering). | `eval/results/phase3.json` |
| **Inference Speed** | CPU inference takes 1.43 ms median (2.01 ms p90) per 150-frame (3-second) window on 1 thread of an Intel Core i5. | `eval/results/benchmark.json`, `eval/results/phase3.json` |
| **Dynamic Pace Adaptation** | Calibrated reference pace `WPS_REF = 2.1067` words/sec across 221 training/validation clips; dynamically scales Timbre TTS playback speed between 0.85x and 1.15x. | `configs/pace.yaml`, `logs/scenarios/fast_caller_vanistu.jsonl` |
| **Live API Capability** | Gnani Prisma STT and Timbre TTS endpoints were verified live via WebSocket and REST (`logs/live_check.json`), receiving live Hindi transcripts. | `logs/live_check.json` |

---

### 2. NOT SUPPORTED Claims (Must NEVER Be Claimed on Website)

| Prohibited Claim | Why Prohibited | Required Truthful Framing |
| :--- | :--- | :--- |
| **"Passed all pre-registered Phase 3 gates"** | **FALSE.** The model failed the pre-registered premature-commit gate on original synthetic data (FAIL). | Must state: *"Acoustic gate FAILED pre-registered criteria; hybrid fallback is in force."* |
| **"100% pause prevention"** | **FALSE.** VaniSTU v2 still had 4 premature cut-offs out of 27 pauses (14.8% premature rate). | Must state: *"Premature cut-offs reduced by ~85% relative to B0 (from 96.3% to 14.8%); does not eliminate all cut-offs."* |
| **"Barge-in rule independently verified on unseen acoustic noises"** | **FLAGGED / CONTAMINATED.** In commit `4be4ab9`, the RMS transient filter (`frame_rms > 0.025 and p_nonspeech > 0.4`) was tuned directly on demo Scenario 3 (`409 - Car horn.wav`). | Must state: *"Acoustic barge-in blocking was calibrated and verified on demo Scenario 3; general noise robustness remains unmeasured on independent test labels."* |
| **"Full live production deployment"** | **FALSE.** The web demo operates with precomputed zero-lag caches (`data/cache/scenarios/*.npz`) and deterministic replay fallbacks. | Must state: *"Demonstrated in offline replay mode with live API capability verified."* |

---

### 3. MANDATORY LIMITATIONS (Must Be Clearly Displayed)

1. **Synthetic Telephony Test Split:**
   The primary comparative test split consists of 65 clips (62 speech, 3 non-speech) synthesized with `ur-IN-SalmanNeural` with telephony simulation. Real human speech was evaluated on 50 MUCS clips (`eval/results/real_mucs_eval.json`).

2. **Pre-Registered Gate Failure & Fallback In Force:**
   In Phase 3, the pure acoustic STU model was pre-registered in `SPEC.md §12` to achieve $\le 0.05$ premature-commit rate at 900 ms. The measured mean premature-commit rate was **0.5000** (FAIL). Per the pre-registered engineering plan, the **operational fallback is in force**: the STU acts as an acoustic noise and barge-in gate, while downstream text connective rules and a 2.0-second merge window handle conversational pauses.

3. **Protocol Audit Disclosure:**
   In commit `e597775`, the dataset was expanded to 580 clips and `checkpoints/best.pt` was retrained. The original test speaker (`hi-IN-SwaraNeural`) and 5 original test sentences were incorporated into the new training split. All evaluation details and audit findings are documented in `docs/PROTOCOL_AUDIT.md`.
