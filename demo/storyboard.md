# VaniSTU Demo Storyboard

A timed, step-by-step guide for demonstrating the VaniSTU Duplex Dashboard across all 5 benchmark scenarios.

## Timeline & Scenario Guide

| Timestamp | Scenario / Screen | Narration / Audio Cue | Key Visual Elements |
|---|---|---|---|
| **00:00 - 00:10** | Web UI Hero Section | *"Indian voice agents fail at turn-taking in frustrating ways: talking over callers during Hinglish thinking pauses, and cutting themselves off whenever noise transients occur."* | Dark-graphite dashboard headline, telemetry bar showing sub-millisecond latency. |
| **00:10 - 00:22** | **Scenario 1:** `1.1s Thinking Pause` | *"Watch Scenario 1. The caller pauses mid-sentence: 'Maine password reset request dali thi to... [pause]'. Baseline B0 fires at 500ms, prematurely cutting off the caller. VaniSTU detects connective 'to', holds the 2.0s merge window, and delivers the complete merged thought."* | Left pane turns red (`COMMITTED [CUT-OFF]`), Right pane turns teal (`HOLD` $\rightarrow$ `FIRE_LLM`), real-time probability curve. |
| **00:22 - 00:34** | **Scenario 2:** `Fast Caller` | *"In Scenario 2, an urgent caller speaks rapidly at 3.9 words per second. Rather than responding with static sluggish audio, VaniSTU's pace controller automatically accelerates Gnani Timbre to 1.15x speed, matching the caller's tempo."* | Telemetry badge updates from 1.00x to 1.15x; accelerated TTS response. |
| **00:34 - 00:46** | **Scenario 3:** `Car Horn During Agent` | *"In Scenario 3, a loud car horn blares while the agent is speaking. Energy VAD on B0 triggers a false barge-in and cuts the agent off. VaniSTU's spectral filters classify the sound as NON_SPEECH and block the interruption in under 2ms."* | B0 logs false barge-in; VaniSTU logs `BLOCK_BARGE_IN`; agent speech finishes uninterrupted. |
| **00:46 - 00:58** | **Scenario 4:** `Real Human (MUCS)` | *"In Scenario 4, we test an unscripted real human recording from the Microsoft MUCS dataset. When the human hesitates for 800ms after 'Yadi nahi toh', B0 trips and loses the thought. VaniSTU recognizes the natural hesitation, holds the turn, and captures the full question."* | B0 cuts off at 1.3s (`FAIL`); VaniSTU delivers full human sentence at 5.4s (`PASS`). |
| **00:58 - 01:10** | **Scenario 5:** `Delhi Bazaar Noise` | *"In Scenario 5, speech is mixed with authentic Delhi street noise at 8 dB SNR. Amidst rickshaws and market commotion, the caller pauses mid-sentence. B0 cuts off at 500ms, while VaniSTU's Hankel filters reject background noise and resolve the full turn."* | B0 cuts off at 3.4s; VaniSTU delivers full question at 6.2s. |
| **01:10 - 01:20** | Architecture Diagram & Specs Footer | *"VaniSTU: a 45,000-parameter Hankel spectral transform unit running in 1.4 ms CPU latency next to Gnani Prisma and Timbre. Built for real Indian telephony."* | Spectral architecture diagram, parameters badge, GitHub URL. |
