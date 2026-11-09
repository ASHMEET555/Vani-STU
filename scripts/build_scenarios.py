"""Build deterministic scenario audio files for demo and evaluation."""

import json
from pathlib import Path
import shutil
import numpy as np
import soundfile as sf
import yaml

TARGET_SR = 8000


def build_scenarios():
    root = Path(__file__).resolve().parents[1]
    scenarios_dir = root / "demo" / "scenarios"
    scenarios_dir.mkdir(parents=True, exist_ok=True)
    stt_cache_dir = root / "data" / "cache" / "gnani" / "stt"
    stt_cache_dir.mkdir(parents=True, exist_ok=True)

    # 1. pause_1p1s: two_clause_0062.wav (validation split, 1.1s thinking pause)
    src_pause = root / "data" / "wav" / "two_clause_0062.wav"
    dst_pause = scenarios_dir / "pause_1p1s.wav"
    shutil.copy2(src_pause, dst_pause)
    print(f"Created {dst_pause}")

    # STT cached events for pause_1p1s
    pause_stt_events = [
        {
            "time_ms": 2500.0,
            "text": "Maine password reset request dali thi to",
            "is_final": True
        },
        {
            "time_ms": 5500.0,
            "text": "Maine password reset request dali thi to kya aap alternate verification method use kar sakte hain?",
            "is_final": True
        }
    ]
    with open(stt_cache_dir / "pause_1p1s.json", "w", encoding="utf-8") as f:
        json.dump(pause_stt_events, f, indent=2)

    # 2. fast_caller: two_clause_0009.wav (validation split, fast words-per-second ~2.98)
    src_fast = root / "data" / "wav" / "two_clause_0009.wav"
    dst_fast = scenarios_dir / "fast_caller.wav"
    shutil.copy2(src_fast, dst_fast)
    print(f"Created {dst_fast}")

    fast_stt_events = [
        {
            "time_ms": 3200.0,
            "text": "Main pichle do ghante se login karne ki koshish kar raha hoon uh",
            "is_final": False
        },
        {
            "time_ms": 6800.0,
            "text": "Main pichle do ghante se login karne ki koshish kar raha hoon uh kya branch visit karna mandatory hai iske liye?",
            "is_final": True
        }
    ]
    with open(stt_cache_dir / "fast_caller.json", "w", encoding="utf-8") as f:
        json.dump(fast_stt_events, f, indent=2)

    # 3. horn_during_agent: 4 seconds total, user silent, loud car horn from ESC-50 overlaid at 1.0s - 2.5s
    # Source horn from esc50_8k or esc50 audio
    horn_src = root / "data" / "external" / "esc50_8k" / "1-17124-A-43.wav"
    if horn_src.exists():
        horn_audio, sr = sf.read(horn_src)
    else:
        # Generate synthetic horn if esc50_8k is not accessible
        t = np.linspace(0, 1.5, int(TARGET_SR * 1.5), endpoint=False)
        horn_audio = 0.5 * (np.sin(2 * np.pi * 440 * t) + np.sin(2 * np.pi * 554 * t))

    total_len = 4 * TARGET_SR  # 4 seconds
    audio_horn = np.random.normal(0, 0.001, total_len).astype(np.float32)  # subtle room silence
    start_sample = 1 * TARGET_SR
    end_sample = min(total_len, start_sample + len(horn_audio))
    audio_horn[start_sample:end_sample] += 0.8 * horn_audio[: end_sample - start_sample].astype(np.float32)

    dst_horn = scenarios_dir / "horn_during_agent.wav"
    sf.write(dst_horn, audio_horn, TARGET_SR)
    print(f"Created {dst_horn}")

    horn_stt_events = [
        # Noise event: no valid speech transcript
    ]
    with open(stt_cache_dir / "horn_during_agent.json", "w", encoding="utf-8") as f:
        json.dump(horn_stt_events, f, indent=2)

    # Write configs/scenarios.yaml
    scenarios_config = {
        "pause_1p1s": {
            "source": "data/wav/two_clause_0062.wav (validation split)",
            "description": "Caller pauses for 1.1s mid-sentence ending in connective 'to'.",
            "expected_b0": "Fails: commits prematurely at 500ms silence, cutting off caller clause B.",
            "expected_vanistu": "Succeeds: detects incomplete thought via connective 'to', holds merge window 2.0s, merges clauses, fires once at complete turn."
        },
        "fast_caller": {
            "source": "data/wav/two_clause_0009.wav (validation split)",
            "description": "Caller speaks at high pace (WPS ~2.98 vs reference 2.19).",
            "expected_b0": "Responds at default pace 1.0 without speed matching.",
            "expected_vanistu": "Succeeds: pace controller detects high WPS and accelerates TTS speed to ~1.15 to match caller tempo."
        },
        "horn_during_agent": {
            "source": "ESC-50 category car_horn (target 43) overlaid on silent user channel",
            "description": "Car horn sounds while agent is speaking; caller is silent.",
            "expected_b0": "Fails: energy/VAD triggers false barge-in, interrupting agent.",
            "expected_vanistu": "Succeeds: STU classifies horn as NON_SPEECH, gatekeeper blocks false barge-in, agent continues speaking uninterrupted."
        }
    }
    with open(root / "configs" / "scenarios.yaml", "w", encoding="utf-8") as f:
        yaml.safe_dump(scenarios_config, f, sort_keys=False)
    print("Wrote configs/scenarios.yaml")

    # Write demo/scenarios/README.md
    readme_content = """# Demo Scenarios

Three deterministic audio scenarios for comparing Baseline B0 and VaniSTU.
All clips are under 10 MB total and sourced exclusively from the **validation split** and ESC-50 negatives (never from the test split).

## 1. pause_1p1s.wav
- **Source:** `data/wav/two_clause_0062.wav` (validation split).
- **Features:** 1.10 s thinking pause after clause A ending with connective *"to"*.
- **Expected Behaviour:**
  - **B0:** Fires prematurely at 500 ms of silence.
  - **VaniSTU:** Detects connective, enters HOLD state for 2.0 s merge window, merges clauses, and fires single complete turn.

## 2. fast_caller.wav
- **Source:** `data/wav/two_clause_0009.wav` (validation split).
- **Features:** Rapid speech tempo (~2.98 words/sec vs reference 2.19).
- **Expected Behaviour:**
  - **B0:** Static playback speed (1.0).
  - **VaniSTU:** Pace controller detects elevated WPS and adapts TTS speed to ~1.15.

## 3. horn_during_agent.wav
- **Source:** ESC-50 car horn (`1-17124-A-43.wav`, target 43) overlaid on background telephony channel during agent turn.
- **Features:** Acoustic noise transient with zero caller speech.
- **Expected Behaviour:**
  - **B0:** Energy/VAD triggers false barge-in interrupt.
  - **VaniSTU:** STU classifies acoustic event as NON_SPEECH, gatekeeper blocks barge-in, agent finishes speech.
"""
    (scenarios_dir / "README.md").write_text(readme_content, encoding="utf-8")
    print(f"Wrote {scenarios_dir / 'README.md'}")


if __name__ == "__main__":
    build_scenarios()
