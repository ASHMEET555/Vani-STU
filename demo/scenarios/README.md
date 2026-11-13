# Demo Scenarios

Five deterministic audio scenarios for comparing Baseline B0 and VaniSTU.
All clips are formatted in 16-bit 8000 Hz telephony mono PCM and sourced from validation clips, authentic human speech (Microsoft MUCS-Hinglish), and real Indian environmental noise datasets.

## 1. pause_1p1s.wav (8.56s)
- **Source:** `data/wav/two_clause_0062.wav` (validation split).
- **Features:** 1.10 s thinking pause after clause A ending with connective *"to"*.
- **Expected Behaviour:**
  - **B0:** Fires prematurely at 500 ms of silence.
  - **VaniSTU:** Detects connective, enters HOLD state for 2.0 s merge window, merges clauses, and fires single complete turn.

## 2. fast_caller.wav (6.40s)
- **Source:** `data/wav/two_clause_0009.wav` (validation split).
- **Features:** Rapid speech tempo (~3.9 words/sec vs reference 2.19).
- **Expected Behaviour:**
  - **B0:** Static playback speed (1.00x).
  - **VaniSTU:** Pace controller detects elevated WPS and adapts Timbre TTS speed to 1.15x.

## 3. horn_during_agent.wav (5.53s)
- **Source:** ESC-50 car horn (`1-17124-A-43.wav`, target 43) overlaid on telephony channel during agent turn.
- **Features:** 450 Hz acoustic noise transient with zero caller speech.
- **Expected Behaviour:**
  - **B0:** Energy VAD triggers false barge-in interrupt, cutting off agent.
  - **VaniSTU:** STU classifies acoustic event as NON_SPEECH, gatekeeper blocks barge-in, agent finishes speech.

## 4. mucs_real_human.wav (5.40s)
- **Source:** Microsoft MUCS-Hinglish dataset (`mucs_0006.wav`).
- **Features:** Real unscripted human Hinglish voice with an 800 ms natural hesitation after connective *"toh"*.
- **Expected Behaviour:**
  - **B0:** Cuts off caller mid-sentence at 500 ms of hesitation (`"Yadi nahi toh [CUT-OFF]"`).
  - **VaniSTU:** Detects Hindi connective *"toh"*, holds 2.0 s merge window, captures clause B, and emits complete human turn.

## 5. delhi_bazaar_noise.wav (6.21s)
- **Source:** Hindi speech mixed with authentic Delhi market noise (temple bells, rickshaws, street commotion) at 8 dB SNR.
- **Features:** Mid-sentence 850 ms thinking pause in heavy ambient urban noise.
- **Expected Behaviour:**
  - **B0:** 500 ms silence timer trips during market pause, cutting off caller's inquiry.
  - **VaniSTU:** Hankel spectral filters separate human speech formants from street noise, hold across the pause, and resolve the complete turn.
