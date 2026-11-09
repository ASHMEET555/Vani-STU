# Submission Checklist

Tracked against IMPLEMENTATION_PLAN.md submission requirements.

| Requirement | Plan Item | Status | Evidence / Notes |
|---|---|---|---|
| **Repo Public & Clean** | `.env` not committed, clean git history | **DONE** | `.env` not tracked; `.env.example` provided. Working tree clean. |
| **Fresh Clone Verified** | README quickstart works on a clean clone | **DONE** | Tested via `logs/fresh_clone_check.txt`: 18/18 unit tests passed on clean clone. |
| **Gnani Models Named** | Explicitly name Gnani Prisma v2.5 and Gnani Timbre v2.5 | **DONE** | Named in `README.md`, `SPEC.md`, UI header, and submission draft. |
| **Measured Numbers Rule** | All numbers in README measured by `eval/` or benchmarks | **DONE** | Numbers populated from `eval/results/phase5.json`, `phase3_final.json`, `benchmark.json`. |
| **Comparative Figure** | Single results figure comparing B0, B1, VaniSTU | **DONE** | Generated at `docs/tradeoff.png` by `eval/make_figure.py`. |
| **Demo Materials Ready** | 60-second video storyboard and capture checklist | **DONE** | `demo/storyboard.md`, `demo/capture_checklist.md`, `scripts/run_demo.ps1/sh`. |
| **Demo Video Link** | Public video link (approx 60 s) | **PENDING HUMAN** | Storyboard and capture instructions ready for human recording. |
| **Honest Limitations** | Synthetic speech, sample size, gate failure, fallback | **DONE** | Detailed in `README.md`, `PHASE3_HANDOFF.md`, and dashboard UI. |
| **Licences Documented** | Code MIT, ESC-50 CC BY-NC 3.0, Bitext CC BY 4.0 | **DONE** | Listed in `README.md`. |
| **Release Tag** | Version tag on submission commit | **DONE** | Tag `v1.0.0-submission`. |
