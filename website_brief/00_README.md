# VaniSTU Website Content Brief: Master Index

This directory contains the complete technical content brief for an external website builder to design and deploy the VaniSTU presentation website and interactive demo dashboard.

All metrics, scenario outcomes, and claims are derived strictly from evaluated model artifacts and log files. No numbers are rounded or invented.

---

### Index of Files

| File | Purpose & Contents | Primary Source Files |
| :--- | :--- | :--- |
| **`00_README.md`** | Master index and file mapping for the website brief package. | *Self* |
| **`01_project_summary.md`** | Project name, tagline, 1-paragraph problem, 1-paragraph solution, two failure modes with real examples, plain-language architecture, and verbatim limitations quote. | `README.md`, `SPEC.md` (§1–§3, §7–§10), `demo/scenarios/README.md` |
| **`02_metrics.json`** | Comprehensive machine-readable metrics (exact values, units, definitions, sample sizes, Protocol Audit status, Phase 5 original, Phase 5 v2 recalibrated results, and Phase 3 pre-registered gate outcomes). Generated programmatically via `website_brief/tools/build_metrics.py`. | `docs/PROTOCOL_AUDIT.md`, `eval/results/phase5.json`, `eval/results/phase5_v2.json`, `eval/results/real_mucs_eval.json`, `eval/results/phase3_final.json`, `eval/results/phase3.json`, `eval/results/final_selection.json`, `configs/pace.yaml`, `data/splits.json` |
| **`03_scenarios.json`** | Deep-dive metadata for the demonstration scenarios (`pause_1p1s`, `fast_caller`, `horn_during_agent`), including exact audio sources, durations, transcripts, expected behaviors, logged outcomes, and frame-by-frame state transitions. Generated via `website_brief/tools/build_scenarios_json.py`. | `configs/scenarios.yaml`, `logs/scenarios/summary.json`, `logs/scenarios/*.jsonl`, `demo/scenarios/README.md` |
| **`04_audio/`** | Scenario audio assets: copies of `pause_1p1s.wav`, `fast_caller.wav`, and `horn_during_agent.wav`. Includes `manifest.json` detailing sample rates, byte sizes, and sources, along with ffmpeg availability status. | `demo/scenarios/*.wav` |
| **`05_probability_timeline.json`** | Time-series probability export ($P(\text{SPEECH})$, $P(\text{NON\_SPEECH})$, $P(\text{PAUSE})$, $P(\text{END})$) at 50 Hz (20 ms hop length) across 428 frames for scenario `pause_1p1s` to power real-time web charts. Generated via `website_brief/tools/export_timeline.py`. | `logs/scenarios/pause_1p1s_vanistu.jsonl` |
| **`06_figures/`** | Visual assets: `tradeoff.png`, `prob_timeline.png`, and Playwright browser UI screenshots (`phase4_initial.png`, `phase4_scenario1_pause.png`, `phase4_scenario2_fast.png`, `phase4_scenario3_horn.png`), accompanied by factual captions in `captions.md`. | `docs/tradeoff.png`, `docs/prob_timeline.png`, `docs/screens/*.png` |
| **`07_brand_and_credits.md`** | UI color palette specifications (Dark Graphite & Electric Teal vs Clean Light, marked undecided), hackathon track metadata, submission deadline, model attribution, and dataset licensing terms. | `static/styles.css`, `README.md`, `IMPLEMENTATION_PLAN.md`, `SPEC.md` |
| **`08_claims_and_honesty.md`** | Strict copywriter guidance classifying all potential marketing/technical statements into `SUPPORTED`, `NOT SUPPORTED`, or `MANDATORY LIMITATION`. | `eval/results/phase5_v2.json`, `eval/results/phase5.json`, `eval/results/phase3_final.json`, `README.md`, `docs/PROTOCOL_AUDIT.md` |
| **`09_do_not_share.md`** | Security restrictions listing private keys, credential files, raw cache dumps, and absolute local paths that must never appear on public sites, with verification audit results. | `.env`, `.gitignore` |
| **`10_limitations_v2.md`** | Complete, honest disclosure of engineering limitations: validation target not met (17.2% vs $\le 10\%$), single test speaker, 69.2% frame accuracy on real MUCS audio, barge-in not measurable on test labels, scenario-tuned RMS transient filter, and Phase 3 pre-registered gate failure with hybrid fallback. | `configs/final_v2.yaml`, `eval/results/phase5_v2.json`, `eval/results/real_mucs_eval.json`, `eval/results/phase3_final.json`, `docs/PROTOCOL_AUDIT.md` |

---

### Extraction Tools Included (`website_brief/tools/`)
- `build_metrics.py`: Reads result JSONs and generates `02_metrics.json`.
- `build_scenarios_json.py`: Compiles scenario logs into `03_scenarios.json`.
- `copy_audio.py`: Duplicates demo audio and builds `04_audio/manifest.json`.
- `export_timeline.py`: Transforms scenario log probabilities into `05_probability_timeline.json`.
