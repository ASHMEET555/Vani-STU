"""Frame metrics + premature-commit table (IMPLEMENTATION_PLAN Phase 3 Step 5).

Decision rule (SPEC section 10 starting values, later frozen by
scripts/tune_gatekeeper.py on validation only): fire END when
P(END) > tau for n consecutive frames. Segment metrics: for each labelled
THINKING_PAUSE (2) or END_OF_TURN (3) silence segment, a decision inside the
first D ms of the segment counts at duration D. Premature-commit rate =
pause segments with a decision / all pause segments. END recall at D =
END segments with a decision within D ms / all END segments.
"""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import soundfile as sf
import torch
import yaml

from src.audio.features import FeatureExtractor
from src.data.dataset import WINDOW_SIZE, prepare_datasets
from src.model.gru import VaniGRU
from src.model.stu import VaniSTU

DURATIONS_MS = [300, 500, 700, 900, 1200]
FPS_MS = 20
CLASS_NAMES = ["SPEECH", "NON_SPEECH", "THINKING_PAUSE", "END_OF_TURN"]


def per_class_metrics(pred: np.ndarray, true: np.ndarray) -> dict:
    out = {"per_class": {}, "confusion": np.zeros((4, 4), dtype=int).tolist()}
    for t, p in zip(true.ravel(), pred.ravel()):
        out["confusion"][int(t)][int(p)] += 1
    cm = np.array(out["confusion"], dtype=float)
    for c, name in enumerate(CLASS_NAMES):
        tp = cm[c, c]
        prec = tp / max(cm[:, c].sum(), 1)
        rec = tp / max(cm[c, :].sum(), 1)
        f1 = 2 * prec * rec / max(prec + rec, 1e-12) if (prec + rec) else 0.0
        out["per_class"][name] = {"precision": prec, "recall": rec, "f1": f1, "support": int(cm[c, :].sum())}
    return out


def window_metrics(model, ds, device) -> dict:
    model.eval()
    preds, trues = [], []
    with torch.no_grad():
        for i in range(len(ds)):
            x, y = ds[i]
            logits = model(x.unsqueeze(0).to(device))[0, -10:]
            preds.append(logits.argmax(-1).cpu().numpy())
            trues.append(y.numpy())
    return per_class_metrics(np.concatenate(preds), np.concatenate(trues))


def clip_probs(model, feat: np.ndarray, extractor, device) -> np.ndarray:
    """P(class) per frame (every frame, window ending at t, left edge-padded)."""
    T = feat.shape[0]
    windows, idx = [], []
    for t in range(T):
        start = t - WINDOW_SIZE + 1
        if start < 0:
            win = np.pad(feat[: t + 1], ((WINDOW_SIZE - t - 1, 0), (0, 0)), mode="edge")
        else:
            win = feat[start : t + 1]
        windows.append(win)
        idx.append(t)
    probs = []
    with torch.no_grad():
        for i in range(0, len(windows), 64):
            batch = torch.from_numpy(np.stack(windows[i : i + 64])).float()
            if extractor.mean is not None:
                batch = (batch - extractor.mean) / torch.clamp(extractor.std, min=1e-5)
            logits = model(batch.to(device))[:, -1]
            probs.append(torch.softmax(logits, -1).cpu().numpy())
    return np.concatenate(probs)


def segments_of(labels: np.ndarray, cls: int):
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


def segment_table(model, clips, extractor, device, tau=0.8, n=3) -> dict:
    """clips: list of (features, labels). Returns per-duration metrics."""
    pause_segs = []  # (fires_within_ms or None)
    end_segs = []
    timeline_example = None
    for feat, labels in clips:
        probs = clip_probs(model, feat, extractor, device)
        if timeline_example is None:
            timeline_example = (probs, labels)
        p_end = probs[:, 3]
        fire = np.zeros(len(p_end), dtype=bool)
        run = 0
        for t, p in enumerate(p_end):
            run = run + 1 if p > tau else 0
            if run >= n:
                fire[t] = True
        for cls, store in ((2, pause_segs), (3, end_segs)):
            for s, e in segments_of(labels, cls):
                hits = np.where(fire[s:e])[0]
                store.append(int((hits[0] + 1) * FPS_MS) if len(hits) else None)
    table = {}
    for D in DURATIONS_MS:
        premature = sum(1 for h in pause_segs if h is not None and h <= D)
        end_hit = sum(1 for h in end_segs if h is not None and h <= D)
        tp, fp = end_hit, premature
        fn = len(end_segs) - end_hit
        prec = tp / max(tp + fp, 1)
        rec = tp / max(tp + fn, 1) if end_segs else 0.0
        f1 = 2 * prec * rec / max(prec + rec, 1e-12) if (prec + rec) else 0.0
        table[str(D)] = {
            "premature_commit_rate": premature / max(len(pause_segs), 1),
            "end_recall": rec,
            "end_vs_pause_precision": prec,
            "end_vs_pause_f1": f1,
            "n_pause_segments": len(pause_segs),
            "n_end_segments": len(end_segs),
        }
    return {"durations": table, "timeline_example": timeline_example}


def load_test_clips(extractor):
    splits = json.loads(Path("data/splits.json").read_text())
    manifest = {c["id"]: c for c in (json.loads(l) for l in open("data/augmented_manifest.jsonl"))}
    clips = []
    for cid in splits["test"]:
        c = manifest[cid]
        audio, _ = sf.read(c["wav_path"])
        feat = extractor.extract_features(audio)
        labels = np.load(c["label_path"])
        m = min(len(feat), len(labels))
        clips.append((cid, feat[:m], labels[:m]))
    return clips


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ckpt", type=str, default=None, help="Path to checkpoint (evaluates single STU model)")
    ap.add_argument("--out", type=str, default="eval/results/phase3.json", help="Path to output JSON")
    ap.add_argument("--config", type=str, default="configs/default.yaml", help="Path to config YAML")
    ap.add_argument("--tau", type=float, default=None, help="Override prob_end_threshold")
    ap.add_argument("--n", type=int, default=None, help="Override consecutive_end_frames")
    ap.add_argument("--device", type=str, default="auto", help="Device (auto, cuda, cpu)")
    args = ap.parse_args()

    cfg = {}
    if Path(args.config).exists():
        cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8")) or {}
    gate_cfg = cfg.get("gatekeeper", {})
    frozen_tau = args.tau if args.tau is not None else float(gate_cfg.get("prob_end_threshold", 0.7))
    frozen_n = args.n if args.n is not None else int(gate_cfg.get("consecutive_end_frames", 5))

    if args.device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    else:
        device = args.device
    _tr, _va, test_ds, extractor, _w = prepare_datasets()
    clips_raw = load_test_clips(extractor)
    clips = [(f, l) for _cid, f, l in clips_raw]

    real_csv = Path("data/real/labels.csv")
    real_status = "real: pending recording"
    if real_csv.exists():
        rows = [l for l in real_csv.read_text().strip().splitlines()[1:] if l.strip()]
        if rows:
            real_status = f"real: {len(rows)} labelled clips (evaluation not implemented in phase 3 frame script)"

    results = {
        "tau": frozen_tau,
        "n_consecutive": frozen_n,
        "real": real_status,
        "models": {},
    }

    if args.ckpt is not None:
        eval_models = [("stu", VaniSTU, args.ckpt)]
    else:
        eval_models = [("stu", VaniSTU, "checkpoints/best.pt"), ("gru", VaniGRU, "checkpoints/gru_best.pt")]

    timeline = None
    for name, cls, ckpt in eval_models:
        model = cls()
        state = torch.load(ckpt, map_location="cpu")
        model.load_state_dict(state["state_dict"] if "state_dict" in state else state)
        model.to(device)
        seg = segment_table(model, clips, extractor, device, tau=frozen_tau, n=frozen_n)
        # Also compute at tau=0.8, n=3 for exact comparison with v1 results
        seg_v1_params = segment_table(model, clips, extractor, device, tau=0.8, n=3)

        if name == "stu":
            timeline = seg.pop("timeline_example")
            seg_v1_params.pop("timeline_example", None)
        else:
            seg.pop("timeline_example", None)
            seg_v1_params.pop("timeline_example", None)

        results["models"][name] = {
            "window_last10": window_metrics(model, test_ds, device),
            "segments": seg,
            "segments_tau0.8_n3": seg_v1_params,
        }
        print(f"{name} (tau={frozen_tau}, n={frozen_n}):", json.dumps(results["models"][name]["segments"]["durations"], indent=2))
        print(f"{name} (tau=0.8, n=3):", json.dumps(results["models"][name]["segments_tau0.8_n3"]["durations"], indent=2))

    # Add gate outcome against pre-registered gates
    if "stu" in results["models"]:
        stu_dur900 = results["models"]["stu"]["segments"]["durations"]["900"]
        prem_900 = stu_dur900["premature_commit_rate"]
        rec_900 = stu_dur900["end_recall"]
        passed = bool(prem_900 <= 0.05 and rec_900 >= 0.80)
        results["gate_outcome"] = {
            f"synthetic_test_tau{frozen_tau}_n{frozen_n}": {
                "stu": stu_dur900,
            },
            "preregistered_gates": {
                "premature_commit_rate_900ms": "<=0.05",
                "end_recall_900ms": ">=0.80",
            },
            "verdict": "PASS" if passed else "FAIL",
            "fallback": (
                "Use STU as noise/barge-in gate with text rules and merge window for pauses"
                if not passed else "Proceed to Phase 4"
            ),
        }

    if timeline is not None and args.ckpt is None:
        probs, labels = timeline
        Path("docs").mkdir(exist_ok=True)
        fig, ax = plt.subplots(figsize=(10, 4))
        t = np.arange(len(labels)) * FPS_MS / 1000.0
        for c, name_ in enumerate(CLASS_NAMES):
            ax.plot(t, probs[:, c], label=name_, linewidth=1)
        ax.set_xlabel("seconds")
        ax.set_ylabel("probability")
        ax.set_ylim(0, 1)
        ax.legend(loc="upper right", fontsize=8)
        ax.set_title("VaniSTU probabilities, synthetic test clip")
        fig.tight_layout()
        fig.savefig("docs/prob_timeline.png", dpi=120)
        print("wrote docs/prob_timeline.png")

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2))
    print(f"wrote {out}; {real_status}")


if __name__ == "__main__":
    main()
