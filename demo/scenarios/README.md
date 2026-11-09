# Demo Scenarios

Three deterministic audio scenarios for comparing Baseline B0 and VaniSTU.
All clips are under 10 MB total and sourced exclusively from the **validation split** and ESC-50 negatives (never from the test split).

## 1. pause_1p1s.wav
- **Source:** `data/wav/two_clause_0062.wav` (validation split).
- **Features:** 1.10 s thinking pause after clause A ending with connective *"to"*.
- **Expected Behaviour:**
  - **B0:** Fires prematurely at 500 ms of silence.
  - **VaniSTU:** Detects connective, enters HOLD state for 2.0 s merge window, merges clauses, and fires single complete turn.

## 2. fast_caller.wav
- **Source:** `data/wav/two_clause_0009.wav` (validation split).
- **Features:** Rapid speech tempo (~2.98 words/sec vs reference 2.19).
- **Expected Behaviour:**
  - **B0:** Static playback speed (1.0).
  - **VaniSTU:** Pace controller detects elevated WPS and adapts TTS speed to ~1.15.

## 3. horn_during_agent.wav
- **Source:** ESC-50 car horn (`1-17124-A-43.wav`, target 43) overlaid on background telephony channel during agent turn.
- **Features:** Acoustic noise transient with zero caller speech.
- **Expected Behaviour:**
  - **B0:** Energy/VAD triggers false barge-in interrupt.
  - **VaniSTU:** STU classifies acoustic event as NON_SPEECH, gatekeeper blocks barge-in, agent finishes speech.
