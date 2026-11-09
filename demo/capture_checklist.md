# Video Capture Checklist (For Human Presenter)

Use this checklist to record the submission video cleanly in under 5 minutes.

## 1. Setup & Environment
- [ ] Start demo server: run `./scripts/run_demo.ps1` (Windows) or `./scripts/run_demo.sh` (Linux/Mac).
- [ ] Open Chrome or Edge at `http://localhost:8000`.
- [ ] Set browser zoom to 100% and window resolution to 1920x1080.
- [ ] Verify `Replay Mode` and `Connected` badges are visible at top right.

## 2. Screen & Audio Recording
- [ ] Screen recording tool: OBS Studio, QuickTime, or Windows Game Bar (Win+Alt+R).
- [ ] System audio enabled (so browser scenario audio and TTS are recorded clearly).
- [ ] Microphone level checked (no clipping, low background room noise).

## 3. Rehearsal Sequence
- [ ] **Scene 1:** Start on `Scenario 1: 1.1s Thinking Pause`. Click "Run Scenario". Verify B0 cut-off banner appears and VaniSTU holds and merges.
- [ ] **Scene 2:** Click `Scenario 2: Fast Caller`. Click "Run Scenario". Point cursor at TTS Speed badge accelerating to 1.15x.
- [ ] **Scene 3:** Click `Scenario 3: Car Horn During Speech`. Click "Run Scenario". Point cursor at `BLOCK_BARGE_IN` event log.
- [ ] **Scene 4:** Scroll down smoothly to show the Problem-Solution architecture grid and Honest Limitations.

## 4. Post-Recording
- [ ] Verify video duration is between 55 and 65 seconds (strict limit).
- [ ] Confirm audio voiceover is audible over the scenario audio playback.
- [ ] Export as MP4 (1080p, H.264).
- [ ] Upload to YouTube (Unlisted) or Google Drive (public view access) for submission link.
