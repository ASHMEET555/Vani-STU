# Evaluation Protocol and Codebase Audit

**Date:** 2026-11-15  
**Auditor:** VaniSTU Integration & Verification Pass  
**Branch:** `integrate-upstream-v2`  
**Base Commit:** `377cfba73d61416a4a07d8bd6d0c639e3b47304e` (`upstream/master`)

---

## 1. Executive Summary & Gate Status

- **STOP Condition Check 1 (Test set used in tuning):** PASS. `scripts/tune_gatekeeper.py` and STU training routines exclusively read `splits["val"]` and `splits["train"]`. No clip in `splits["test"]` was used in any hyperparameter tuning or gatekeeper calibration grid.
- **STOP Condition Check 2 (Validation set presence):** PASS. `splits["val"]` contains 66 distinct clips (28 everyday, 7 single-clause, 27 two-clause, 4 non-speech) in voice `ur-IN-GulNeural`, strictly disjoint from `splits["test"]`.
- **STOP Condition Check 3 (Pre-registered gates intact):** PASS. Pre-registered SPEC §12 gates (Phase 3: validation premature-commit @900ms $\le 0.05$, END recall @900ms $\ge 0.80$) remain unmodified.
- **Scenario Contamination Flag:** CONTAMINATED. In commit `4be4ab9`, acoustic noise transient detection (`frame_rms > 0.025 and p_nonspeech > 0.4`) was hardcoded and verified against Scenario 3 (`horn_during_agent` / ESC-50 `409 - Car horn.wav`). This rule was calibrated directly on the scenario it evaluates.
- **Root Cause of Collapsed Turn Recall (22.6% in Phase 5):**
  1. In `eval/run_systems.py`, `sentences_map` read only `data/sentences.jsonl` and omitted `data/sentences_everyday_500.jsonl`. For all 37 everyday clips in the test set, `text_a` and `text_b` were empty strings `""`.
  2. Because transcripts were blank, `GatekeeperStateMachine.handle_transcript` never supplied text to `self.current_text`. When STU emitted `commit`, `_process_commit_text` was bypassed and `fire_llm` was never generated.
  3. No silence fallback was implemented in `run_vanistu`, leaving turn completion solely dependent on prompt STT arrival and STU confidence above threshold without fallback.

---

## 2. Per-Commit Audit Log

| Commit | Summary | Touched `data/splits.json`? | Touched Test List? | Touched `configs/`? | Touched Checkpoint? | Contamination / Integrity Risk |
|---|---|---|---|---|---|---|
| `e597775` | *wtf* (Corpus expansion, STU retraining, Phase 3 & 5 reruns) | **YES** (expanded train: 394, val: 66, test: 65) | **YES** (test expanded from 17 to 65 clips) | **YES** (`default.yaml`, `pace.yaml`; `final.yaml` UNTOUCHED) | **YES** (`best.pt` replaced with 5-epoch model) | **High**: Original test voice (`hi-IN-SwaraNeural`) reassigned to `train`. 5 old test sentences moved to train. Test list expanded. |
| `4be4ab9` | *Improve noise-aware barge-in handling* | NO | NO | NO | NO | **Flagged**: Hardcoded RMS/probability transient filter tuned directly on demo scenario audio (`409 - Car horn.wav`). |
| `169297f` | *Wait for caller speech before silence commits* | NO | NO | NO | NO | None: Added caller-speech guard to B0 simulator and UI status stream. |
| `377cfba` | *ashmeet take over* (Web Audio timing, scenario precomputation) | NO | NO | NO | **YES** (`best_5ep.pt` added; `best.pt` unchanged) | None: Frontend PCM timing fix (8000 Hz float-to-int16) and scenario caching. |

---

## 3. Test Set Lineage and Clip Breakdown

The test split in `data/splits.json` evaluated in `eval/results/phase5.json` and `eval/results/systems/*.jsonl` consists of **65 total clips**:
- **3 Non-Speech clips:** `non_speech_0000`, `non_speech_0003`, `non_speech_0020` (Source: original test split, ESC-50).
- **1 Original Two-Clause speech clip:** `two_clause_0061` (Sentence: *"Package deliver nahi hua par message aa gaya ke kya delivery time extend ho gaya hai?"*).
- **6 Newly Added Single-Clause clips:** `single_clause_0028`, `0040`, `0042`, `0054`, `0083`, `0084` (Source: `data/sentences.jsonl`, voice `ur-IN-SalmanNeural`).
- **18 Newly Added Two-Clause clips:** `two_clause_0005`, `0016`, `0017`, `0033`, `0098`, `0120`, `0133`, `0154`, `0176`, `0179`, `0191`, `0211`, `0221`, `0251`, `0265`, `0275`, `0293`, `0295` (Source: `data/sentences.jsonl`, voice `ur-IN-SalmanNeural`).
- **37 Newly Added Everyday Conversation clips:** `everyday_0004` through `everyday_0464` (Source: `Abhishekcr448/Hinglish-Everyday-Conversations-1M`, voice `ur-IN-SalmanNeural`).
- **0 MUCS clips:** MUCS clips are evaluated independently in `eval/results/real_mucs_eval.json` and not included in `splits["test"]`.

### Sentence and Voice Overlap Analysis
- **Voices:** All 61 speech clips in `splits["test"]` use held-out speaker `ur-IN-SalmanNeural`. The original test speaker (`hi-IN-SwaraNeural`) was removed from the test split and added to the expanded training split.
- **Sentences:** Aside from `two_clause_0061` (which carried over from the original test set), **0 of the 61 newly added speech clips** share a sentence with the original test set.
- **Cross-split Leakage Note:** 5 sentence texts from the original Phase 3 test split (`two_clause_0018`, `0023`, `0026`, `0050`, `0063`) were incorporated into the new training set (`splits["train"]`) in commit `e597775`.

---

## 4. Dataset Origins & Label Generation Logic

1. **MUCS Dataset (`data/real_mucs`):**
   - Harvested via `scripts/fetch_real_corpora.py` from `dianavdavidson/MUCS-Hinglish` (50 telephony-simulated clips at 8 kHz mono).
   - Labels in `labels.csv` contain only `duration_s` and `transcription`.
   - In `scripts/eval_real_mucs.py`, there are **no manual frame annotations**. The script assumes 100% of frames are active speech (class 0), and flags any sequence of $n$ consecutive frames where $P(\text{END}) > \tau$ as a false cut-off.
2. **Synthetic Everyday & Two-Clause Clips (`data/labels/*.npy`):**
   - Synthesized using Azure Neural TTS with telephony simulation.
   - Ground truth frame labels were generated by `src/data/synthesize.py` from acoustic alignment timings:
     - Active speech frames $\rightarrow$ Class 0 (`SPEECH`).
     - Inserted intra-sentence pauses (0.9s to 1.1s) $\rightarrow$ Class 2 (`THINKING_PAUSE`).
     - Trailing silence after final clause $\rightarrow$ Class 3 (`END_OF_TURN`).
   - Labels were determined solely by the synthesis timeline, completely independent of the STU model being evaluated.

---

## 5. Sample Sizes and Metric Definitions (Phase 5 Reported)

- **Total Speech Clips:** 62 clips.
- **Total Non-Speech Clips:** 3 clips.
- **Total Pause Segments:** 27 segments (intra-utterance pauses).
- **Total Turn Ends:** 62 turn ends (one per speech clip).

| System | Pause Count | Premature Cut-offs | Premature Rate | Turn Ends | Turn Fires | Turn Recall | Added Latency (Median) | Added Latency (P90) |
|---|---|---|---|---|---|---|---|---|
| **B0** (500ms silence) | 27 | 26 | 96.3% | 62 | 55 | 88.7% | 480.0 ms | 480.0 ms |
| **B1** (1500ms silence) | 27 | 0 | 0.0% | 62 | 0 | 0.0% | Unfired (null) | Unfired (null) |
| **VaniSTU** ($\tau=0.6, n=2$, Phase 5) | 27 | 1 | 3.7% | 62 | 14 | 22.6% | 0.0 ms | 200.0 ms |

- **B1 Note:** B1 achieved 0.0% turn recall because all synthetic test clips have trailing silences $<1.5$ seconds (maximum trailing silence in test clips is 1.48 seconds; median is 0.92 seconds). B1's 1500ms timer was never reached before clip termination.
- **VaniSTU Phase 5 Note:** VaniSTU achieved low recall (22.6%) due to missing everyday transcripts in `run_systems.py` and the absence of a silence timeout fallback.


---

## 6. Validation Grid Verification (Parameter Passing & Gatekeeper Sensitivity)

An audit of `scripts/recalibrate_val.py` confirms:
1. **Parameter Passing:** The grid loop correctly instantiates `GatekeeperStateMachine(tau=tau, n_consecutive=n, merge_window_sec=merge_window_ms / 1000.0)` and delivers `silence_fallback_ms` to `run_vanistu_sim`.
2. **Gatekeeper Sensitivity:** Varying $\tau$ and $n$ directly alters gatekeeper decisions on the 66 validation clips:
   - At $\tau=0.7, n=2$: Recall = 83.9% (52/62), Premature = 17.2% (5/29).
   - At $\tau=0.7, n=3$: Recall = 85.5% (53/62), Premature = 17.2% (5/29).
   - At $\tau=0.7, n=5$: Recall = 87.1% (54/62), Premature = 17.2% (5/29).
   - At $\tau=0.6, n=3$: Recall = 85.5% (53/62), Premature = 20.7% (6/29).
   - At $\tau=0.5, n=2$: Recall = 87.1% (54/62), Premature = 20.7% (6/29).
3. **Identical Row Clarification:** Where different $(\tau, n)$ pairs produce identical aggregate metrics (e.g., both $\tau=0.7, n=5$ and $\tau=0.8, n=3$ yielding 87.1% recall and 17.2% premature rate), this occurs because the model's output probabilities cleanly separate turns, such that the exact same 5 pause clips exceed threshold in both configurations. Parameters were verified to be distinct and correctly passed.

---

## 7. MUCS Dataset Independence Verification

An exhaustive audit of the 50 clips in `eval/results/real_mucs_eval.json` (`mucs_0000` through `mucs_0049`) against `data/splits.json` confirms:
- **Overlap with `splits["test"]`:** **0 clips (EMPTY SET)**.
- **Overlap with `splits["val"]`:** **0 clips (EMPTY SET)**.
- **Overlap with `splits["train"]`:** **0 clips (EMPTY SET)**.

All 50 MUCS human telephony clips are strictly external and independent from the synthetic training, validation, and test splits.
