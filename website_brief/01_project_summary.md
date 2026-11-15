# Project Summary: VaniSTU

### Project Name
**VaniSTU**

### Tagline
**Spectral Turn-Taking for Hinglish Phone Agents**

---

### One-Paragraph Problem
On 8 kHz narrow-band Indian phone lines, voice agents fail at turn-taking in two fundamental ways: callers pause 0.6–1.2 seconds mid-sentence while code-switching between Hindi and English ("Hinglish thinking pauses"), tripping the speech recognizer's default silence timeout (500 ms) and causing the agent to speak over the caller; conversely, background street noise, vehicle horns, cooker whistles, or dog barks trip energy-based voice activity detectors while the agent is speaking, triggering false barge-in interrupts that truncate the agent's own speech. Simply raising the speech recognizer's silence timeout to 1500 ms prevents premature pause splits, but adds that 1.5-second delay to every single conversational turn.

### One-Paragraph Solution
VaniSTU solves this dilemma without modifying the raw audio sent to Gnani Prisma v2.5 ASR (which is already trained for noisy telephony) by running a lightweight, parallel 45k-parameter Spectral Transform Unit (STU) out-of-band. Prisma operates with a long silence timeout (1500 ms) so it never prematurely cuts off during mid-sentence thinking pauses, while the STU watches a causal 3-second acoustic window at 50 Hz. When the STU detects a genuine turn boundary, it sends a control `commit` frame to emit the transcript immediately with zero added latency (0.0 ms median). If a pause occurs after an incomplete clause, downstream Hinglish connective rules hold the turn across a 2.0-second merge window, and while the agent speaks, STU acoustic probabilities classify ambient transients as non-speech to block false barge-in.

---

### The Two Failure Modes

#### 1. Hinglish Thinking Pause Premature Cut-Off
- **Mechanism:** Callers routinely hesitate mid-sentence when translating thoughts or searching for vocabulary across Hindi and English. Standard voice agents rely on fixed acoustic silence timers (typically 500 ms). When the caller pauses for ~1 second, the system treats the silence as the end of the turn, emits the half-finished sentence to the LLM, and begins replying before the caller has finished their thought.
- **Real Example:**
  - *Caller utterance:* "Maine password reset request dali thi to... *[1.10 s pause]* ...kya aap alternate verification method use kar sakte hain?" (from validation scenario `pause_1p1s.wav`).
  - *Baseline B0 failure:* Cuts off after 500 ms at "Maine password reset request dali thi to", commits the half-sentence, and interrupts the caller.
  - *VaniSTU handling:* Detects connective *"to"*, enters `HOLD` state for the 2.0 s merge window, concatenates clause B when caller resumes, and fires a single unified turn.

#### 2. False Barge-In on Non-Speech Telephony Noise
- **Mechanism:** When a voice bot speaks, full-duplex systems listen for incoming audio to allow the caller to interrupt ("barge-in"). However, energy- or amplitude-based Voice Activity Detectors (VAD) cannot distinguish between a human voice and loud environmental noise common in Indian telephony environments (traffic horns, cooker whistles, dogs barking). A sudden transient causes the agent to cut its own speech off abruptly when the caller never spoke.
- **Real Example:**
  - *Scenario:* Agent is providing payment verification instructions while a loud car horn sounds on the caller's line (ESC-50 target 43 car horn in scenario `horn_during_agent.wav`).
  - *Baseline B0 failure:* Energy spike trips VAD, cuts off TTS mid-sentence, and triggers an erroneous agent interruption.
  - *VaniSTU handling:* STU evaluates 40 log-mel spectral bands and causal pitch features, classifies the acoustic energy as `NON_SPEECH` ($P(\text{NON\_SPEECH}) > 0.5$, $P(\text{SPEECH}) \le 0.6$), and instructs the gatekeeper to block false barge-in, allowing agent TTS to complete uninterrupted.

---

### System Architecture in Plain Language

The system consists of four cooperating, non-invasive components:

1. **Spectral Transform Unit (STU):**
   A tiny sequence classifier (45,124 parameters) that runs on CPU in ~1.43 ms per window. Instead of heavy recurrent memory or attention mechanisms, it applies 24 fixed spectral filters mathematically derived from the discrete positive semi-definite Hankel matrix via fast causal FFT convolution. This gives the model a 3-second acoustic memory (pitch trajectories, energy drops, voice trailing) across 43-dimensional causal features (40 log-mel bands, YIN fundamental frequency, voiced flag, and RMS energy).

2. **Text Connective Rules (Lexicon Gate):**
   When speech ceases, a lightweight rule engine checks the trailing words of the partial transcript against common Hinglish conjunctions, fillers, and connectives (`aur`, `ki`, `to`, `toh`, `lekin`, `matlab`, `umm`, `uh`, `kyun`, `ya`). If a transcript terminates on an incomplete connective, the system recognizes that the thought is incomplete regardless of silence length.

3. **Merge Window Buffer:**
   When an incomplete thought is flagged, the gatekeeper opens a 2.0-second sliding merge window. If the caller resumes speaking within this window, the subsequent speech segment is merged with the buffered clause into a single complete turn before querying the language model.

4. **Duplex Gatekeeper State Machine:**
   A central coordinator that tracks conversational state (`LISTENING`, `COMMIT_SENT`, `HOLD`, `AGENT_SPEAKING`). It receives streaming STU probabilities, ASR transcripts, and timing ticks, deciding whether to emit a `commit` frame to Prisma STT, hold the merge buffer, fire the LLM, or block/allow caller barge-in during agent playback.

---

### Quoted Limitations (Verbatim from README.md)

> ## Honest limitations
>
> - **Synthetic speech:** Training and test sets use synthetic TTS clips; real speech performance in `data/real/` is unmeasured pending human recording.
> - **Small test pause sample:** Held-out test set contains 14 pause segments and 14 turn-end segments.
> - **Pure acoustic gate failed:** Pure acoustic STU failed the pre-registered premature gate (0.5000 > 0.05); pause handling is safely achieved via text connective rules and the merge window.
> - **Text rules:** The end-of-turn connective verification uses a curated Hinglish lexicon (`aur, ki, to, matlab, lekin, umm`), not a heavy LLM.
> - **Barge-in acoustic echo:** Live-mic mode assumes headphones (no acoustic echo cancellation beyond browser WebRTC).
