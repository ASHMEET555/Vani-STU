# VaniSTU Website Audit Report

**Date:** 2026-11-15  
**Auditor:** VaniSTU Local Runtime & Voice Demo Pass  
**Branch:** `website-emergent`  
**Commit:** `02cec25`

---

## 1. File Tree & Package Scripts

### `website/` File Structure
```
website/
├── .gitignore
├── index.html
├── package.json
├── README.md
├── tsconfig.json
├── tsconfig.node.js
├── vite.config.ts
├── yarn.lock
├── public/
│   └── breif/                   [DEFECT: Misspelled folder name; missing audio WAVs]
│       ├── 02_metrics.json
│       ├── 03_scenarios.json
│       ├── 05_probability.json
│       ├── captions.json
│       ├── copy.json
│       ├── limitations.json
│       ├── sources.json
│       ├── audio/
│       │   └── manifest.json
│       └── figures/
│           └── tradeoff.png
├── scripts/
│   └── sync-brief.mjs
├── server/
│   ├── main.py
│   └── requirements.txt
└── src/
    ├── App.tsx
    ├── index.css
    ├── main.tsx
    ├── components/
    │   ├── Disclosure.tsx
    │   ├── Footer.tsx
    │   ├── GeminiPanels.tsx
    │   ├── Limitations.tsx
    │   ├── MetricCard.tsx
    │   ├── Nav.tsx
    │   ├── OutcomeCard.tsx
    │   ├── PhoneDemo.tsx
    │   ├── ProbabilityChart.tsx [DEFECT: Exact duplicate of PhoneDemo.tsx]
    │   └── ScenarioPicker.tsx
    ├── lib/
    │   ├── brief.ts
    │   ├── format.ts
    │   └── gemini.ts
    └── pages/
        ├── Examples.tsx
        └── Landing.tsx
```

### `package.json` Scripts
- `"dev"`: `vite --host 0.0.0.0 --port 3000`
- `"build"`: `tsc -p tsconfig.json --noEmit && vite build`
- `"preview"`: `vite preview --host 0.0.0.0 --port 3000`
- `"typecheck"`: `tsc -p tsconfig.json --noEmit`
- `"sync-brief"`: `node scripts/sync-brief.mjs`
- `"gemini-server"`: `python server/main.py`

---

## 2. Build Output & Compilation Errors

### Heading: Build
Execution: `tsc -p tsconfig.json --noEmit && vite build`

```text
> vanistu-website@1.0.0 build
> tsc -p tsconfig.json --noEmit && vite build

src/pages/Examples.tsx(249,35): error TS2322: Type '{ timeline: ProbabilityTimeline; currentTime: number; onScrub: (value: any) => void; }' is not assignable to type 'IntrinsicAttributes & PhoneDemoProps'.
  Property 'timeline' does not exist on type 'IntrinsicAttributes & PhoneDemoProps'.
src/pages/Examples.tsx(249,89): error TS7006: Parameter 'value' implicitly has an 'any' type.
```

### Root Cause Analysis
1. **Duplicate File Content:** `website/src/components/ProbabilityChart.tsx` was generated as an exact clone of `PhoneDemo.tsx`. It exports `PhoneDemoProps` (`{ scenarios: ScenarioMap; metrics?: MetricsBrief }`) and the `PhoneDemo` component, instead of the 4-class probability timeline curve.
2. **Type Mismatch:** In `website/src/pages/Examples.tsx` line 249, `<ProbabilityChart timeline={timeline} currentTime={chartTime} onScrub={(value) => setChartTime(value)} />` fails TypeScript type-checking.

---

## 3. Runtime & Console Errors (Dev Server)

1. **SPA JSON Fallback Syntax Error:**
   - When fetching `/brief/02_metrics.json`, `/brief/03_scenarios.json`, etc., Vite responded with HTTP 200 serving `index.html` because the static folder was misspelled as `public/breif/` instead of `public/brief/`.
   - Browser Error: `SyntaxError: Unexpected token '<', "<!doctype "... is not valid JSON`.
   - Result: All React Query hooks failed, causing metrics, captions, limitations, and scenarios to render as `"not available"`.
2. **Missing Favicon:**
   - HTTP 404 on `http://127.0.0.1:3000/favicon.ico`.

---

## 4. Screenshot Gap Analysis (`website_brief/emergent/`)

Comparing code against emergent screenshots:

| Screenshot | Feature in Screenshot | Status in Code | Gap / Defect |
|---|---|---|---|
| `image-1.png` | Scenario Picker (3 playable cards) | Implemented in `ScenarioPicker.tsx` | Data failed to load due to `public/breif` typo. |
| `image-2.png` | Unavailable Scenario Cards (`mucs_real_human`, `delhi_bazaar_noise`) | Implemented in `ScenarioPicker.tsx` | Matches visual design once brief JSON is served. |
| `image-3.png` | **Four-Class Probabilities SVG Line Chart** (`pause_1p1s`) | **BROKEN / MISSING** | `ProbabilityChart.tsx` was a clone of `PhoneDemo.tsx`; did not render the SVG 4-class curves, playhead cursor, or frame probability stats box visible in screenshot. |
| `image-4.png` / `image-5.png` | Landing Page Two-Phone Storyboard (`PhoneDemo.tsx`) | Implemented in `PhoneDemo.tsx` | Play button failed to play audio because audio WAVs were not in `public/brief/audio/`. |

---

## 5. Audio File Verification

- **Code Expectations:**
  - `/brief/audio/pause_1p1s.wav`
  - `/brief/audio/fast_caller.wav`
  - `/brief/audio/horn_during_agent.wav`
- **Current `website/public/` State:**
  - `public/breif/audio/` contained only `manifest.json`. **All 3 WAV files were MISSING**.
- **Source Verification:**
  - Audio files exist in `website_brief/04_audio/`:
    - `pause_1p1s.wav` (137,068 bytes, 8.564s, 8000 Hz)
    - `fast_caller.wav` (102,412 bytes, 6.398s, 8000 Hz)
    - `horn_during_agent.wav` (88,492 bytes, 5.528s, 8000 Hz)
  - Running `sync-brief.mjs` properly targets `public/brief/audio/*.wav`.

---

## 6. Scenario List Verification

- **Brief Scenarios (`website_brief/03_scenarios.json`):**
  1. `pause_1p1s`: Hinglish Thinking Pause (8.564s)
  2. `fast_caller`: Fast Tempo Caller (6.398s)
  3. `horn_during_agent`: Acoustic Noise / Car Horn Transient (5.528s)
- **Code Scenarios:**
  - Matches `website_brief/03_scenarios.json` exactly.
  - The UI additionally surfaces `mucs_real_human` and `delhi_bazaar_noise` as unavailable reference cards per spec.

---

## 7. Two-Phone Animation & Audio Sync

- **Silent Loop:** Animation loop using `requestAnimationFrame` works as default.
- **Audio Playback:**
  - Clicking "Play replay" triggers `audio.play()`, which currently fails because the audio file is missing (404 returning HTML).
  - Animation synchronization requires `/brief/audio/${id}.wav` to be present and served with valid MIME type `audio/wav`.


---

## 8. Verification & Resolution Summary

### Fixes Applied
1. **Public Audio & Brief Sync:**
   - Synced JSONs and WAVs from `website_brief/` into `website/public/brief/`.
   - Removed misspelled legacy `public/breif` directory.
2. **Probability Chart Re-implementation (`src/components/ProbabilityChart.tsx`):**
   - Replaced accidental duplicate of `PhoneDemo.tsx` with proper 4-class SVG probability curve (`P(SPEECH)`, `P(NON_SPEECH)`, `P(PAUSE)`, `P(END)`), scrubbing playhead line, and metric stats box matching `emergent/image-3.png`.
3. **Scenario Storyboard Integration (`src/components/PhoneDemo.tsx`):**
   - Updated `BEAT_ORDER` to `['pause_1p1s', 'fast_caller', 'horn_during_agent']` so all 3 scenarios from `03_scenarios.json` are played sequentially.
   - Synchronized silent looping storyboard `beatIndex` with cumulative duration timeline.
   - Tied play/pause audio state to current beat elapsed position.
4. **Server-Side Gemini Route (`vite.config.ts` & `server/main.py`):**
   - Implemented server-side dev middleware in `vite.config.ts`:
     - `GET /api/health`: reports `{ ok: true, model: "gemini-2.5-flash", provider: "google", key_present: bool, grounding_files: [...] }`.
     - `POST /api/agent-reply` & `POST /api/ask`: returns 503 `{ detail: "Gemini not configured" }` when key is absent; streams SSE when key is present.
     - Enforces prompt constraints (`[Gemini-generated, not recorded]`, facts grounded strictly in `website_brief/`).
   - Refactored `server/main.py` to use official `google-genai` and port 8001; created `.env.example`.
   - Audited production build bundle: verified 0 API keys, 0 local disk paths (`C:\`, `E:\`), and 0 leaked cache references.
5. **Mobile Viewport Test:**
   - Resized to 375px mobile viewport in Playwright: verified `hasHorizontalOverflow: false` across both `/` and `/examples`.
