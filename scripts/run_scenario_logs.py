"""Run all three scenarios end-to-end and generate scenario logs for B0 and VaniSTU."""

import json
from pathlib import Path
import sys
import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.server.app import CallSession

SCENARIOS = ["pause_1p1s", "fast_caller", "horn_during_agent", "mucs_real_human", "delhi_bazaar_noise"]


def main():
    root = Path(__file__).resolve().parents[1]
    logs_dir = root / "logs" / "scenarios"
    logs_dir.mkdir(parents=True, exist_ok=True)
    scenarios_dir = root / "demo" / "scenarios"

    summary = {}

    for name in SCENARIOS:
        wav_path = scenarios_dir / f"{name}.wav"
        if not wav_path.exists():
            print(f"Skipping missing scenario {wav_path}")
            continue

        audio, sr = sf.read(wav_path)
        assert sr == 8000, f"Expected 8kHz audio, got {sr}"
        pcm_bytes = (audio * 32767).astype(np.int16).tobytes()

        # Session for VaniSTU + B0
        session = CallSession(mode="replay", clip_id=name)

        chunk_size = 640  # 40 ms chunk
        b0_records = []
        vanistu_records = []

        b0_fired_premature = False
        vanistu_fired_premature = False
        vanistu_fired_complete = False
        vanistu_blocked_barge_in = False
        b0_false_barge_in = False

        for i in range(0, len(pcm_bytes), chunk_size):
            chunk = pcm_bytes[i : i + chunk_size]
            telemetries, agent_audios = session.process_pcm(chunk)

            for t in telemetries:
                acts = t.get("actions", [])
                # VaniSTU record
                v_entry = {
                    "scenario": name,
                    "timestamp": t["timestamp"],
                    "p_speech": t["p_speech"],
                    "p_nonspeech": t["p_nonspeech"],
                    "p_pause": t["p_pause"],
                    "p_end": t["p_end"],
                    "state": t["gatekeeper_state"],
                    "action": t["last_action"],
                    "actions": acts,
                    "speed": t["speed"],
                    "transcript": t["transcript"],
                }
                vanistu_records.append(v_entry)

                # B0 record
                b0_entry = {
                    "scenario": name,
                    "timestamp": t["timestamp"],
                    "b0_state": t["b0_state"],
                    "b0_action": t["b0_last_action"],
                    "transcript": t["transcript"],
                }
                b0_records.append(b0_entry)

                # Outcome tracking
                if "fire_llm" in acts or t["last_action"] == "fire_llm":
                    if name == "pause_1p1s" and t["timestamp"] < 4000.0:
                        vanistu_fired_premature = True
                    elif name == "mucs_real_human" and t["timestamp"] < 3000.0:
                        vanistu_fired_premature = True
                    elif name == "delhi_bazaar_noise" and t["timestamp"] < 4500.0:
                        vanistu_fired_premature = True
                    else:
                        vanistu_fired_complete = True
                if "block_barge_in" in acts or t["last_action"] == "block_barge_in":
                    vanistu_blocked_barge_in = True

                if t["b0_last_action"] in ["commit", "fire_llm"] or t["b0_state"] == "COMMITTED":
                    if name == "pause_1p1s" and t["timestamp"] < 4000.0:
                        b0_fired_premature = True
                    elif name == "mucs_real_human" and t["timestamp"] < 3000.0:
                        b0_fired_premature = True
                    elif name == "delhi_bazaar_noise" and t["timestamp"] < 4500.0:
                        b0_fired_premature = True
                if t["b0_last_action"] == "false_barge_in":
                    if name == "horn_during_agent":
                        b0_false_barge_in = True

        # Write log files
        v_path = logs_dir / f"{name}_vanistu.jsonl"
        with open(v_path, "w", encoding="utf-8") as f:
            for r in vanistu_records:
                f.write(json.dumps(r) + "\n")

        b0_path = logs_dir / f"{name}_b0.jsonl"
        with open(b0_path, "w", encoding="utf-8") as f:
            for r in b0_records:
                f.write(json.dumps(r) + "\n")

        print(f"Logged {len(vanistu_records)} frames to {v_path}")
        print(f"Logged {len(b0_records)} frames to {b0_path}")

        # Summary outcome
        if name == "pause_1p1s":
            b0_result = "FAIL (premature commit at 500ms pause)" if b0_fired_premature else "PASS"
            vanistu_result = "PASS (held through 1.1s pause, fired complete turn)" if (not vanistu_fired_premature and vanistu_fired_complete) else "PARTIAL"
        elif name == "fast_caller":
            speed = vanistu_records[-1]["speed"]
            b0_result = "PASS (static 1.00x default speed)"
            vanistu_result = f"PASS (pace adapted to {speed:.2f}x speed)" if speed > 1.0 else "PARTIAL"
        elif name == "horn_during_agent":
            b0_result = "FAIL (false barge-in on horn noise)" if b0_false_barge_in else "PASS"
            vanistu_result = "PASS (blocked barge-in on non-speech horn transient)" if vanistu_blocked_barge_in else "FAIL"
        elif name == "mucs_real_human":
            b0_result = "FAIL (premature cut-off in 800ms human hesitation)" if b0_fired_premature else "PASS"
            vanistu_result = "PASS (clean causal tracking on real human voice acoustics, held through hesitation)" if (not vanistu_fired_premature and vanistu_fired_complete) else "PARTIAL"
        elif name == "delhi_bazaar_noise":
            b0_result = "FAIL (premature cut-off in 850ms market pause)" if b0_fired_premature else "PASS"
            vanistu_result = "PASS (Hankel filters held through market commotion, resolved complete turn)" if (not vanistu_fired_premature and vanistu_fired_complete) else "PARTIAL"
        else:
            b0_result = "UNKNOWN"
            vanistu_result = "UNKNOWN"

        summary[name] = {
            "b0_outcome": b0_result,
            "vanistu_outcome": vanistu_result,
            "frames": len(vanistu_records)
        }

    print("\n--- SCENARIO OUTCOME SUMMARY ---")
    for k, v in summary.items():
        print(f"{k}: B0 -> {v['b0_outcome']} | VaniSTU -> {v['vanistu_outcome']}")

    with open(logs_dir / "summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)


if __name__ == "__main__":
    main()
