"""Run systems B0, B1, and VaniSTU on the test split (Phase 5 Step 1)."""

import argparse
import json
from pathlib import Path
import sys
import numpy as np
import soundfile as sf
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.audio.features import FeatureExtractor
from src.control.gatekeeper import GatekeeperStateMachine, Action
from src.control.text_rules import ends_mid_thought, is_question
from src.model.stu import VaniSTU

WINDOW_SIZE = 150
HOP_MS = 20.0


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


def run_b0(labels: np.ndarray, silence_threshold_ms: float = 500.0) -> list[dict]:
    """B0: Fires after 500ms of non-speech/silence without STU or text rules."""
    thresh_frames = int(silence_threshold_ms / HOP_MS)
    events = []
    silence_run = 0

    for t, label in enumerate(labels):
        is_speech = (label == 0)
        if not is_speech:
            silence_run += 1
            if silence_run == thresh_frames:
                events.append({
                    "frame": t,
                    "time_ms": t * HOP_MS,
                    "action": "fire",
                    "silence_ms": silence_threshold_ms,
                })
        else:
            silence_run = 0

    return events


def run_b1(labels: np.ndarray, silence_threshold_ms: float = 1500.0) -> list[dict]:
    """B1: Fires after 1500ms of non-speech/silence without STU."""
    thresh_frames = int(silence_threshold_ms / HOP_MS)
    events = []
    silence_run = 0

    for t, label in enumerate(labels):
        is_speech = (label == 0)
        if not is_speech:
            silence_run += 1
            if silence_run == thresh_frames:
                events.append({
                    "frame": t,
                    "time_ms": t * HOP_MS,
                    "action": "fire",
                    "silence_ms": silence_threshold_ms,
                })
        else:
            silence_run = 0

    return events


def run_vanistu(
    probs: np.ndarray,
    labels: np.ndarray,
    text_a: str,
    text_b: str,
    tau: float = 0.6,
    n_consecutive: int = 2,
    merge_window_ms: float = 2000.0,
) -> list[dict]:
    """VaniSTU: STU P(END) >= tau for n frames, text rules, and merge window."""
    events = []
    sm = GatekeeperStateMachine(tau=tau, n_consecutive=n_consecutive, merge_window_sec=merge_window_ms / 1000.0)

    # Clause A speech boundaries
    pause_segs = extract_segments(labels, cls=2)
    end_segs = extract_segments(labels, cls=3)

    pause_start = pause_segs[0][0] if pause_segs else None
    pause_end = pause_segs[0][1] if pause_segs else None

    has_sent_clause_a = False
    has_sent_clause_b = False

    for t in range(len(probs)):
        time_ms = t * HOP_MS
        p_speech = float(probs[t, 0])
        p_nonspeech = float(probs[t, 1])
        p_pause = float(probs[t, 2])
        p_end = float(probs[t, 3])

        # Feed transcript as speech finishes
        if pause_start is not None and t >= pause_start and not has_sent_clause_a:
            has_sent_clause_a = True
            acts = sm.handle_transcript(text_a, is_final=False)
            for a in acts:
                events.append({"frame": t, "time_ms": time_ms, "action": a.type, "text": a.text})

        if pause_end is not None and t == pause_end:
            # User resumes speaking
            acts = sm.handle_speech_start()
            for a in acts:
                events.append({"frame": t, "time_ms": time_ms, "action": a.type, "text": a.text})

        if end_segs and t >= end_segs[0][0] and not has_sent_clause_b:
            has_sent_clause_b = True
            is_q = is_question(text_b)
            full = f"{text_a} {text_b}".strip()
            acts = sm.handle_transcript(full, is_final=is_q)
            for a in acts:
                events.append({"frame": t, "time_ms": time_ms, "action": a.type, "text": a.text})

        # Timer tick
        timer_acts = sm.handle_timer_tick(time_ms)
        for a in timer_acts:
            events.append({"frame": t, "time_ms": time_ms, "action": a.type, "text": a.text})

        # STU probs
        stu_acts = sm.handle_stu_probs(p_end, p_nonspeech, p_speech)
        for a in stu_acts:
            events.append({"frame": t, "time_ms": time_ms, "action": a.type, "text": a.text})

    return events


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="Use live mode if configured")
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    splits_path = root / "data" / "splits.json"
    with open(splits_path, "r", encoding="utf-8") as f:
        splits = json.load(f)
    test_ids = splits["test"]

    sentences_map = {}
    with open(root / "data" / "sentences.jsonl", "r", encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            sentences_map[d["id"]] = d

    # Load STU model and extractor
    extractor = FeatureExtractor(feat_stats_path=root / "data" / "feat_stats.json")
    norm = torch.load(root / "data" / "norm_stats.pt", map_location="cpu", weights_only=False)
    extractor.mean = norm["mean"]
    extractor.std = norm["std"]

    model = VaniSTU()
    state = torch.load(root / "checkpoints" / "final" / "v2_seed42.pt", map_location="cpu", weights_only=False)
    model.load_state_dict(state["state_dict"] if "state_dict" in state else state)
    model.eval()

    out_dir = root / "eval" / "results" / "systems"
    out_dir.mkdir(parents=True, exist_ok=True)

    b0_logs, b1_logs, vanistu_logs = [], [], []

    for cid in test_ids:
        wav_path = root / "data" / "wav" / f"{cid}.wav"
        lbl_path = root / "data" / "labels" / f"{cid}.npy"
        if not wav_path.exists() or not lbl_path.exists():
            continue

        audio, sr = sf.read(wav_path)
        labels = np.load(lbl_path)
        sent = sentences_map.get(cid, {})
        txt_a = sent.get("a", "")
        txt_b = sent.get("b", "")

        # Compute STU probabilities (use cached features if present)
        feat_cache_f = root / "data" / "features" / f"{cid}.npy"
        if feat_cache_f.exists():
            feats = np.load(feat_cache_f)
        else:
            feats = extractor.extract_features(audio)
        T = len(feats)
        windows = []
        for t in range(T):
            if t < WINDOW_SIZE:
                win = np.pad(feats[: t + 1], ((WINDOW_SIZE - t - 1, 0), (0, 0)), mode="edge")
            else:
                win = feats[t - WINDOW_SIZE + 1 : t + 1]
            windows.append(win)

        batch = torch.from_numpy(np.stack(windows)).float()
        if extractor.mean is not None:
            batch = (batch - extractor.mean) / torch.clamp(extractor.std, min=1e-5)
        with torch.no_grad():
            logits = model(batch)[:, -1]
            probs = torch.softmax(logits, dim=-1).numpy()

        # Run B0
        b0_evs = run_b0(labels, silence_threshold_ms=500.0)
        b0_logs.append({"clip_id": cid, "system": "B0", "events": b0_evs, "duration_frames": T})

        # Run B1
        b1_evs = run_b1(labels, silence_threshold_ms=1500.0)
        b1_logs.append({"clip_id": cid, "system": "B1", "events": b1_evs, "duration_frames": T})

        # Run VaniSTU
        vanistu_evs = run_vanistu(probs, labels, txt_a, txt_b, tau=0.6, n_consecutive=2)
        vanistu_logs.append({"clip_id": cid, "system": "VaniSTU", "events": vanistu_evs, "duration_frames": T})

    # Write system logs
    for sys_name, log_data in [("B0", b0_logs), ("B1", b1_logs), ("VaniSTU", vanistu_logs)]:
        fpath = out_dir / f"{sys_name}.jsonl"
        with open(fpath, "w", encoding="utf-8") as f:
            for item in log_data:
                f.write(json.dumps(item) + "\n")
        print(f"Wrote {len(log_data)} clip logs to {fpath}")


if __name__ == "__main__":
    main()
