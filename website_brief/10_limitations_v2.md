# Honest Engineering Limitations (v2 Submission)

This document provides complete, transparent disclosure of system limitations, unmeasured conditions, and pre-registered gate outcomes for VaniSTU. Every fact is verified against codebase logs and result files.

---

### 1. Validation Target Not Met (17.2% vs $\le 10.0\%$)
- **Measured Premature Rate:** In the validation recalibration grid search (`scripts/recalibrate_val.py`), evaluated across 66 validation clips (29 pause segments), the lowest premature cut-off rate achieved was **17.2% (5/29)**.
- **Target Status:** Did not meet the target threshold of $\le 10.0\%$. The target was strictly not relaxed. Configuration $\tau=0.7, n=3, \text{silence\_fallback\_ms}=1000.0$ was selected as the Pareto-optimal configuration maximizing turn recall (87.1% on validation) and minimizing latency (0.0 ms).
- **Source:** `configs/final_v2.yaml`, `docs/PROTOCOL_AUDIT.md`.

---

### 2. Single Test Voice (`ur-IN-SalmanNeural`)
- **Acoustic Diversity:** All 61 speech clips in the expanded held-out test split (`splits["test"]`) were synthesized using a single synthetic speaker, `ur-IN-SalmanNeural` (telephony filtered at 8 kHz mono).
- **Voice Generalization:** While the test speaker is held-out from the training set, cross-speaker multi-accent generalization on telephony lines cannot be established from a single test voice alone.
- **Source:** `data/splits.json`.

---

### 3. Real-Speech Frame Accuracy: 69.2% on 50 Clips
- **Evaluation Dataset:** 50 unscripted, real human conversational Hinglish telephony recordings (14,636 frames, 8 kHz mono) from `dianavdavidson/MUCS-Hinglish`.
- **Accuracy:** The raw STU model correctly classified **69.2% (10,128/14,636)** of frames as active speech (`SPEECH`).
- **Limitation:** In the zero-annotation heuristic (treating all human recording frames as continuous speech), $P(\text{END}) > 0.8$ for 3 frames fired at least once on 37 of 50 clips (74.0% false turn-end cut-off rate during natural hesitations without downstream text rules).
- **Source:** `eval/results/real_mucs_eval.json`.

---

### 4. Barge-In Not Measurable on Test Split
- **Label Scope:** Held-out test split clips (`eval/results/systems_v2/*.jsonl`) annotate only the caller channel (classes 0 to 3). Agent audio is not interleaved into test split audio files.
- **Reporting Rule:** False barge-in rate and true barge-in recall are reported strictly as *"not measurable on current labels"*.
- **Source:** `eval/results/phase5_v2.json`.

---

### 5. Acoustic RMS Filter Tuned on Demo Horn Clip
- **Transient Filter:** In commit `4be4ab9`, the noise transient suppression rule (`frame_rms > 0.025 and p_nonspeech > 0.4`) was implemented directly to pass demonstration Scenario 3 (`horn_during_agent`).
- **Contamination Disclosure:** This rule was calibrated and evaluated against the identical audio clip (`data/external/esc50/409 - Car horn.wav`). Its performance on unseen environmental noise transients (e.g., pressure cooker whistles, barking dogs, industrial machinery) remains unverified.
- **Source:** `docs/PROTOCOL_AUDIT.md`, `src/control/gatekeeper.py`.

---

### 6. Phase 3 Pre-Registered Gate Failed (Fallback in Force)
- **Pre-registered Specification:** SPEC §12 established frozen criteria of premature-commit rate $\le 0.05$ at 900 ms and END recall $\ge 0.80$ at 900 ms.
- **Gate Outcome:** The pure acoustic STU achieved mean premature-commit rate of **0.5000** (FAIL).
- **Operational Fallback:** Per the pre-registered engineering plan, conversational thinking pauses are managed by downstream text rules (Hinglish connective lexicon) and a 2.0-second merge window, while STU handles acoustic noise and turn endpoints.
- **Source:** `eval/results/phase3_final.json`, `SPEC.md §12`.
