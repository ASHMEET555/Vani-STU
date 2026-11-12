"""Gatekeeper calibration on validation only (IMPLEMENTATION_PLAN Phase 3 Step 7).

Grid: tau in {0.5..0.9}, n in {2,3,5}, barge-in threshold in {0.5..0.9}.
Selection: meets pre-registered gates (premature-commit at 900 ms <= 0.05,
END recall at 900 ms >= 0.80), tie-break lower median END fire latency.
Test split and real clips are never used here. Writes configs/default.yaml.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import soundfile as sf
import torch
import yaml

from src.audio.features import FeatureExtractor
from src.data.dataset import prepare_datasets
from src.model.eval_frames import clip_probs, segments_of
from src.model.stu import VaniSTU

TAUS = [0.5, 0.6, 0.7, 0.8, 0.9]
NS = [2, 3, 5]
BARGE = [0.5, 0.6, 0.7, 0.8, 0.9]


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
    # prepare_datasets also yields test, but only validation clips are loaded below.
    _tr, _va, _te, extractor, _w = prepare_datasets()
    splits = json.loads(Path("data/splits.json").read_text())
    manifest = {c["id"]: c for c in (json.loads(l) for l in open("data/augmented_manifest.jsonl"))}

    model = VaniSTU()
    state = torch.load("checkpoints/best.pt", map_location="cpu")
    model.load_state_dict(state["state_dict"])
    model.to(device)

    speech_clips, noise_clips = [], []
    feat_cache = Path("data/features")
    for cid in splits["val"]:
        c = manifest[cid]
        cache_file = feat_cache / f"{cid}.npy"
        if cache_file.exists():
            feat = np.load(cache_file)
        else:
            audio, _ = sf.read(c["wav_path"])
            feat = extractor.extract_features(audio)
        labels = np.load(c["label_path"])
        m = min(len(feat), len(labels))
        probs = clip_probs(model, feat[:m], extractor, device)
        (noise_clips if c["type"] == "non_speech" else speech_clips).append((probs, labels[:m]))

    candidates = []
    for tau in TAUS:
        for n in NS:
            premature_hits, pause_total = 0, 0
            end_hits, end_total, latencies = 0, 0, []
            for probs, labels in speech_clips:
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
            candidates.append({
                "tau": tau, "n": n, "premature_900": prem, "recall_900": rec,
                "median_latency_ms": float(np.median(latencies)) if latencies else 1e9,
                "meets_gates": bool(prem <= 0.05 and rec >= 0.80),
            })
            print(candidates[-1])

    # Barge-in: false interrupt if mean P(SPEECH) over any 200 ms window > thr on noise clips.
    barge_results = {}
    for thr in BARGE:
        false = 0
        for probs, _labels in noise_clips:
            p_speech = probs[:, 0]
            triggered = False
            for t in range(9, len(p_speech)):
                if p_speech[t - 9 : t + 1].mean() > thr:
                    triggered = True
                    break
            false += triggered
        barge_results[thr] = false / max(len(noise_clips), 1)
        print(f"barge thr={thr} false_rate={barge_results[thr]:.3f} (n={len(noise_clips)})")
    # Lowest threshold that keeps false barge-in at the minimum observed rate.
    min_rate = min(barge_results.values()) if barge_results else 0.0
    barge_thr = min([t for t, r in barge_results.items() if r == min_rate], default=0.7)

    ok = [c for c in candidates if c["meets_gates"]]
    pool = ok if ok else candidates
    chosen = min(pool, key=lambda c: (c["median_latency_ms"], c["premature_900"])) if ok else min(
        pool, key=lambda c: (abs(c["premature_900"] - 0.05) + abs(c["recall_900"] - 0.80), c["median_latency_ms"])
    )
    print("chosen:", chosen, "barge:", barge_thr, "meets_gates:", bool(ok))

    cfg_path = Path("configs/default.yaml")
    cfg = yaml.safe_load(cfg_path.read_text())
    cfg.setdefault("gatekeeper", {})
    cfg["gatekeeper"]["prob_end_threshold"] = chosen["tau"]
    cfg["gatekeeper"]["consecutive_end_frames"] = chosen["n"]
    cfg["gatekeeper"]["speech_barge_in_threshold"] = barge_thr
    cfg["gatekeeper"]["calibration"] = {
        "premature_900": chosen["premature_900"],
        "recall_900": chosen["recall_900"],
        "median_latency_ms": chosen["median_latency_ms"],
        "meets_preregistered_gates": bool(ok),
        "split": "validation only",
    }
    cfg_path.write_text(yaml.safe_dump(cfg, sort_keys=False))
    print(f"wrote {cfg_path}")


if __name__ == "__main__":
    main()
