"""Export probability timeline for pause_1p1s from logs/scenarios/pause_1p1s_vanistu.jsonl."""

import json
from pathlib import Path

def main():
    root = Path(__file__).resolve().parents[2]
    in_log = root / "logs" / "scenarios" / "pause_1p1s_vanistu.jsonl"
    out_json = root / "website_brief" / "05_probability_timeline.json"

    frames = []
    sampling_rate_hz = 50.0  # 20ms hop
    hop_length_ms = 20.0

    for line in open(in_log, "r", encoding="utf-8"):
        d = json.loads(line)
        t_ms = d["timestamp"]
        frames.append({
            "frame_index": len(frames),
            "time_sec": round(t_ms / 1000.0, 3),
            "time_ms": t_ms,
            "p_speech": d["p_speech"],
            "p_nonspeech": d["p_nonspeech"],
            "p_pause": d["p_pause"],
            "p_end": d["p_end"],
            "state": d.get("state"),
            "action": d.get("action", "none")
        })

    data = {
        "scenario_id": "pause_1p1s",
        "description": "Probability timeline of VaniSTU 4-class output over time for 1.1s thinking pause scenario",
        "source_log": "logs/scenarios/pause_1p1s_vanistu.jsonl",
        "sampling_rate_hz": sampling_rate_hz,
        "hop_length_ms": hop_length_ms,
        "total_frames": len(frames),
        "duration_sec": frames[-1]["time_sec"] if frames else 0.0,
        "classes": {
            "0": "SPEECH",
            "1": "NON_SPEECH",
            "2": "THINKING_PAUSE",
            "3": "END_OF_TURN"
        },
        "timeline": frames
    }

    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

    print(f"Exported timeline to {out_json} ({len(frames)} frames, {out_json.stat().st_size} bytes)")

if __name__ == "__main__":
    main()
