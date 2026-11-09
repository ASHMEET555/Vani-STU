"""Train VaniSTU (or GRU baseline) per IMPLEMENTATION_PLAN Phase 3 Step 3.

AdamW lr 2e-3, wd 1e-4, cosine over 30 epochs, batch 128, seed 42.
Loss: class-weighted CE on last 10 frames. Checkpoint: best val END F1 only.
Splits come from data/splits.json via src.data.dataset.prepare_datasets().
The test split is never touched here.
"""

import argparse
import csv
import json
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader

from src.data.dataset import prepare_datasets
from src.model.losses import class_weights_from_labels, weighted_last10_loss
from src.model.stu import VaniSTU

SEED = 42


def end_f1_and_proxy(model, loader, device):
    """Val END F1: class 3 over frames labelled 2 or 3 (last-10 frames).
    Premature proxy at 500 ms: fraction of THINKING_PAUSE (2) frames predicted 3."""
    model.eval()
    tp = fp = fn = pause_pred_end = pause_total = 0
    with torch.no_grad():
        for x, y in loader:
            logits = model(x.to(device))[:, -10:]
            pred = logits.argmax(-1).cpu()
            mask = (y == 2) | (y == 3)
            p, t = pred[mask], y[mask]
            tp += int(((p == 3) & (t == 3)).sum())
            fp += int(((p == 3) & (t == 2)).sum())
            fn += int(((p != 3) & (t == 3)).sum())
            pause_pred_end += int(((pred == 3) & (y == 2)).sum())
            pause_total += int((y == 2).sum())
    prec = tp / max(tp + fp, 1)
    rec = tp / max(tp + fn, 1)
    f1 = 2 * prec * rec / max(prec + rec, 1e-12) if (prec + rec) else 0.0
    proxy = pause_pred_end / max(pause_total, 1)
    return f1, proxy


def train_one(
    model_name: str,
    epochs: int = 30,
    batch: int = 128,
    splits_path: str | Path = Path("data/splits.json"),
    manifest_path: str | Path = Path("data/augmented_manifest.jsonl"),
    ckpt_path: str | Path | None = None,
    log_path: str | Path | None = None,
) -> dict:
    torch.manual_seed(SEED)
    np.random.seed(SEED)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    train_ds, val_ds, _test_ds, _extractor, _w = prepare_datasets(
        manifest_path=Path(manifest_path),
        splits_path=Path(splits_path),
    )  # test untouched for training/selection
    train_labels = np.concatenate([train_ds[i][1].numpy() for i in range(len(train_ds))])
    weights = class_weights_from_labels(train_labels)

    if model_name == "stu":
        model = VaniSTU()
    else:
        from src.model.gru import VaniGRU

        model = VaniGRU()
    model.to(device)
    n_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    print(f"{model_name}: trainable params={n_params} device={device} train_windows={len(train_ds)} val_windows={len(val_ds)}")

    train_loader = DataLoader(train_ds, batch_size=batch, shuffle=True)
    val_loader = DataLoader(val_ds, batch_size=batch)
    opt = torch.optim.AdamW(model.parameters(), lr=2e-3, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)

    is_stu = model_name == "stu"
    if ckpt_path is None:
        ckpt_path = Path("checkpoints/best.pt" if is_stu else "checkpoints/gru_best.pt")
    else:
        ckpt_path = Path(ckpt_path)
    if log_path is None:
        log_path = Path("logs/train_stu.csv" if is_stu else "logs/train_gru.csv")
    else:
        log_path = Path(log_path)
    ckpt_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    best_f1 = -1.0
    rows = []
    for epoch in range(1, epochs + 1):
        model.train()
        total, nb = 0.0, 0
        for x, y in train_loader:
            opt.zero_grad()
            loss = weighted_last10_loss(model(x.to(device)), y.to(device), weights)
            loss.backward()
            opt.step()
            total += float(loss.item()); nb += 1
        sched.step()
        f1, proxy = end_f1_and_proxy(model, val_loader, device)
        lr = sched.get_last_lr()[0]
        rows.append({"epoch": epoch, "train_loss": total / max(nb, 1), "val_end_f1": f1, "premature_proxy_500ms": proxy, "lr": lr})
        print(f"epoch {epoch:02d} loss={rows[-1]['train_loss']:.4f} val_end_f1={f1:.4f} premature_proxy_500ms={proxy:.4f} lr={lr:.6f}")
        if f1 > best_f1:
            best_f1 = f1
            torch.save({"state_dict": model.state_dict(), "model": model_name, "val_end_f1": f1, "epoch": epoch}, ckpt_path)
    with open(log_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    print(f"best val_end_f1={best_f1:.4f} ckpt={ckpt_path} log={log_path}")
    return {"model": model_name, "params": n_params, "best_val_end_f1": best_f1, "ckpt": str(ckpt_path), "log": str(log_path)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", choices=["stu", "gru"], default="stu")
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--batch", type=int, default=128)
    ap.add_argument("--splits", type=str, default="data/splits.json")
    ap.add_argument("--manifest", type=str, default="data/augmented_manifest.jsonl")
    ap.add_argument("--ckpt", type=str, default=None)
    ap.add_argument("--log", type=str, default=None)
    args = ap.parse_args()
    result = train_one(
        args.model,
        args.epochs,
        args.batch,
        splits_path=args.splits,
        manifest_path=args.manifest,
        ckpt_path=args.ckpt,
        log_path=args.log,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
