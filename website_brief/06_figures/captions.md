# Figure Captions & Descriptions

Captions for all visual assets in `website_brief/06_figures/`. Every statement and metric traces to source result files and logs.

---

### 1. `tradeoff.png`
- **Source:** Generated programmatically by `eval/make_figure.py` from `eval/results/phase5.json`.
- **Title:** Turn-Taking Tradeoff: Premature Cut-off Rate vs Added Latency
- **Caption:** System comparison across 17 held-out test split clips (14 thinking pauses, 14 turn-ends). Baseline B0 (Gnani Prisma default 500 ms silence timeout) commits prematurely on 64.3% (9/14) of thinking pauses with 480.0 ms median added latency. Baseline B1 (Prisma 1500 ms silence timeout without STU) avoids premature cut-offs (0/14) but fails to fire on any turn (0% recall, latency >1500 ms because test clips end before 1500 ms silence). VaniSTU (STU + text connective rules + 2.0 s merge window) cuts premature interruptions to 35.7% (5/14, a 44% relative reduction) with 0.0 ms median added latency (p90: 60.0 ms) and 92.9% turn recall.

---

### 2. `prob_timeline.png`
- **Source:** `docs/prob_timeline.png` (generated during Phase 3 model evaluation from `eval/results/phase3.json`).
- **Title:** VaniSTU 4-Class Probability Timeline
- **Caption:** Frame-level probability evolution over a continuous telephony audio clip at 50 Hz (20 ms hop length). Shows model output across the four target classes: Class 0 `SPEECH` (blue), Class 1 `NON_SPEECH` (noise/silence, red), Class 2 `THINKING_PAUSE` (amber), and Class 3 `END_OF_TURN` (teal). Demonstrates probability shifts at speech boundaries and pause intervals prior to gatekeeper thresholding.

---

### 3. `phase4_initial.png`
- **Source:** `docs/screens/phase4_initial.png` (Playwright automated screenshot of the web dashboard at load).
- **Title:** VaniSTU Duplex Turn-Taking Dashboard (Initial State)
- **Caption:** Full dashboard view in Dark Graphite & Teal theme (`#0B0D10` background). Displays the dual system comparison panels (Baseline B0 vs VaniSTU), live probability oscilloscope canvas, call center telephony hero visual, and scenario selection controls (`pause_1p1s`, `fast_caller`, `horn_during_agent`).

---

### 4. `phase4_scenario1_pause.png`
- **Source:** `docs/screens/phase4_scenario1_pause.png` (Playwright screenshot during Scenario 1 execution).
- **Title:** Scenario 1: Hinglish Thinking Pause Evaluation
- **Caption:** Execution of `pause_1p1s.wav` (1.10 s thinking pause after "Maine password reset request dali thi to"). Baseline B0 cuts off the caller prematurely at 500 ms silence and emits an incomplete transcript. VaniSTU enters `HOLD` state via the connective "to", buffers clause A, awaits clause B over the 2.0 s merge window, and fires a single unified transcript to the LLM.

---

### 5. `phase4_scenario2_fast.png`
- **Source:** `docs/screens/phase4_scenario2_fast.png` (Playwright screenshot during Scenario 2 execution).
- **Title:** Scenario 2: Dynamic Tempo & Pace Matching
- **Caption:** Execution of `fast_caller.wav` (caller tempo 2.98 words/sec vs calibrated reference `WPS_REF = 2.1884`). Baseline B0 plays back TTS at fixed 1.00x default rate. VaniSTU's pace controller measures elevated input tempo and dynamically adjusts Gnani Timbre TTS playback speed to 1.15x.

---

### 6. `phase4_scenario3_horn.png`
- **Source:** `docs/screens/phase4_scenario3_horn.png` (Playwright screenshot during Scenario 3 execution).
- **Title:** Scenario 3: False Barge-In Filter on Acoustic Noise
- **Caption:** Execution of `horn_during_agent.wav` (loud ESC-50 car horn transient during synthetic agent speech with zero caller speech). Baseline B0 triggers a false barge-in interrupt on energy/VAD and truncates its own output. VaniSTU classifies the transient as `NON_SPEECH`, blocks false barge-in, and allows the agent to finish speaking.
