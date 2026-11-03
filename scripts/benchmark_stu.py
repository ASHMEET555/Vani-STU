"""Latency benchmark (IMPLEMENTATION_PLAN Phase 3 Step 6). One thread, batch 1."""

import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import soundfile as sf
import torch

torch.set_num_threads(1)

from src.audio.features import FeatureExtractor
from src.model.gru import VaniGRU
from src.model.stu import VaniSTU


def bench(model, x, warm=100, runs=1000):
    model.eval()
    with torch.no_grad():
        for _ in range(warm):
            model(x)
        ts = []
        for _ in range(runs):
            t0 = time.perf_counter()
            model(x)
            ts.append(time.perf_counter() - t0)
    ts_sorted = sorted(ts)
    return statistics.median(ts) * 1e3, ts_sorted[int(0.9 * runs)] * 1e3


def main():
    stu, gru = VaniSTU(), VaniGRU()
    for name, ckpt, model in (("stu", "checkpoints/best.pt", stu), ("gru", "checkpoints/gru_best.pt", gru)):
        try:
            state = torch.load(ckpt, map_location="cpu")
            model.load_state_dict(state["state_dict"] if "state_dict" in state else state)
        except Exception as e:
            print(f"{name}: checkpoint not loaded ({e})")
    x = torch.randn(1, 150, 43)
    stu_med, stu_p90 = bench(stu, x)
    gru_med, gru_p90 = bench(gru, x)
    stu_params = sum(p.numel() for p in stu.parameters() if p.requires_grad)
    gru_params = sum(p.numel() for p in gru.parameters() if p.requires_grad)
    buffer_elems = stu.s1.phi.numel() + stu.s2.phi.numel()

    # Feature time: amortised per 20 ms hop over one real wav (extract all frames / n frames).
    import json
    from pathlib import Path

    manifest = [json.loads(l) for l in open("data/augmented_manifest.jsonl")]
    wav = next(c["wav_path"] for c in manifest if c["type"] != "non_speech")
    audio, _ = sf.read(wav)
    ext = FeatureExtractor()
    feats = ext.extract_features(audio)  # warm
    t0 = time.perf_counter()
    feats = ext.extract_features(audio)
    feat_total_ms = (time.perf_counter() - t0) * 1e3
    feat_per_hop_ms = feat_total_ms / max(len(feats), 1)

    # Gatekeeper decision cost: threshold + consecutive-count check on one frame of probs.
    probs = torch.softmax(stu(x)[0, -1], -1)
    t0 = time.perf_counter()
    for _ in range(1000):
        _ = bool((probs[3] > 0.8).item())
    gate_ms = (time.perf_counter() - t0) * 1e3 / 1000

    print(f"STU params: {stu_params}")
    print(f"GRU params: {gru_params}")
    print(f"STU filter buffer elements (s1+s2 phi): {buffer_elems}")
    print(f"STU median ms: {stu_med} p90 ms: {stu_p90}")
    print(f"GRU median ms: {gru_med} p90 ms: {gru_p90}")
    print(f"Feature extraction ms per 20 ms hop (amortised): {feat_per_hop_ms}")
    print(f"Gatekeeper check ms: {gate_ms}")
    print(f"T_total = T_feature + T_STU + T_gatekeeper ms: {feat_per_hop_ms + stu_med + gate_ms}")
    print("Target: finish inside the 20 ms hop (report measured value even if it misses).")


if __name__ == "__main__":
    main()
