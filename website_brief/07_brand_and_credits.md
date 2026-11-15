# Brand Guidelines & Project Credits

---

### Brand Palette Options

*(Note: No palette has been formally selected by the user yet; both options are listed below and marked **UNDECIDED**).*

#### Option 1: Dark Graphite & Electric Teal (Implemented in Repo UI)
- **Status:** Implemented in `static/styles.css`
- **Design Philosophy:** Technical, modern telephony command center, dark mode optimized for oscilloscope canvases and wave meters.
- **Color Values:**
  - Background Canvas: `#0B0D10` (`--bg-primary`)
  - Surface / Card: `#12151B` (`--bg-card`)
  - Elevated Card: `#181C24` (`--bg-card-subtle`)
  - Border Subtle: `#23272F` (`--border-color`)
  - Border Focus: `#374151` (`--border-focus`)
  - Primary Text: `#E8EAED` (`--text-primary`)
  - Secondary Text: `#9CA3AF` (`--text-secondary`)
  - Muted Text: `#6B7280` (`--text-muted`)
  - Primary Accent (Teal): `#2DD4BF` (`--accent-teal`)
  - Teal Dark Shade: `#0F766E` (`--accent-teal-dark`)
  - Warning Accent (Amber / Pause): `#F59E0B` (`--accent-amber`)
  - Critical Accent (Red / B0 Fail): `#EF4444` (`--accent-red`)
  - Secondary Blue (Speech): `#38BDF8` (`--accent-blue`)
  - Purple Accent: `#A855F7` (`--accent-purple`)
- **Typography:**
  - Body: `'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif`
  - Monospace (Metrics / Logs): `'JetBrains Mono', monospace`

#### Option 2: Clean Telephony Light (Alternative)
- **Status:** Proposed Alternative (Undecided)
- **Design Philosophy:** Clean white enterprise SaaS, high-contrast readable telecom documentation aesthetic.
- **Color Values:**
  - Background Canvas: `#FFFFFF`
  - Surface / Card: `#F8FAFC`
  - Border: `#E2E8F0`
  - Primary Text: `#0F172A`
  - Secondary Text: `#475569`
  - Primary Accent (Deep Teal): `#0D9488`
  - Warning Accent: `#D97706`
  - Critical Accent: `#E11D48`

---

### Hackathon & Submission Metadata

- **Competition / Hackathon:** Great Indian AI Internship Challenge 2026 (Gnani.ai)
- **Targeted Tracks:**
  - Noise Canceller
  - Mixed Vibes
  - Jugaad Genius
  - Solo Ninja
  - *(Optional: Small Town, Big Build)*
- **Team Name:** Not available in repository (solo contributor, "Solo Ninja" track)
- **Submission Deadline:** `10 Nov 2026, 11:59 PM IST — confirm on gnani.ai/internship` (Source: `IMPLEMENTATION_PLAN.md`)

---

### Models & External Services

| Role | Component / Model Name | Execution Mode in Repo |
| :--- | :--- | :--- |
| **Speech-to-Text (ASR)** | **Gnani Prisma v2.5** (8 kHz narrow-band telephony streaming) | Live-ready & tested; default replay cache |
| **Text-to-Speech (TTS)** | **Gnani Timbre v2.5** (voice `Poorvi`, dynamic speed 0.85–1.15) | Live-ready & tested; default replay cache |
| **Language Model (LLM)** | **Ollama** (`qwen2.5:3b-instruct`) | Scripted fallback table (`data/cache/llm/replies.json`) when local Ollama offline |
| **Acoustic Gatekeeper** | **VaniSTU** (2-layer Hankel Spectral Transform Unit, 45,124 params) | Local PyTorch model (`checkpoints/final/v2_seed42.pt`) |

---

### Dataset Licenses & Legal Terms

- **Code:** MIT License (per `README.md`)
- **ESC-50 Dataset:** Creative Commons Attribution-NonCommercial 3.0 Unported ([CC BY-NC 3.0](https://creativecommons.org/licenses/by-nc/3.0/)) — Environmental sound dataset used for non-speech noise negatives (car horns, sirens, dogs).
- **Bitext Customer Support Intent Dataset:** Creative Commons Attribution 4.0 International ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)) — Customer support queries used as source corpus for two-clause Hinglish sentences.
- **Gnani.ai APIs:** Subject to [Gnani.ai Terms of Service](https://gnani.ai) (Prisma STT and Timbre TTS proprietary endpoints).
- **Telephony Photography:** Free commercial use under Pexels / Unsplash content license (`static/call_center.png`).
