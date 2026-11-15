"""Build website_brief/03_scenarios.json programmatically from configs, demo audio, and scenario logs."""

import json
from pathlib import Path
import soundfile as sf
import yaml

def parse_events(log_path, state_key, action_key):
    transitions = []
    prev_s = None
    prev_a = None
    for line in open(log_path, "r", encoding="utf-8"):
        d = json.loads(line)
        s = d.get(state_key)
        a = d.get(action_key)
        sp = d.get("speed")
        txt = d.get("transcript", "")
        # Record state change or active non-none action
        if s != prev_s or (a != "none" and a != prev_a):
            ev = {
                "time_ms": d.get("timestamp"),
                "time_sec": round(d.get("timestamp", 0) / 1000.0, 3),
                "state": s,
                "action": a,
            }
            if sp is not None:
                ev["tts_speed"] = sp
            if txt:
                ev["transcript"] = txt
            transitions.append(ev)
            prev_s = s
            prev_a = a
    return transitions

def main():
    root = Path(__file__).resolve().parents[2]
    out_path = root / "website_brief" / "03_scenarios.json"

    scenarios_yaml = yaml.safe_load(open(root / "configs" / "scenarios.yaml", "r", encoding="utf-8"))
    summary_json = json.load(open(root / "logs" / "scenarios" / "summary.json", "r", encoding="utf-8"))

    scenarios = {}

    meta = {
        "pause_1p1s": {
            "title": "Hinglish Thinking Pause",
            "audio_file": "demo/scenarios/pause_1p1s.wav",
            "full_transcript": "Maine password reset request dali thi to kya aap alternate verification method use kar sakte hain?",
            "clause_a": "Maine password reset request dali thi to",
            "clause_b": "kya aap alternate verification method use kar sakte hain?",
            "pause_duration_sec": 1.10
        },
        "fast_caller": {
            "title": "Fast Tempo Caller",
            "audio_file": "demo/scenarios/fast_caller.wav",
            "full_transcript": "Main pichle do ghante se login karne ki koshish kar raha hoon uh kya branch visit karna mandatory hai iske liye?",
            "clause_a": "Main pichle do ghante se login karne ki koshish kar raha hoon uh",
            "clause_b": "kya branch visit karna mandatory hai iske liye?",
            "caller_wps": 2.98,
            "reference_wps": 2.19
        },
        "horn_during_agent": {
            "title": "Acoustic Noise / Car Horn Transient",
            "audio_file": "demo/scenarios/horn_during_agent.wav",
            "full_transcript": "[Zero caller speech; loud car horn transient overlaid at 1.0s - 2.5s while agent is speaking]",
            "noise_category": "car_horn (ESC-50 target 43, 1-17124-A-43.wav)"
        }
    }

    for sc_id, cfg in scenarios_yaml.items():
        wav_path = root / meta[sc_id]["audio_file"]
        info = sf.info(wav_path)

        b0_log = root / "logs" / "scenarios" / f"{sc_id}_b0.jsonl"
        vanistu_log = root / "logs" / "scenarios" / f"{sc_id}_vanistu.jsonl"

        b0_events = parse_events(b0_log, "b0_state", "b0_action")
        vanistu_events = parse_events(vanistu_log, "state", "action")

        scenarios[sc_id] = {
            "scenario_id": sc_id,
            "title": meta[sc_id]["title"],
            "description": cfg["description"],
            "audio_source": cfg["source"],
            "duration_sec": info.duration,
            "sample_rate_hz": info.samplerate,
            "transcript": meta[sc_id]["full_transcript"],
            "expected_behaviour": {
                "b0": cfg["expected_b0"],
                "vanistu": cfg["expected_vanistu"]
            },
            "logged_outcomes": {
                "b0": summary_json[sc_id]["b0_outcome"],
                "vanistu": summary_json[sc_id]["vanistu_outcome"]
            },
            "event_timeline": {
                "b0_transitions": b0_events,
                "vanistu_transitions": vanistu_events
            }
        }

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(scenarios, f, indent=2)

    print(f"Generated {out_path} ({out_path.stat().st_size} bytes)")

if __name__ == "__main__":
    main()
