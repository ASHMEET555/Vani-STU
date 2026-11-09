"""Caller pace computation and TTS speed adaptation."""

import json
from pathlib import Path
from typing import Optional
import numpy as np
import yaml

DEFAULT_PACE_CONFIG = Path(__file__).resolve().parents[2] / "configs" / "pace.yaml"


def words_per_second(transcript: str, audio_duration_ms: float) -> float:
    """Calculate words-per-second (WPS) from transcript text and audio duration."""
    if audio_duration_ms <= 0:
        return 0.0
    words = [w for w in transcript.strip().split() if w]
    duration_sec = audio_duration_ms / 1000.0
    return len(words) / duration_sec


def calculate_speech_pace(text: str, audio_duration_ms: float) -> float:
    """Backward compatibility alias for words_per_second."""
    return words_per_second(text, audio_duration_ms)


def load_wps_ref(config_path: Optional[str | Path] = None) -> float:
    path = Path(config_path) if config_path else DEFAULT_PACE_CONFIG
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
            if "wps_ref" in data:
                return float(data["wps_ref"])
    return 2.1884  # Calibrated default


def compute_tts_speed(
    wps: float,
    wps_ref: Optional[float] = None,
    speed_min: float = 0.85,
    speed_max: float = 1.15,
) -> float:
    """Map caller's words-per-second to Timbre TTS speed clipped to [speed_min, speed_max]."""
    if wps <= 0:
        return 1.0
    ref = wps_ref if wps_ref is not None else load_wps_ref()
    ratio = wps / ref
    return float(np.clip(round(ratio, 2), speed_min, speed_max))


def calibrate_wps_ref(
    manifest_path: str | Path = "data/clips_manifest.jsonl",
    sentences_path: str | Path = "data/sentences.jsonl",
    out_config_path: str | Path = "configs/pace.yaml",
) -> tuple[float, int]:
    """Calibrate WPS_REF as the median WPS over available clips."""
    m_path = Path(manifest_path)
    s_path = Path(sentences_path)
    
    sentences = {}
    if s_path.exists():
        with open(s_path, "r", encoding="utf-8") as f:
            for line in f:
                d = json.loads(line)
                cid = d.get("id")
                if "text" in d:
                    txt = d["text"]
                else:
                    txt = (d.get("a", "") + " " + d.get("b", "")).strip()
                sentences[cid] = txt

    wps_list = []
    if m_path.exists():
        with open(m_path, "r", encoding="utf-8") as f:
            for line in f:
                d = json.loads(line)
                cid = d.get("id")
                dur = d.get("duration_sec", 0.0)
                txt = sentences.get(cid, "")
                if not txt and "transcript" in d:
                    txt = d["transcript"]
                if dur > 0 and txt:
                    wps = words_per_second(txt, dur * 1000.0)
                    if wps > 0:
                        wps_list.append(wps)

    if not wps_list:
        median_wps = 2.1884
        count = 0
    else:
        median_wps = float(np.median(wps_list))
        count = len(wps_list)

    out_p = Path(out_config_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    with open(out_p, "w", encoding="utf-8") as f:
        yaml.safe_dump({
            "wps_ref": round(median_wps, 4),
            "sample_count": count,
            "speed_min": 0.85,
            "speed_max": 1.15,
        }, f)

    return median_wps, count
