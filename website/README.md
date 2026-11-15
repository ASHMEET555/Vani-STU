# VaniSTU — two-page presentation site

A light, editorial two-page site for **VaniSTU: Spectral Turn-Taking for Hinglish Phone Agents**
(Gnani.ai · Great Indian AI Internship Challenge 2026).

- `/` — landing: hero, two-phone storyboard with synced replay audio, problem vs. solution, honest summary.
- `/examples` — scenario picker, detail panel (audio, transcript, probability chart, B0 vs VaniSTU outcomes),
  grouped metrics, every limitation in full, how it was tested, and a provenance panel.

Stack: React 19 + Vite + Tailwind CSS v4 + TanStack Query, charts as plain SVG. Plus a small
FastAPI "sidecar" for the Gemini features. No database, no other backend.

---

## Run it locally

```bash
cd website
npm install          # or: yarn
npm run sync-brief   # copies the publishable brief facts into public/brief/ (see below)
npm run dev          # http://localhost:3000
```

Build and preview a production bundle:

```bash
npm run build        # type-checks, then writes dist/
npm run preview      # serves dist/ on port 3000
```

Optional: the Gemini sidecar (only needed for the two Gemini panels).

```bash
python -m pip install -r server/requirements.txt
cp server/.env.example server/.env     # then put your Google Gemini key in it
python server/main.py                  # listens on 8765 by default
```

In hosted runs the key is supplied through the platform's secure card, the ingress forwards `/api/*`
to the sidecar port, and no key ever reaches the browser — see `website_brief/09_do_not_share.md`.

Useful scripts: `npm run typecheck` (tsc), `npm run sync-brief`, `npm run gemini-server`.

---

## Source files it reads from `website_brief/`

`npm run sync-brief` is the only channel through which content reaches the site. It reads these files
from branch **`freeze-for-website`** and writes JSON copies into `public/brief/`:

| Brief file | What the site takes from it |
| :--- | :--- |
| `01_project_summary.md` | headline, tagline, problem paragraph, the two failure modes with their example phrases, the four architecture components, the plain-language solution paragraph |
| `02_metrics.json` | **every number on both pages** — premature cut-off rates, turn recall, added latency, parameter count, window latency (reported `null` in the brief and shown as *not available*), MUCS accuracy, pace reference, corpus and split sizes, the Phase 3 gate |
| `03_scenarios.json` | the scenario cards, the detail panel, transcripts, expected behaviour, logged outcomes, event timelines and every storyboard timing |
| `04_audio/*.wav` | the recorded 8 kHz scenario audio, played at native rate (no resampling, no `decodeAudioData`) |
| `04_audio/manifest.json` | audio file metadata |
| `05_probability_timeline.json` | the four probability series (50 Hz, 20 ms hop) drawn on the chart, and the text summary beneath it |
| `06_figures/tradeoff.png` | the tradeoff figure |
| `06_figures/captions.md` | the figure caption, verbatim |
| `07_brand_and_credits.md` | model names, hackathon line, team line, licences (footer) |
| `08_claims_and_honesty.md` | the claim boundaries used in every disclosure |
| `10_limitations_v2.md` | the limitations list on `/examples`, parsed item by item |
| `README.md` (repo root, read-only) | used only to name the two scenarios that are referenced there but absent from the brief |

Two prose files (`captions.md`, `10_limitations_v2.md`) are parsed by the sync script rather than
transcribed by hand, so their numbers keep their provenance.

**Provenance guard:** every string that carries a number also declares the exact substring that must
appear in its source file. `npm run sync-brief` fails the build if any of those substrings is missing,
so a number cannot drift into the UI without a source. It also stops (rather than substituting or
synthesising) if `02_metrics.json` or `03_scenarios.json` is missing or malformed, or if a WAV named by
`03_scenarios.json` is not in `04_audio/`.

Not on the branch, shown as *not available* in the UI: `11_ws_contract.md`, `12_frontend_reuse.md`, and
the `mucs_real_human` / `delhi_bazaar_noise` scenarios.

---

## Layout

```
src/
  lib/brief.ts        types mirroring the brief JSON 1:1 + TanStack Query hooks
  lib/gemini.ts       client for the Gemini sidecar (relative /api paths, SSE streaming)
  components/         Nav, Footer, Disclosure, MetricCard, PhoneDemo, ProbabilityChart,
                      OutcomeCard, ScenarioPicker, GeminiPanels, Limitations
  pages/              Landing (/), Examples (/examples)
scripts/sync-brief.mjs  the brief → public/brief/ pipeline with the provenance guard
server/main.py          Gemini sidecar (streaming SSE; key read server-side only)
```

Accessibility notes: all audio transport controls are real buttons with labels, the scrubber is a
labelled range input, charts carry an `aria-label` plus a computed text summary, limitations are never
collapsed behind an accordion, and `prefers-reduced-motion: reduce` stops every animation and shows the
storyboard as a still frame.

Replay only. Nothing on this site claims live-call accuracy: scenario outputs are logged replay
results, and the words *replay* and *recorded* are used for them throughout.
