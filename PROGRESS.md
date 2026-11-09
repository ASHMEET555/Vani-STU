# Project Progress: VaniSTU

## Environment & Hardware Check
- Device: NVIDIA GeForce RTX 4050 Laptop GPU (CUDA True, PyTorch 2.11.0+cu128)
- STU 1-epoch GPU time: ~2.24s (vs ~20-22s on CPU, ~10x speedup)
- Ollama reachable: False -> LLM mode: replay/scripted fallback table
- GNANI_API_KEY present: True -> Gnani mode: live-ready
- Default mode: replay (override with --live)

## Phase 3: Final Model Selection & Calibration (Complete)
- Frozen Config: `configs/final.yaml` ($\tau=0.6, n=2$, barge-in threshold 0.6)
- Checkpoint: `checkpoints/final/v2_seed42.pt` (Rule v2 selected on validation)
- Pre-registered Gates: premature-commit @900 ms $\le 0.05$, END recall @900 ms $\ge 0.80$
- Gate Outcome: **FAIL** (premature-commit 0.5000 > 0.05; END recall 0.9048 $\ge$ 0.80)
- Operational Fallback: VaniSTU acts as acoustic noise/barge-in gate; text rules + merge window handle pauses.
- Pushed tag: `phase3-final-v1`. Pushed to `origin` and `upstream`.

## Phase 4: Duplex Gatekeeper, Server, UI & Scenarios (Complete)
- **Task 4.1 (`feat(ui): text rules for connectives and fillers`):** Implemented connective and filler rules (`configs/text_rules.yaml`, `src/control/text_rules.py`). Tests pass. Commit: `6b5cf8f`.
- **Task 4.2 (`feat(ui): pace controller with calibrated WPS_REF`):** Calibrated `WPS_REF = 2.1884` over 80 validation/train clips (`configs/pace.yaml`, `src/control/pace.py`). Tests pass. Commit: `1f4c384`.
- **Task 4.3 (`feat(ui): duplex gatekeeper state machine`):** Pure state machine implementing SPEC §10 duplex turn-taking (`src/control/gatekeeper.py`). Tests pass. Commit: `4e5ca9f`.
- **Task 4.4 (`feat(server): /ws/call with STU, gatekeeper and telemetry`):** Streaming STU runner, B0 baseline simulator, replay adapters, and WebSocket server (`src/server/app.py`). Bit-level parity test and WebSocket tests pass. Commit: `ed90555`.
- **Task 4.5 (`feat(server): constrained LLM replies`):** Constrained LLM adapter with sentence/digit filters and scripted fallback table (`src/server/llm_adapter.py`). Tests pass. Commit: `6ff9a13`.
- **Task 4.6 (`feat(demo): scenario mode with three deterministic clips`):** Created 3 deterministic scenarios (`pause_1p1s`, `fast_caller`, `horn_during_agent`) from validation split (`demo/scenarios/`, `configs/scenarios.yaml`). Commit: `bcb5d8d`.
- **Task 4.7 (`feat(ui): single-page comparison UI`):** Dark graphite single-page UI with side-by-side B0 vs VaniSTU comparison, real-time probability canvas, and problem-solution section (`static/index.html`, `static/styles.css`, `static/app.js`). Full-page screenshots verified in browser (`docs/screens/`). Commit: `54dc952`.
- **Task 4.8 (`docs(phase4): exit checks and scenario logs`):** All 3 scenarios logged end-to-end to `logs/scenarios/`. B0 failed on 2 scenarios (`pause_1p1s`, `horn_during_agent`), VaniSTU succeeded on all 3 scenarios. Exit goal achieved.

### Scenario Outcomes Logged
| Scenario | Audio Source | Baseline B0 Outcome | VaniSTU Outcome | Exit Status |
|---|---|---|---|---|
| `pause_1p1s` | `two_clause_0062.wav` (val) | **FAIL**: Premature commit at 500 ms pause | **PASS**: Held 2.0 s merge window, merged clauses, fired single complete turn | Target met |
| `fast_caller` | `two_clause_0009.wav` (val) | **PASS**: Static 1.00x default playback | **PASS**: Adapted TTS speed to 1.15x matching caller tempo | Target met |
| `horn_during_agent` | ESC-50 car horn on silent user channel | **FAIL**: False barge-in on horn noise | **PASS**: Blocked barge-in on non-speech horn transient | Target met |

## Phase 5: Evaluation, Release & Verification (Complete)
- **Task 5.1 (`feat(eval): run B0, B1, VaniSTU on test split`):** Evaluated systems on held-out test split. Commit: `a92a1da`.
- **Task 5.2 (`feat(eval): metrics and single results figure`):** Generated `eval/results/phase5.json` and `docs/tradeoff.png`. Commit: `d46d54d`.
- **Task 5.3 (`docs(readme): measured results and final write-up`):** Final measured results, model names, and licenses documented in `README.md`. Commit: `52f98be`.
- **Task 5.4 (`docs(demo): storyboard and capture checklist`):** Storyboard and demo scripts created (`demo/storyboard.md`, `scripts/run_demo.ps1`). Commit: `adeb022`.
- **Task 5.6 (`docs(release): fresh-clone verification`):** Fresh clone verified with 18/18 test suite pass and release checklist. Tag: `v1.0.0-submission`. Commit: `f82443e`.
- **Verification Pass (`docs(verify)`):** Live services tested against Gnani API (STT & TTS verified live). README claims verified against source data. All 41 unit tests passing. Commit: `3944d90`.
