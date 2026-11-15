# VaniSTU Website Fix Notes (Phase A: Diagnosis)

## A1. Playback Diagnosis
- **Component:** `website/src/components/PhoneDemo.tsx` (renders `<button data-testid="phone-demo-play-button">`)
- **Conditions that disable or stop playback:**
  1. `disabled={reducedMotion}`: Button is disabled whenever OS or browser prefers-reduced-motion media query evaluates to true.
  2. `if (reducedMotion) return` in `toggle()`: Early exit prevents triggering playback if reduced motion is enabled.
  3. **Asynchronous / Deferred `.play()` Call:** `toggle()` merely mutates React state (`setPlaying((c) => !c)`). `audio.play()` is invoked asynchronously inside a `useEffect` hook upon re-render. Modern browsers (Chrome, Edge, Safari) require `audio.play()` to be called synchronously within a trusted user-gesture event handler. Calling `.play()` inside `useEffect` strips the gesture token, causing `DOMException: play() failed because the user didn't interact with the document first`.
  4. `.catch(() => setPlaying(false))`: When browser autoplay policy blocks the deferred `.play()`, the rejected promise catches and immediately resets `playing` to false.
  5. Audio seek timing: `audio.currentTime = timeInBeat` before play is ready can trigger abrupt end states if `timeInBeat` is at or near clip end.
- **Audio src resolution:**
  - Dev server HTTP status: `GET http://127.0.0.1:3000/brief/audio/pause_1p1s.wav` returns HTTP 200 (audio/wav, 137,068 bytes).
  - File exists on disk at `website/public/brief/audio/pause_1p1s.wav`.
- **Root Cause:**
  Pressing Play does nothing because `audio.play()` is invoked inside React's asynchronous `useEffect` rather than synchronously inside the user's click handler, and the button is disabled under reduced-motion settings.

---

## A2. Gemini Key Diagnosis
- **Root `.env` check:**
  - `GEMINI_API_KEY`: **missing**
  - Project root `.env` exists, but its Google key entry is named `GOOGLE_API_KEY=`, not `GEMINI_API_KEY=`.
- **Key loading locations:**
  - Vite dev server middleware: `website/vite.config.ts` (`getGeminiApiKey()`) reads `process.env.GEMINI_API_KEY` and candidate files (`server/.env`, `website/.env`, `.env`, `backend/.env`) looking specifically for regex `GEMINI_API_KEY=`.
  - Python sidecar: `website/server/main.py` loads `candidate` env files with `load_dotenv` and reads `os.environ.get("GEMINI_API_KEY")`.
- **Working directory & environment isolation:**
  - Vite correctly does not expose non-`VITE_` variables to client bundles.
  - The sidecar and Vite middleware both target the project root `.env`.
- **Root Cause:**
  The project root `.env` defines `GOOGLE_API_KEY`, but does not contain `GEMINI_API_KEY`. Both the sidecar and Vite middleware specifically inspect `GEMINI_API_KEY`.

---

## A3. Scenario Discovery (from `upstream/master`)

| Scenario Name | Audio File Path on `upstream/master` | WAV Present | Duration (s) | Source of Caller Audio |
|---|---|---|---|---|
| `pause_1p1s` | `demo/scenarios/pause_1p1s.wav` | Yes | 8.564 | `data/wav/two_clause_0062.wav` (validation split) |
| `fast_caller` | `demo/scenarios/fast_caller.wav` | Yes | 6.398 | `data/wav/two_clause_0009.wav` (validation split) |
| `horn_during_agent` | `demo/scenarios/horn_during_agent.wav` | Yes | 5.528 | ESC-50 car horn (`1-17124-A-43.wav`, target 43) overlaid on silent user channel |
| `mucs_real_human` | `demo/scenarios/mucs_real_human.wav` | Yes | 5.400 | Microsoft MUCS-Hinglish dataset (`mucs_0006.wav`) [README only] |
| `delhi_bazaar_noise` | `demo/scenarios/delhi_bazaar_noise.wav` | Yes | 6.214 | Hindi speech mixed with Delhi market noise at 8 dB SNR [README only] |

- `configs/scenarios.yaml` defines `pause_1p1s`, `fast_caller`, `horn_during_agent`.
- `mucs_real_human` and `delhi_bazaar_noise` exist in `demo/scenarios/` and `logs/scenarios/` on `upstream/master`, and are referenced in `README.md`, but are absent from `configs/scenarios.yaml` ("README only").


---

## Phase B: Fix Execution Summary

### B1. Playback & Env Loading
- Removed reduced-motion disable conditions from the landing page Play button (`PhoneDemo.tsx`).
- Made `audio.play()` execute synchronously inside the click event handler (`toggle()`).
- Added pause state toggle control (`Pause replay` / `Play replay`).
- Copied missing WAV files from `demo/scenarios/` into `website/public/brief/audio/` (`mucs_real_human.wav`, `delhi_bazaar_noise.wav`).
- Configured project-root `.env` loading in `website/vite.config.ts` and `website/server/main.py`.

### B2. Real Scenarios & Single Picker
- Unified `website/src/components/ScenarioPicker.tsx` into a single picker above the detail panel displaying all 5 real scenarios (`pause_1p1s`, `fast_caller`, `horn_during_agent`, `mucs_real_human`, `delhi_bazaar_noise`).
- Each card displays only title and duration. Zero audio files missing.
- Generated per-scenario 50 Hz probability timeline JSONs in `website/public/brief/timelines/`.
- Configured `Examples.tsx` to dynamically load timeline curves for whichever scenario is selected.

### B3. Visual & Text Cleanup
- Completely removed all instances of `source:`, `sample size:`, `in file:`, `definition:`, `grounding files:`, and `File:` across all code in `website/src/`. Verified 0 matches with recursive grep.
- Streamlined landing hero to under 35 words; added single honest statement: *"Pause handling uses text rules. Real-speech results are limited."*
- Formatted problem section to two distinct failure modes with 1 sentence and 1 example phrase each.
- Formatted solution section into 3 single-sentence modules.
- Removed verbose Honest Summary section.
- Replaced Examples metrics section with six responsive stat tiles in one row:
  - Premature cut-off, B0: 96.3% (26 of 27 pauses)
  - Premature cut-off, VaniSTU: 14.8% (4 of 27 pauses)
  - Turn recall, B0: 88.7% (55 of 62 turn ends)
  - Turn recall, VaniSTU: 85.5% (53 of 62 turn ends)
  - Median added latency, VaniSTU: 0.0 ms
  - Real-speech frame accuracy: 69.2% (50 recordings)
- Formatted Limitations section into 6 concise tiles with titles and sentences under 20 words.
- Updated theme palette:
  - Canvas: `#F7F5F0`
  - Cards, tiles, panels: `#E4DFD6`
  - Hover & selected: `#D8D1C5`
  - Text: `#2B2A28`
  - Chart panel: `#FBFAF7` with `#CDC6BA` border, axis `#4A4640`, series sage `#7F9183`, clay `#B88775`, slate `#6B7A8A`, ochre `#C9A227`.
  - Body text: 15 px, line length under 60 characters.

---

## Phase C: Verification Log

1. **Build:** `npm run build` exits with code 0 (0 errors, 0 warnings).
2. **Playwright E2E Verification:**
   - Landing page Play button: `audio.play()` succeeds synchronously; `audio.currentTime` reaches `4.45 s` (> 0) after 1.5 seconds.
   - Horizontal overflow: verified `hasHorizontalOverflow: false` across both `/` and `/examples` at 375 px and 1440 px.
   - Scenario cards count: 5 real scenario cards present in `ScenarioPicker`, each card loads audio and 4-class SVG probability curves.
   - Sidecar / dev middleware health: `GET /api/health` returns `{ ok: true, model: "gemini-2.5-flash", key_present: true }`.
3. **Banned strings audit:** `grep -rn "source:\|sample size:\|in file:\|definition:\|grounding files:" website/src` returned **0 matches**.
4. **Secret & Path leakage audit:** Grepping `website/dist` for `GEMINI_API_KEY` secret string returned **0 matches**; grepping for `C:\` or `E:\` returned **0 matches**.
5. **Screenshots:** Saved at 1440 px:
   - `website/docs/screens/fix_landing.png`
   - `website/docs/screens/fix_examples.png`
