"""Evaluation of trained VaniSTU model on real human Hinglish audio from MUCS-Hinglish.

Validates model behavior on 50 real Indian human speech recordings:
1. Speech Frame Accuracy: Fraction of active human speech frames correctly classified as SPEECH.
2. False Cut-off Rate: Any false premature END_OF_TURN decision firing during active human speech.
3. Class Distribution across all real human frames.
"""

import argparse
import json
import logging
from pathlib import Path
import numpy as np
import pandas as pd
import soundfile as sf
import torch
import sys

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.audio.features import FeatureExtractor
from src.data.dataset import WINDOW_SIZE
from src.model.stu import VaniSTU

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

CLASS_NAMES = ["SPEECH", "NON_SPEECH", "THINKING_PAUSE", "END_OF_TURN"]


def eval_real_mucs(
    ckpt_path: Path = Path("checkpoints/best.pt"),
    norm_stats_path: Path = Path("data/norm_stats.pt"),
    mucs_dir: Path = Path("data/real_mucs"),
    tau: float = 0.8,
    n_consecutive: int = 3,
) -> dict:
    labels_csv = mucs_dir / "labels.csv"
    wav_dir = mucs_dir / "wav"

    if not labels_csv.exists() or not wav_dir.exists():
        raise FileNotFoundError(f"MUCS dataset not found at {mucs_dir}")

    df = pd.read_csv(labels_csv)
    logger.info("Found %d real human clips in %s", len(df), labels_csv)

    # Load extractor and normalization stats
    extractor = FeatureExtractor()
    if norm_stats_path.exists():
        stats = torch.load(norm_stats_path, map_location="cpu")
        extractor.mean = stats["mean"]
        extractor.std = stats["std"]
        logger.info("Loaded feature normalization stats from %s", norm_stats_path)
    else:
        logger.warning("Normalization stats not found at %s", norm_stats_path)

    # Load model
    model = VaniSTU()
    state = torch.load(ckpt_path, map_location="cpu")
    model.load_state_dict(state["state_dict"] if "state_dict" in state else state)
    model.eval()

    total_frames = 0
    class_frame_counts = np.zeros(4, dtype=np.int64)
    false_end_firings = 0
    total_clips_evaluated = 0
    per_clip_results = []

    with torch.no_grad():
        for _, row in df.iterrows():
            clip_id = row["clip_id"]
            wav_path = wav_dir / f"{clip_id}.wav"
            if not wav_path.exists():
                continue

            audio, sr = sf.read(wav_path)
            feats = extractor.extract_features(audio)
            T = len(feats)
            if T == 0:
                continue

            # Build sliding windows of size WINDOW_SIZE
            windows = []
            for t in range(T):
                start = t - WINDOW_SIZE + 1
                if start < 0:
                    win = np.pad(feats[: t + 1], ((WINDOW_SIZE - t - 1, 0), (0, 0)), mode="edge")
                else:
                    win = feats[start : t + 1]
                windows.append(win)

            batch = torch.from_numpy(np.stack(windows)).float()
            if extractor.mean is not None:
                batch = (batch - extractor.mean) / torch.clamp(extractor.std, min=1e-5)

            logits = model(batch)[:, -1]
            probs = torch.softmax(logits, dim=-1).cpu().numpy()
            preds = probs.argmax(axis=-1)

            total_frames += T
            for p in preds:
                class_frame_counts[p] += 1

            # Check for false END decisions (P(END) > tau for n consecutive frames during active human speech)
            end_probs = probs[:, 3]
            consec = 0
            fired_end = False
            for p_end in end_probs:
                if p_end > tau:
                    consec += 1
                    if consec >= n_consecutive:
                        fired_end = True
                        break
                else:
                    consec = 0

            if fired_end:
                false_end_firings += 1

            total_clips_evaluated += 1
            per_clip_results.append({
                "clip_id": clip_id,
                "duration_s": row["duration_s"],
                "frames": T,
                "speech_frame_pct": round(float((preds == 0).sum()) / T * 100, 1),
                "fired_false_end": fired_end,
            })

    speech_accuracy = float(class_frame_counts[0]) / max(total_frames, 1)
    false_end_rate = float(false_end_firings) / max(total_clips_evaluated, 1)

    result = {
        "dataset": "dianavdavidson/MUCS-Hinglish",
        "total_clips": total_clips_evaluated,
        "total_frames": total_frames,
        "decision_rule": {"tau": tau, "n_consecutive": n_consecutive},
        "speech_frame_accuracy": round(speech_accuracy, 4),
        "false_turn_end_cut_off_rate": round(false_end_rate, 4),
        "class_frame_distribution": {
            CLASS_NAMES[i]: int(class_frame_counts[i]) for i in range(4)
        },
        "class_frame_percentages": {
            CLASS_NAMES[i]: round(float(class_frame_counts[i]) / max(total_frames, 1) * 100, 2)
            for i in range(4)
        },
    }

    logger.info("=== Real Human MUCS Evaluation Results ===")
    logger.info("Total clips evaluated: %d (%d frames)", total_clips_evaluated, total_frames)
    logger.info("Speech frame accuracy: %.2f%%", speech_accuracy * 100)
    logger.info("False turn-end cutoff rate: %.2f%% (%d/%d clips)", false_end_rate * 100, false_end_firings, total_clips_evaluated)
    logger.info("Class distribution: %s", result["class_frame_percentages"])

    out_file = Path("eval/results/real_mucs_eval.json")
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    logger.info("Saved results to %s", out_file)

    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ckpt", type=str, default="checkpoints/best.pt")
    parser.add_argument("--tau", type=float, default=0.8)
    parser.add_argument("--n", type=int, default=3)
    args = parser.parse_args()

    eval_real_mucs(
        ckpt_path=Path(args.ckpt),
        tau=args.tau,
        n_consecutive=args.n,
    )
