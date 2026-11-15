"""Phase 5 Evaluation v2 Runner: Single pass with configs/final_v2.yaml on test split."""

import json
from pathlib import Path
import sys
import numpy as np
import soundfile as sf
import torch
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.audio.features import FeatureExtractor
from src.control.gatekeeper import GatekeeperStateMachine, Action, GatekeeperState
from src.control.text_rules import ends_mid_thought, is_question
from src.model.stu import VaniSTU

WINDOW_SIZE = 150
HOP_MS = 20.0


def extract_segments(labels: np.ndarray, cls: int):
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


def run_vanistu_v2(
    probs: np.ndarray,
    labels: np.ndarray,
    text_a: str,
    text_b: str,
    tau: float = 0.7,
    n_consecutive: int = 3,
    merge_window_ms: float = 2000.0,
    silence_fallback_ms: float = 1000.0,
) -> list[dict]:
    events = []
    sm = GatekeeperStateMachine(
        tau=tau,
        n_consecutive=n_consecutive,
        merge_window_sec=merge_window_ms / 1000.0,
    )

    pause_segs = extract_segments(labels, cls=2)
    end_segs = extract_segments(labels, cls=3)

    pause_start = pause_segs[0][0] if pause_segs else None
    pause_end = pause_segs[0][1] if pause_segs else None

    has_sent_clause_a = False
    has_sent_clause_b = False
    speech_started = False
    consecutive_silence_frames = 0
    silence_fallback_frames = int(silence_fallback_ms / HOP_MS) if silence_fallback_ms else 999999

    for t in range(len(probs)):
        time_ms = t * HOP_MS
        p_speech = float(probs[t, 0])
        p_nonspeech = float(probs[t, 1])
        p_pause = float(probs[t, 2])
        p_end = float(probs[t, 3])

        is_speech_frame = (labels[t] == 0)
        if is_speech_frame:
            speech_started = True
            consecutive_silence_frames = 0
        else:
            if speech_started:
                consecutive_silence_frames += 1

        # Feed transcript as speech finishes
        if pause_start is not None and t >= pause_start and not has_sent_clause_a:
            has_sent_clause_a = True
            acts = sm.handle_transcript(text_a, is_final=False)
            for a in acts:
                events.append({"frame": t, "time_ms": time_ms, "action": a.type, "text": a.text})

        if pause_end is not None and t == pause_end:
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

        # Silence fallback trigger
        if consecutive_silence_frames >= silence_fallback_frames:
            consecutive_silence_frames = 0
            if sm.state == GatekeeperState.LISTENING:
                if sm.current_text:
                    clean_text = sm.current_text.strip()
                    if ends_mid_thought(clean_text):
                        sm.state = GatekeeperState.HOLD
                        sm.hold_start_ms = time_ms
                        sm.buffered_text = sm._combine_text(clean_text)
                        sm.current_text = ""
                        events.append({"frame": t, "time_ms": time_ms, "action": "hold", "text": sm.buffered_text})
                    else:
                        full_text = sm._combine_text(clean_text)
                        events.append({"frame": t, "time_ms": time_ms, "action": "commit", "text": full_text})
                        events.append({"frame": t, "time_ms": time_ms, "action": "fire_llm", "text": full_text})
                        sm.state = GatekeeperState.LISTENING
                        sm.buffered_text = ""
                        sm.current_text = ""
                        sm.hold_start_ms = None
                        sm.speech_started = False
                else:
                    sm.state = GatekeeperState.COMMIT_SENT
                    events.append({"frame": t, "time_ms": time_ms, "action": "commit"})

    return events


def compute_metrics_for_records(system_name: str, records: list[dict], labels_dir: Path) -> dict:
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

        pauses = extract_segments(labels, cls=2)
        end_turns = extract_segments(labels, cls=3)

        total_pauses += len(pauses)
        total_turns += len(end_turns)

        events = item["events"]
        fire_frames = [ev["frame"] for ev in events if ev.get("action") in ["fire", "fire_llm"]]

        for s_p, e_p in pauses:
            cutoff = any(s_p <= ff < e_p for ff in fire_frames)
            if cutoff:
                premature_cutoffs += 1

        for s_e, e_e in end_turns:
            relevant_fires = [ff for ff in fire_frames if ff >= s_e]
            if relevant_fires:
                correct_turns += 1
                fire_frame = relevant_fires[0]
                lat_ms = (fire_frame - s_e) * 20.0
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
    cfg_path = root / "configs" / "final_v2.yaml"
    cfg = yaml.safe_load(cfg_path.read_text())
    gk_cfg = cfg["gatekeeper"]

    tau = gk_cfg["prob_end_threshold"]
    n_consec = gk_cfg["consecutive_end_frames"]
    silence_fb = gk_cfg.get("silence_fallback_ms", 1000.0)
    merge_sec = gk_cfg.get("merge_window_sec", 2.0)

    splits = json.loads((root / "data" / "splits.json").read_text())
    test_ids = splits["test"]

    # Load complete sentences map
    sentences_map = {}
    with open(root / "data" / "sentences.jsonl", "r", encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            sentences_map[d["id"]] = (d.get("a", ""), d.get("b", ""))

    with open(root / "data" / "sentences_everyday_500.jsonl", "r", encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            ca = d.get("clause_a")
            cb = d.get("clause_b")
            if ca and cb:
                sentences_map[d["id"]] = (ca, cb)
            else:
                sentences_map[d["id"]] = ("", d.get("text", ""))

    # Feature Extractor and STU Model
    extractor = FeatureExtractor(feat_stats_path=root / "data" / "feat_stats.json")
    norm = torch.load(root / "data" / "norm_stats.pt", map_location="cpu", weights_only=False)
    extractor.mean = norm["mean"]
    extractor.std = norm["std"]

    model = VaniSTU()
    st = torch.load(root / "checkpoints" / "best.pt", map_location="cpu", weights_only=False)
    model.load_state_dict(st["state_dict"] if "state_dict" in st else st)
    model.eval()

    out_sys_dir = root / "eval" / "results" / "systems_v2"
    out_sys_dir.mkdir(parents=True, exist_ok=True)

    b0_logs, b1_logs, vanistu_logs = [], [], []

    for cid in test_ids:
        wav_path = root / "data" / "wav" / f"{cid}.wav"
        lbl_path = root / "data" / "labels" / f"{cid}.npy"
        if not wav_path.exists() or not lbl_path.exists():
            continue

        audio, _ = sf.read(wav_path)
        labels = np.load(lbl_path)
        txt_a, txt_b = sentences_map.get(cid, ("", ""))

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

        b0_evs = run_b0(labels, silence_threshold_ms=500.0)
        b0_logs.append({"clip_id": cid, "system": "B0", "events": b0_evs, "duration_frames": T})

        b1_evs = run_b1(labels, silence_threshold_ms=1500.0)
        b1_logs.append({"clip_id": cid, "system": "B1", "events": b1_evs, "duration_frames": T})

        vanistu_evs = run_vanistu_v2(
            probs, labels, txt_a, txt_b,
            tau=tau, n_consecutive=n_consec,
            merge_window_ms=merge_sec * 1000.0,
            silence_fallback_ms=silence_fb,
        )
        vanistu_logs.append({"clip_id": cid, "system": "VaniSTU", "events": vanistu_evs, "duration_frames": T})

    # Save v2 systems logs
    for sys_name, log_data in [("B0", b0_logs), ("B1", b1_logs), ("VaniSTU", vanistu_logs)]:
        fpath = out_sys_dir / f"{sys_name}.jsonl"
        with open(fpath, "w", encoding="utf-8") as f:
            for item in log_data:
                f.write(json.dumps(item) + "\n")
        print(f"Wrote {len(log_data)} logs to {fpath}")

    # Compute metrics
    labels_dir = root / "data" / "labels"
    m_b0 = compute_metrics_for_records("B0", b0_logs, labels_dir)
    m_b1 = compute_metrics_for_records("B1", b1_logs, labels_dir)
    m_vanistu = compute_metrics_for_records("VaniSTU", vanistu_logs, labels_dir)

    results_v2 = {
        "benchmark": "Phase 5 v2 System Comparison on Held-out Test Split",
        "configuration": "configs/final_v2.yaml",
        "systems": {
            "B0": m_b0,
            "B1": m_b1,
            "VaniSTU": m_vanistu,
        }
    }

    out_file = root / "eval" / "results" / "phase5_v2.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(results_v2, f, indent=2)
    print(f"\nWrote results to {out_file}")

    print("\n=== Phase 5 v2 Test Results ===")
    print(f"B0:      Premature={m_b0['premature_cutoff_rate']*100:.1f}%, Recall={m_b0['turn_recall']*100:.1f}%, MedLat={m_b0['median_added_latency_ms']}ms")
    print(f"B1:      Premature={m_b1['premature_cutoff_rate']*100:.1f}%, Recall={m_b1['turn_recall']*100:.1f}%, MedLat={m_b1['median_added_latency_ms']}")
    print(f"VaniSTU: Premature={m_vanistu['premature_cutoff_rate']*100:.1f}%, Recall={m_vanistu['turn_recall']*100:.1f}%, MedLat={m_vanistu['median_added_latency_ms']}ms, P90={m_vanistu['p90_added_latency_ms']}ms")


if __name__ == "__main__":
    main()
