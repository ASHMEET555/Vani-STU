"""Phase 3 Step 3: Candidate selection and gatekeeper calibration on validation only.

Evaluates candidates on data/splits_aug.json validation split only.
Never accesses test split.
Outputs eval/results/final_selection.json and configs/final.yaml.
"""

import csv
import json
from pathlib import Path
import sys
import numpy as np
import soundfile as sf
import torch
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.audio.features import FeatureExtractor
from src.data.dataset import prepare_datasets
from src.model.eval_frames import clip_probs, segments_of
from src.model.stu import VaniSTU

TAUS = [0.5, 0.6, 0.7, 0.8, 0.9]
NS = [2, 3, 5]
BARGE = [0.5, 0.6, 0.7, 0.8, 0.9]
RULES = ["v1", "v2"]
SEEDS = [42, 1, 2]


def fire_times(p_end, tau, n):
    fire = np.zeros(len(p_end), dtype=bool)
    run = 0
    for t, p in enumerate(p_end):
        run = run + 1 if p > tau else 0
        if run >= n:
            fire[t] = True
    return fire


def main():
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Running validation calibration on device: {device}")

    # Load extractor and validation clips from splits_aug.json
    _tr, _va, _te, extractor, _w = prepare_datasets(
        splits_path=Path("data/splits_aug.json"),
        manifest_path=Path("data/augmented_manifest_aug.jsonl"),
    )
    splits = json.loads(Path("data/splits_aug.json").read_text(encoding="utf-8"))
    manifest = {c["id"]: c for c in (json.loads(l) for l in open("data/augmented_manifest_aug.jsonl", encoding="utf-8"))}

    raw_val_speech, raw_val_noise = [], []
    for cid in splits["val"]:
        c = manifest[cid]
        audio, _ = sf.read(c["wav_path"])
        feat = extractor.extract_features(audio)
        labels = np.load(c["label_path"])
        m = min(len(feat), len(labels))
        is_noise = (c.get("type") == "non_speech" or c.get("voice") in (None, "none"))
        if is_noise:
            raw_val_noise.append((cid, feat[:m], labels[:m]))
        else:
            raw_val_speech.append((cid, feat[:m], labels[:m]))

    print(f"Validation split has {len(raw_val_speech)} speech clips and {len(raw_val_noise)} noise clips.")

    validation_summary = {}

    for rule in RULES:
        rule_data = {"seeds": {}, "grid": {}}
        for seed in SEEDS:
            ckpt_path = Path(f"checkpoints/final/{rule}_seed{seed}.pt")
            log_path = Path(f"logs/final/{rule}_seed{seed}.csv")

            state = torch.load(ckpt_path, map_location="cpu")
            model = VaniSTU().to(device)
            model.load_state_dict(state["state_dict"])
            model.eval()

            val_f1 = float(state.get("val_end_f1", 0.0))
            val_proxy = float(state.get("premature_proxy_500ms", 0.0))
            epoch = int(state.get("epoch", 0))

            # Precompute probabilities for validation clips
            speech_probs = [(clip_probs(model, feat, extractor, device), labels) for _cid, feat, labels in raw_val_speech]
            noise_probs = [(clip_probs(model, feat, extractor, device), labels) for _cid, feat, labels in raw_val_noise]

            grid_results = {}
            for tau in TAUS:
                for n in NS:
                    premature_hits, pause_total = 0, 0
                    end_hits, end_total = 0, 0
                    latencies = []
                    for probs, labels in speech_probs:
                        fire = fire_times(probs[:, 3], tau, n)
                        for cls, is_pause in ((2, True), (3, False)):
                            for s, e in segments_of(labels, cls):
                                hits = np.where(fire[s:e])[0]
                                hit900 = len(hits) and (hits[0] + 1) * 20 <= 900
                                if is_pause:
                                    pause_total += 1
                                    premature_hits += bool(hit900)
                                else:
                                    end_total += 1
                                    end_hits += bool(hit900)
                                    if len(hits):
                                        latencies.append((hits[0] + 1) * 20)
                    prem = premature_hits / max(pause_total, 1)
                    rec = end_hits / max(end_total, 1)
                    med_lat = float(np.median(latencies)) if latencies else 1e9
                    grid_results[f"tau{tau}_n{n}"] = {
                        "tau": tau,
                        "n": n,
                        "premature_900": prem,
                        "recall_900": rec,
                        "median_latency_ms": med_lat,
                    }

            rule_data["seeds"][seed] = {
                "val_end_f1": val_f1,
                "val_premature_500": val_proxy,
                "best_epoch": epoch,
                "grid": grid_results,
                "noise_probs": noise_probs,
            }

        # Compute mean and std over seeds for this rule
        f1_vals = [rule_data["seeds"][s]["val_end_f1"] for s in SEEDS]
        proxy_vals = [rule_data["seeds"][s]["val_premature_500"] for s in SEEDS]

        grid_summary = {}
        for tau in TAUS:
            for n in NS:
                key = f"tau{tau}_n{n}"
                prems = [rule_data["seeds"][s]["grid"][key]["premature_900"] for s in SEEDS]
                recs = [rule_data["seeds"][s]["grid"][key]["recall_900"] for s in SEEDS]
                lats = [rule_data["seeds"][s]["grid"][key]["median_latency_ms"] for s in SEEDS]
                grid_summary[key] = {
                    "tau": tau,
                    "n": n,
                    "premature_900_mean": float(np.mean(prems)),
                    "premature_900_std": float(np.std(prems)),
                    "recall_900_mean": float(np.mean(recs)),
                    "recall_900_std": float(np.std(recs)),
                    "median_latency_ms_mean": float(np.mean(lats)),
                    "meets_gates": bool(np.mean(prems) <= 0.05 and np.mean(recs) >= 0.80),
                }

        validation_summary[rule] = {
            "val_end_f1_mean": float(np.mean(f1_vals)),
            "val_end_f1_std": float(np.std(f1_vals)),
            "val_premature_500_mean": float(np.mean(proxy_vals)),
            "val_premature_500_std": float(np.std(proxy_vals)),
            "grid_summary": grid_summary,
            "seeds": {s: {k: v for k, v in rule_data["seeds"][s].items() if k != "noise_probs"} for s in SEEDS},
        }

    # Print summary
    print("\n=== Validation Candidate Summary (Mean across seeds) ===")
    for rule in RULES:
        r = validation_summary[rule]
        print(f"Rule {rule}: Val END F1 = {r['val_end_f1_mean']:.4f} +/- {r['val_end_f1_std']:.4f}, Val Premature@500 = {r['val_premature_500_mean']:.4f} +/- {r['val_premature_500_std']:.4f}")

    # Selection logic:
    # 1. Any (rule, tau, n) meeting premature <= 0.05 and recall >= 0.80?
    candidates_meeting_gates = []
    candidates_with_recall_80 = []
    all_candidates = []

    for rule in RULES:
        for key, g in validation_summary[rule]["grid_summary"].items():
            cand = {
                "rule": rule,
                "tau": g["tau"],
                "n": g["n"],
                "premature_900_mean": g["premature_900_mean"],
                "recall_900_mean": g["recall_900_mean"],
                "median_latency_ms_mean": g["median_latency_ms_mean"],
                "val_end_f1_mean": validation_summary[rule]["val_end_f1_mean"],
                "key": key,
            }
            all_candidates.append(cand)
            if g["meets_gates"]:
                candidates_meeting_gates.append(cand)
            if g["recall_900_mean"] >= 0.80:
                candidates_with_recall_80.append(cand)

    if candidates_meeting_gates:
        # Pick best validation result meeting gates (lowest premature, then lower latency)
        chosen = min(candidates_meeting_gates, key=lambda c: (c["premature_900_mean"], c["median_latency_ms_mean"]))
        selection_reason = f"Met pre-registered gates on validation (premature@900 <= 0.05 and recall@900 >= 0.80)."
    elif candidates_with_recall_80:
        # Pick lowest premature@900 among those with recall >= 0.80
        chosen = min(candidates_with_recall_80, key=lambda c: (c["premature_900_mean"], c["median_latency_ms_mean"]))
        selection_reason = f"No configuration met both gates; picked lowest val premature@900 ({chosen['premature_900_mean']:.4f}) among candidates with val recall@900 >= 0.80 ({chosen['recall_900_mean']:.4f})."
    else:
        chosen = min(all_candidates, key=lambda c: (abs(c["premature_900_mean"] - 0.05) + abs(c["recall_900_mean"] - 0.80), c["median_latency_ms_mean"]))
        selection_reason = f"No configuration reached recall@900 >= 0.80; picked candidate closest to gate targets."

    selected_rule = chosen["rule"]
    selected_tau = chosen["tau"]
    selected_n = chosen["n"]

    print(f"\nSelected: Rule={selected_rule}, tau={selected_tau}, n={selected_n}")
    print(f"Reason: {selection_reason}")
    print(f"Validation metrics at selected: premature@900={chosen['premature_900_mean']:.4f}, recall@900={chosen['recall_900_mean']:.4f}, latency={chosen['median_latency_ms_mean']:.1f}ms")

    # Tune barge-in threshold on validation noise clips for the selected rule (using seed 42)
    chosen_state = torch.load(f"checkpoints/final/{selected_rule}_seed42.pt", map_location="cpu")
    model = VaniSTU().to(device)
    model.load_state_dict(chosen_state["state_dict"])
    model.eval()
    val_noise_probs = [clip_probs(model, feat, extractor, device) for _cid, feat, _labels in raw_val_noise]

    barge_results = {}
    for thr in BARGE:
        false_count = 0
        for probs in val_noise_probs:
            p_speech = probs[:, 0]
            triggered = False
            for t in range(9, len(p_speech)):
                if p_speech[t - 9 : t + 1].mean() > thr:
                    triggered = True
                    break
            false_count += triggered
        barge_results[str(thr)] = false_count / max(len(val_noise_probs), 1)

    min_barge_rate = min(barge_results.values()) if barge_results else 0.0
    best_barge_thr = float(min([float(t) for t, r in barge_results.items() if r == min_barge_rate], default=0.5))
    print(f"Barge-in calibration: {barge_results}, chosen threshold: {best_barge_thr}")

    selection_output = {
        "selected_rule": selected_rule,
        "selected_tau": selected_tau,
        "selected_n": selected_n,
        "selected_barge_in_threshold": best_barge_thr,
        "selection_reason": selection_reason,
        "chosen_validation_metrics": chosen,
        "barge_in_calibration": barge_results,
        "validation_summary": validation_summary,
    }

    out_sel = Path("eval/results/final_selection.json")
    out_sel.parent.mkdir(parents=True, exist_ok=True)
    out_sel.write_text(json.dumps(selection_output, indent=2), encoding="utf-8")
    print(f"Wrote {out_sel}")

    # Write configs/final.yaml
    default_cfg = yaml.safe_load(Path("configs/default.yaml").read_text(encoding="utf-8"))
    final_cfg = dict(default_cfg)
    final_cfg.setdefault("gatekeeper", {})
    final_cfg["gatekeeper"]["prob_end_threshold"] = selected_tau
    final_cfg["gatekeeper"]["consecutive_end_frames"] = selected_n
    final_cfg["gatekeeper"]["speech_barge_in_threshold"] = best_barge_thr
    final_cfg["gatekeeper"]["calibration"] = {
        "selected_rule": selected_rule,
        "premature_900_mean": chosen["premature_900_mean"],
        "recall_900_mean": chosen["recall_900_mean"],
        "median_latency_ms_mean": chosen["median_latency_ms_mean"],
        "meets_preregistered_gates": bool(chosen["premature_900_mean"] <= 0.05 and chosen["recall_900_mean"] >= 0.80),
        "split": "validation only (splits_aug.json)",
    }
    out_cfg = Path("configs/final.yaml")
    out_cfg.write_text(yaml.safe_dump(final_cfg, sort_keys=False), encoding="utf-8")
    print(f"Wrote {out_cfg}")


if __name__ == "__main__":
    main()
