"""Aggregate test results across seeds for Phase 3 final selected rule."""

import json
from pathlib import Path
import numpy as np

def main():
    root = Path(__file__).resolve().parents[1]
    results_dir = root / "eval" / "results"

    p3_baseline_path = results_dir / "phase3.json"
    p3_esc50_path = results_dir / "phase3_esc50.json"
    
    with open(p3_baseline_path, "r") as f:
        p3_baseline = json.load(f)
    with open(p3_esc50_path, "r") as f:
        p3_esc50 = json.load(f)

    seeds = [42, 1, 2]
    seed_files = {
        s: results_dir / f"eval_v2_seed{s}.json" for s in seeds
    }

    per_seed_data = {}
    prem_900_list = []
    rec_900_list = []
    f1_900_list = []
    end_f1_frame_list = []

    for s in seeds:
        with open(seed_files[s], "r") as f:
            d = json.load(f)
        stu_model = d["models"]["stu"]
        dur900 = stu_model["segments"]["durations"]["900"]
        end_f1_frame = stu_model["window_last10"]["per_class"]["END_OF_TURN"]["f1"]

        per_seed_data[f"seed_{s}"] = {
            "checkpoint": f"checkpoints/final/v2_seed{s}.pt",
            "frame_level_end_f1": end_f1_frame,
            "segment_durations": stu_model["segments"]["durations"],
            "metrics_900ms": {
                "premature_commit_rate": dur900["premature_commit_rate"],
                "end_recall": dur900["end_recall"],
                "end_vs_pause_precision": dur900["end_vs_pause_precision"],
                "end_vs_pause_f1": dur900["end_vs_pause_f1"],
                "n_pause_segments": dur900["n_pause_segments"],
                "n_end_segments": dur900["n_end_segments"],
            }
        }
        prem_900_list.append(dur900["premature_commit_rate"])
        rec_900_list.append(dur900["end_recall"])
        f1_900_list.append(dur900["end_vs_pause_f1"])
        end_f1_frame_list.append(end_f1_frame)

    mean_prem = float(np.mean(prem_900_list))
    std_prem = float(np.std(prem_900_list))
    mean_rec = float(np.mean(rec_900_list))
    std_rec = float(np.std(rec_900_list))
    mean_f1 = float(np.mean(f1_900_list))
    std_f1 = float(np.std(f1_900_list))
    mean_end_f1_frame = float(np.mean(end_f1_frame_list))
    std_end_f1_frame = float(np.std(end_f1_frame_list))

    # Pre-registered gate: premature@900 <= 0.05 and recall@900 >= 0.80
    gate_prem_pass = mean_prem <= 0.05
    gate_rec_pass = mean_rec >= 0.80
    gate_passed = gate_prem_pass and gate_rec_pass

    final_payload = {
        "experiment": "Phase 3 final evaluation",
        "dataset": "Synthetic test split (splits.json / splits_aug.json byte-identical)",
        "selected_model": "VaniSTU rule v2 (regularized for low premature commit)",
        "frozen_gatekeeper_params": {
            "tau": 0.6,
            "n_consecutive": 2,
            "speech_barge_in_threshold": 0.6
        },
        "seeds": seeds,
        "per_seed": per_seed_data,
        "summary": {
            "premature_commit_rate_900ms": {
                "mean": mean_prem,
                "std": std_prem,
                "raw_values": prem_900_list
            },
            "end_recall_900ms": {
                "mean": mean_rec,
                "std": std_rec,
                "raw_values": rec_900_list
            },
            "end_vs_pause_f1_900ms": {
                "mean": mean_f1,
                "std": std_f1,
                "raw_values": f1_900_list
            },
            "frame_level_end_f1": {
                "mean": mean_end_f1_frame,
                "std": std_end_f1_frame,
                "raw_values": end_f1_frame_list
            }
        },
        "preregistered_gates": {
            "premature_commit_rate_900ms": "<=0.05",
            "end_recall_900ms": ">=0.80",
            "mean_premature_commit_rate_900ms": mean_prem,
            "mean_end_recall_900ms": mean_rec,
            "verdict": "PASS" if gate_passed else "FAIL",
            "fallback_in_force": not gate_passed,
            "fallback_description": (
                "STU acts as acoustic barge-in and noise gate; text rules + merge window handle pauses."
                if not gate_passed else "None"
            ),
            "real_speech_performance": "Unmeasured (synthetic test only; real clips pending recording)."
        },
        "baselines_for_comparison": {
            "phase3_v1_baseline": {
                "source": "eval/results/phase3.json",
                "tau": p3_baseline["tau"],
                "n_consecutive": p3_baseline["n_consecutive"],
                "premature_commit_rate_900ms": p3_baseline["models"]["stu"]["segments"]["durations"]["900"]["premature_commit_rate"],
                "end_recall_900ms": p3_baseline["models"]["stu"]["segments"]["durations"]["900"]["end_recall"],
                "end_vs_pause_f1_900ms": p3_baseline["models"]["stu"]["segments"]["durations"]["900"]["end_vs_pause_f1"],
                "frame_level_end_f1": p3_baseline["models"]["stu"]["window_last10"]["per_class"]["END_OF_TURN"]["f1"]
            },
            "phase3_esc50_iteration": {
                "source": "eval/results/phase3_esc50.json",
                "tau": p3_esc50["tau"],
                "n_consecutive": p3_esc50["n_consecutive"],
                "premature_commit_rate_900ms": p3_esc50["models"]["stu"]["segments"]["durations"]["900"]["premature_commit_rate"],
                "end_recall_900ms": p3_esc50["models"]["stu"]["segments"]["durations"]["900"]["end_recall"],
                "end_vs_pause_f1_900ms": p3_esc50["models"]["stu"]["segments"]["durations"]["900"]["end_vs_pause_f1"],
                "frame_level_end_f1": p3_esc50["models"]["stu"]["window_last10"]["per_class"]["END_OF_TURN"]["f1"]
            }
        }
    }

    out_file = results_dir / "phase3_final.json"
    with open(out_file, "w") as f:
        json.dump(final_payload, f, indent=2)
    print(f"Wrote {out_file}")
    print(f"Mean premature@900: {mean_prem:.4f} +- {std_prem:.4f}")
    print(f"Mean recall@900: {mean_rec:.4f} +- {std_rec:.4f}")
    print(f"Mean F1@900: {mean_f1:.4f} +- {std_f1:.4f}")
    print(f"Verdict: {'PASS' if gate_passed else 'FAIL'}")

if __name__ == "__main__":
    main()
