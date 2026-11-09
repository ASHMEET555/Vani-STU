"""Train Phase 3 Final candidates across seeds on GPU."""

import csv
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import torch
from src.model.train import train_one

RULES = ["v1", "v2"]
SEEDS = [42, 1, 2]

PROGRESS_PATH = Path("PROGRESS.md")


def update_progress_file():
    lines = [
        "# Phase 3 Final Iteration Progress\n",
        "## Hardware & Baseline",
        f"- Device: {torch.cuda.get_device_name(0)} (CUDA {torch.cuda.is_available()}, PyTorch {torch.__version__})",
        "- STU 1-epoch GPU time: ~2.24s (vs ~20-22s on CPU, ~10x speedup)\n",
        "## Pre-registration",
        "- Frozen in SPEC §12: Data `splits_aug.json`, candidates rule v1 and rule v2, seeds [42, 1, 2], selection on validation only. Commit: `5416b64`.\n",
        "## Training Runs (Candidates x Seeds)\n",
        "| Rule | Seed | Epochs | Best Val END F1 | Val Premature@500 | Checkpoint | Status |",
        "|---|---|---|---|---|---|---|",
    ]

    for rule in RULES:
        for seed in SEEDS:
            ckpt_path = Path(f"checkpoints/final/{rule}_seed{seed}.pt")
            log_path = Path(f"logs/final/{rule}_seed{seed}.csv")
            if log_path.exists():
                with open(log_path, "r", encoding="utf-8") as f:
                    rows = list(csv.DictReader(f))
                if len(rows) == 30 and ckpt_path.exists():
                    state = torch.load(ckpt_path, map_location="cpu")
                    best_epoch = state.get("epoch", "-")
                    best_f1 = state.get("val_end_f1", 0.0)
                    best_proxy = state.get("premature_proxy_500ms", 0.0)
                    lines.append(f"| {rule} | {seed} | {len(rows)}/30 | {best_f1:.4f} (ep {best_epoch}) | {best_proxy:.4f} | `{ckpt_path}` | DONE |")
                else:
                    lines.append(f"| {rule} | {seed} | {len(rows)}/30 | - | - | `{ckpt_path}` | RUNNING |")
            else:
                lines.append(f"| {rule} | {seed} | 0/30 | - | - | `{ckpt_path}` | PENDING |")

    PROGRESS_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    print(f"CUDA available: {torch.cuda.is_available()}, Device: {torch.cuda.get_device_name(0)}")
    for rule in RULES:
        for seed in SEEDS:
            ckpt_path = Path(f"checkpoints/final/{rule}_seed{seed}.pt")
            log_path = Path(f"logs/final/{rule}_seed{seed}.csv")
            print(f"\n==========================================")
            print(f"Starting run: rule={rule}, seed={seed}")
            print(f"Checkpoint: {ckpt_path}, Log: {log_path}")
            print(f"==========================================")

            t0 = time.perf_counter()
            res = train_one(
                model_name="stu",
                epochs=30,
                batch=128,
                splits_path="data/splits_aug.json",
                manifest_path="data/augmented_manifest_aug.jsonl",
                ckpt_path=ckpt_path,
                log_path=log_path,
                seed=seed,
                rule=rule,
                device="auto",
                resume=True,
            )
            elapsed = time.perf_counter() - t0
            print(f"Finished {rule} seed {seed} in {elapsed:.1f}s: {res}")

            # Verify 30 epochs
            with open(log_path, "r", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            assert len(rows) == 30, f"Error: {log_path} has {len(rows)} epochs, expected 30!"

            update_progress_file()
            print(f"Updated {PROGRESS_PATH}")


if __name__ == "__main__":
    main()
