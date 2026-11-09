"""Compute Phase 5 comparative metrics for B0, B1, and VaniSTU on the test split."""

import json
from pathlib import Path
import numpy as np


def extract_segments(labels: np.ndarray, cls: int):
    """Return list of (start_frame, end_frame) where labels == cls."""
    segs, start = [], None
    for i, v in enumerate(labels):
        if v == cls and start is None:
            start = i
        elif v != cls and start is not None:
            segs.append((start, i))
            start = None
    if start is not None:
        segs.append((start, len(labels)))
    return segs


def compute_system_metrics(system_name: str, logs_path: Path, labels_dir: Path) -> dict:
    with open(logs_path, "r", encoding="utf-8") as f:
        records = [json.loads(line) for line in f]

    total_pauses = 0
    premature_cutoffs = 0
    total_turns = 0
    correct_turns = 0
    latencies_ms = []

    for item in records:
        cid = item["clip_id"]
        lbl_path = labels_dir / f"{cid}.npy"
        if not lbl_path.exists():
            continue
        labels = np.load(lbl_path)

        # Segments
        pauses = extract_segments(labels, cls=2)
        end_turns = extract_segments(labels, cls=3)

        total_pauses += len(pauses)
        total_turns += len(end_turns)

        # Events
        events = item["events"]
        # Extract fire frames
        fire_frames = []
        for ev in events:
            if ev.get("action") in ["fire", "fire_llm"]:
                fire_frames.append(ev["frame"])

        # Check premature cut-offs during thinking pauses
        for s_p, e_p in pauses:
            cutoff = any(s_p <= ff < e_p for ff in fire_frames)
            if cutoff:
                premature_cutoffs += 1

        # Check turn-end added latency (for correct fires during or after turn end)
        for s_e, e_e in end_turns:
            # First fire frame at or after turn start
            relevant_fires = [ff for ff in fire_frames if ff >= s_e]
            if relevant_fires:
                correct_turns += 1
                fire_frame = relevant_fires[0]
                lat_ms = (fire_frame - s_e) * 20.0  # 20ms per frame
                latencies_ms.append(lat_ms)

    premature_rate = premature_cutoffs / max(1, total_pauses)
    turn_recall = correct_turns / max(1, total_turns)
    median_lat = float(np.median(latencies_ms)) if latencies_ms else None
    p90_lat = float(np.percentile(latencies_ms, 90)) if latencies_ms else None

    return {
        "system": system_name,
        "total_pause_segments": total_pauses,
        "premature_cutoffs": premature_cutoffs,
        "premature_cutoff_rate": float(premature_rate),
        "total_turn_ends": total_turns,
        "correct_turn_fires": correct_turns,
        "turn_recall": float(turn_recall),
        "median_added_latency_ms": median_lat,
        "p90_added_latency_ms": p90_lat,
        "false_barge_in_rate": "not measurable on current labels",
        "true_barge_in_recall": "not measurable on current labels",
        "notes": "Test split evaluates caller channel (classes 0-3); agent speech is not interleaved in test split."
    }


def main():
    root = Path(__file__).resolve().parents[1]
    systems_dir = root / "eval" / "results" / "systems"
    labels_dir = root / "data" / "labels"
    out_file = root / "eval" / "results" / "phase5.json"

    results = {
        "benchmark": "Phase 5 System Comparison on Held-out Test Split",
        "systems": {}
    }

    for sys_name in ["B0", "B1", "VaniSTU"]:
        log_path = systems_dir / f"{sys_name}.jsonl"
        metrics = compute_system_metrics(sys_name, log_path, labels_dir)
        results["systems"][sys_name] = metrics

    out_file.parent.mkdir(parents=True, exist_ok=True)
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    print(f"Wrote {out_file}")
    print("\n--- PHASE 5 SUMMARY METRICS ---")
    for s_name, m in results["systems"].items():
        print(
            f"{s_name:8s} | Premature Cut-off: {m['premature_cutoff_rate']*100:.1f}% ({m['premature_cutoffs']}/{m['total_pause_segments']}) | "
            f"Median Latency: {m['median_added_latency_ms']} ms | Turn Recall: {m['turn_recall']*100:.1f}%"
        )


if __name__ == "__main__":
    main()
