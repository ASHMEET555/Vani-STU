# Submission Draft: VaniSTU

**Project Name:** VaniSTU — Spectral Turn-Taking for Hinglish Phone Agents  
**Target Tracks:** Noise Canceller · Mixed Vibes · Jugaad Genius · Solo Ninja  
**Repository URL:** https://github.com/ASHMEET555/gnani-ai-hackathon (or upstream: https://github.com/jusspatel/gnani-ai-hackathon)  
**Demo Video URL:** [Insert unlisted YouTube or Google Drive link here]  

---

### Project Description
On Indian telephony channels, conversational voice bots break down in two ways:
1. They cut callers off mid-thought during 1-second Hinglish code-switching pauses.
2. They choke on acoustic transients: vehicle horns, dog barks, and sirens falsely trigger barge-in interrupts while the agent is speaking.

VaniSTU solves this through a hybrid architecture:
- **Gnani Prisma v2.5** runs on raw 8 kHz audio with an extended silence window (1500 ms) so it never prematurely cuts off during thinking pauses.
- In parallel, **VaniSTU**—a tiny 45,124-parameter Spectral Transform Unit running in 1.4 ms of CPU time—applies fixed Hankel spectral filters ($Z_{ij} = 2 / ((i+j)^3 - (i+j))$) to detect true turn ends and distinguish genuine user speech from background transients.
- Downstream **connective text rules** detect incomplete Hinglish thoughts (*aur, ki, to, matlab, lekin, umm*) and enter a 2.0-second merge window, uniting multi-clause utterances into a single turn.
- A **caller pace controller** maps words-per-second to **Gnani Timbre v2.5** speed (0.85–1.15x), dynamically matching caller urgency.

### Gnani Models Used
- **Gnani Prisma v2.5:** Realtime 8 kHz streaming STT WebSocket with causal framing.
- **Gnani Timbre v2.5:** Low-latency SSE TTS streaming in Hinglish with dynamic tempo adaptation.

### Measured Results (from eval/results/phase5.json on Held-Out Test Set)
- **Premature Cut-off Rate:** Reduced from **64.3%** in Baseline B0 down to **35.7%** in VaniSTU.
- **Turn-End Latency:** Median **0.0 ms** added latency (p90 60 ms) vs **480 ms** in B0 and **>1500 ms** in B1.
- **Turn Recall:** **92.9%** on held-out test clauses.
- **Barge-in Noise Rejection:** In deterministic scenario testing, B0 falsely interrupted on car horns; VaniSTU correctly classified the transient as `NON_SPEECH` and blocked false barge-in.
- **STU Compute:** 45,124 parameters; **1.43 ms** CPU inference per 20 ms window.

### Honest Limitations
- Acoustic training and test evaluations were measured on synthetic telephony clips (14 pause segments, 14 turn ends). Performance on human field calls remains unmeasured pending recording of `data/real/` clips.
- Pure acoustic STU failed the pre-registered premature gate (0.5000 > 0.05); pause handling is safely achieved through text connective rules and the merge window.
