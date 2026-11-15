# Do Not Share: Privacy & Security Restrictions

This document specifies restricted assets, private keys, local system paths, and internal files that **must never be published** on a public website, GitHub repository, or client-facing dashboard.

---

### 1. Restricted Files & Sensitive Assets

| Restricted Asset | Location in Repo | Reason for Restriction |
| :--- | :--- | :--- |
| **`.env` File** | `.env` | Contains live secret credentials, specifically `GNANI_API_KEY`. |
| **API Keys** | `GNANI_API_KEY` | Private commercial credential for Gnani.ai voice services (`api.vachana.ai`). |
| **Raw Provider Cache Dumps** | `data/cache/gnani/`, `data/cache/llm/` | Contains raw intermediate binary payloads and provider metadata. |
| **Absolute Local Paths** | Windows drive letter paths (such as disk drives followed by colon-backslash) | Leaks local machine directory structure and username. All public references must use clean repo-relative paths (e.g. `data/wav/`). |
| **Checkpoints & Model Binaries** | `checkpoints/final/*.pt` (large binary files) | Weight checkpoints (~213 KB each) should be hosted via release assets, not raw website static directories. |
| **Augmented Training Data** | `data/wav_aug/`, `data/external/esc50/` (gigabytes) | Large local dataset storage not intended for direct web distribution. |

---

### 2. Audit & Verification of `website_brief/`

An automated security audit was conducted across all files within `website_brief/`:
1. **API Key Values:** The value of `GNANI_API_KEY` was scanned across all files in `website_brief/`. **0 occurrences found.**
2. **Absolute Windows File Paths:** Grepped for patterns matching drive root letters followed by colon-backslash. **0 occurrences found** in documentation and data files (all paths formatted as repository-relative paths).

---

### 3. Guidelines for the External Website Builder

1. **Never hard-code API keys** into client-side JavaScript, HTML attributes, or public server configuration files.
2. **Keep the demo in replay mode** for public web traffic, using the deterministic cached JSON responses in `website_brief/03_scenarios.json` and `website_brief/05_probability_timeline.json` to prevent API token depletion or rate-limiting.
3. **Always display the honest limitations section** (synthetic data, 14 test pauses, failed acoustic gate with hybrid fallback in force) prominently in the project overview.
