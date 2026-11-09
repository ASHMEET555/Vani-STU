# VaniSTU 60-Second Demo Storyboard

A timed, step-by-step guide for recording the 60-second demo video.

## Timeline (00:00 - 01:00)

| Timestamp | Screen Display | Narration / Audio Cue | Key Visual Elements |
|---|---|---|---|
| **00:00 - 00:10** | Web UI Hero Section & Problem photo | *"Indian voice agents fail at turn-taking in two frustrating ways: they talk over callers during Hinglish thinking pauses, and they cut themselves off whenever a car horn blows."* | Dark-graphite dashboard headline, telemetry bar showing 1.4 ms latency. |
| **00:10 - 00:25** | Two-column live view on **Scenario 1** (`1.1s Thinking Pause`) | *"Watch Scenario 1. The caller pauses mid-sentence: 'Maine password reset request dali thi to... [pause]'. Baseline B0 fires at 500ms, prematurely cutting the caller off. But VaniSTU detects the connective 'to', holds the 2.0s merge window, and fires once on the complete merged thought."* | Left pane turns red (`COMMITTED [CUT-OFF]`), Right pane turns teal (`HOLD` -> `FIRE_LLM`), real-time probability curve. |
| **00:25 - 00:40** | Two-column live view on **Scenario 2** (`Fast Caller`) | *"In Scenario 2, an urgent caller speaks rapidly at 3 words per second. Rather than responding with static sluggish audio, VaniSTU's pace controller automatically accelerates Gnani Timbre to 1.15x speed, matching the caller's tempo."* | Telemetry badge updates from 1.00x to 1.15x; smooth faster playback. |
| **00:40 - 00:52** | Two-column live view on **Scenario 3** (`Car Horn During Speech`) | *"In Scenario 3, a loud car horn blares while the bot is answering. Energy VAD on B0 triggers a false barge-in and cuts the agent off. VaniSTU's spectral filters classify the sound as NON_SPEECH and block the interruption in under 2ms."* | B0 logs false barge-in; VaniSTU logs `BLOCK_BARGE_IN`; speech continues. |
| **00:52 - 01:00** | Architecture diagram & Specs footer | *"VaniSTU: a 45,000-parameter Hankel spectral transform unit running in 1.4 ms CPU latency next to Gnani Prisma and Timbre. Built for real telephony."* | Spectral architecture diagram, parameters badge, GitHub URL. |
