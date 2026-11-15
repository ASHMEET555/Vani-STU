"""Validation-only grid search to recalibrate Gatekeeper turn recall and premature cutoff.

Evaluates on splits['val'] ONLY. Test set is strictly untouched.
"""

import json
from pathlib import Path
import sys
import numpy as np
import soundfile as sf
import torch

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


def run_vanistu_sim(
    probs: np.ndarray,
    labels: np.ndarray,
    text_a: str,
    text_b: str,
    tau: float = 0.6,
    n_consecutive: int = 2,
    merge_window_ms: float = 2000.0,
    silence_fallback_ms: float = 800.0,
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
            consecutive_silence_frames = 0  # Trigger once per silence run
            if sm.state == GatekeeperState.LISTENING:
                # Commit from silence timeout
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


def eval_val_set(probs_dict, labels_dict, texts_dict, tau, n, silence_fb):
    total_pauses = 0
    premature_cutoffs = 0
    total_turns = 0
    correct_turns = 0
    latencies_ms = []

    for cid, probs in probs_dict.items():
        labels = labels_dict[cid]
        txt_a, txt_b = texts_dict[cid]

        pauses = extract_segments(labels, cls=2)
        end_turns = extract_segments(labels, cls=3)

        total_pauses += len(pauses)
        total_turns += len(end_turns)

        evs = run_vanistu_sim(
            probs, labels, txt_a, txt_b,
            tau=tau, n_consecutive=n,
            silence_fallback_ms=silence_fb,
        )

        fire_frames = [ev["frame"] for ev in evs if ev.get("action") in ["fire", "fire_llm"]]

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

    prem_rate = premature_cutoffs / max(1, total_pauses)
    recall = correct_turns / max(1, total_turns)
    med_lat = float(np.median(latencies_ms)) if latencies_ms else None
    p90_lat = float(np.percentile(latencies_ms, 90)) if latencies_ms else None

    return {
        "tau": tau,
        "n": n,
        "silence_fb": silence_fb,
        "total_pauses": total_pauses,
        "premature_cutoffs": premature_cutoffs,
        "premature_rate": prem_rate,
        "total_turns": total_turns,
        "correct_turns": correct_turns,
        "recall": recall,
        "median_lat": med_lat,
        "p90_lat": p90_lat,
        "meets_targets": bool(recall >= 0.80 and prem_rate <= 0.10),
    }


def main():
    root = Path(__file__).resolve().parents[1]
    splits = json.loads((root / "data" / "splits.json").read_text())
    val_ids = splits["val"]

    # Build comprehensive sentence map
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

    # Feature Extractor and Checkpoint
    extractor = FeatureExtractor(feat_stats_path=root / "data" / "feat_stats.json")
    norm = torch.load(root / "data" / "norm_stats.pt", map_location="cpu", weights_only=False)
    extractor.mean = norm["mean"]
    extractor.std = norm["std"]

    for ckpt_name in ["best.pt", "final/v2_seed42.pt"]:
        ckpt_path = root / "checkpoints" / ckpt_name
        print(f"\n================ Loading {ckpt_name} ================")
        model = VaniSTU()
        st = torch.load(ckpt_path, map_location="cpu", weights_only=False)
        model.load_state_dict(st["state_dict"] if "state_dict" in st else st)
        model.eval()

        probs_dict = {}
        labels_dict = {}
        texts_dict = {}

        for cid in val_ids:
            wav_path = root / "data" / "wav" / f"{cid}.wav"
            lbl_path = root / "data" / "labels" / f"{cid}.npy"
            if not wav_path.exists() or not lbl_path.exists():
                continue

            labels = np.load(lbl_path)
            txt_a, txt_b = sentences_map.get(cid, ("", ""))

            feat_cache_f = root / "data" / "features" / f"{cid}.npy"
            if feat_cache_f.exists():
                feats = np.load(feat_cache_f)
            else:
                audio, _ = sf.read(wav_path)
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

            probs_dict[cid] = probs
            labels_dict[cid] = labels
            texts_dict[cid] = (txt_a, txt_b)

        print(f"Loaded {len(probs_dict)} validation clips.")

        # Grid search
        taus = [0.5, 0.6, 0.7]
        ns = [2, 3, 5]
        fallbacks = [None, 500.0, 600.0, 700.0, 800.0, 1000.0]

        results = []
        for tau in taus:
            for n in ns:
                for fb in fallbacks:
                    res = eval_val_set(probs_dict, labels_dict, texts_dict, tau, n, fb)
                    results.append(res)
                    if res["meets_targets"]:
                        print(f"--> TARGET MET: tau={tau}, n={n}, fb={fb}ms -> Recall={res['recall']*100:.1f}%, Prem={res['premature_rate']*100:.1f}%, MedLat={res['median_lat']:.1f}ms")

        # Sort: first meets_targets, then highest recall, then lowest premature, then lowest median_lat
        results.sort(key=lambda r: (not r["meets_targets"], -r["recall"], r["premature_rate"], r["median_lat"] or 9999))
        print("\nTop 10 configurations on validation:")
        for r in results[:10]:
            print(f"tau={r['tau']}, n={r['n']}, fb={r['silence_fb']} | Recall: {r['recall']*100:.1f}% ({r['correct_turns']}/{r['total_turns']}) | Premature: {r['premature_rate']*100:.1f}% ({r['premature_cutoffs']}/{r['total_pauses']}) | MedLat: {r['median_lat']}ms | P90: {r['p90_lat']}ms | Meets: {r['meets_targets']}")


if __name__ == "__main__":
    main()
