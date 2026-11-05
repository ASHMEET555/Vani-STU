"""Deterministic split assignment for VaniSTU clips.

Rules (SPEC section 9, IMPLEMENTATION_PLAN Phase 2):
- Split by sentence first: clips sharing a sentence id stay in one split.
- No voice appears in more than one split (speech clips only; ``non_speech``
  clips have voice ``"none"`` and carry no sentence, so they are distributed
  across splits and recorded as exempt in the output metadata).
- Fixed seed. Writes data/splits.json.
"""

import json
import random
from collections import Counter, defaultdict
from pathlib import Path

SEED = 42
TARGETS = {"train": 0.70, "val": 0.15, "test": 0.15}
SPLIT_NAMES = ["train", "val", "test"]


def build_splits(clips: list[dict]) -> dict:
    """Return splits dict for manifest rows with id/type/voice keys.

    Sentence id for a speech clip is its clip id (one synthesized clip per
    sentence in data/sentences.jsonl). Raises ValueError if a sentence group
    spans multiple voices, since sentence-disjoint and voice-disjoint splits
    would then be impossible without dropping clips.
    """
    sentence_groups: dict[str, list[dict]] = defaultdict(list)
    voice_counts: Counter = Counter()
    non_speech = []
    for c in clips:
        if c["type"] == "non_speech" or c.get("voice") in (None, "none"):
            non_speech.append(c)
            continue
        sentence_groups[c["id"]].append(c)
        voice_counts[c["voice"]] += 1

    for sid, group in sentence_groups.items():
        voices = {c["voice"] for c in group}
        if len(voices) > 1:
            raise ValueError(f"sentence {sid} spans voices {sorted(voices)}; disjoint split impossible")

    # Assign each whole voice to the split with the largest target deficit.
    total_speech = sum(voice_counts.values())
    assigned_voice: dict[str, str] = {}
    counts = Counter()
    for voice, n in voice_counts.most_common():
        split = max(
            SPLIT_NAMES,
            key=lambda s: TARGETS[s] * total_speech - counts[s],
        )
        assigned_voice[voice] = split
        counts[split] += n

    splits: dict[str, list[str]] = {s: [] for s in SPLIT_NAMES}
    split_voices: dict[str, set] = {s: set() for s in SPLIT_NAMES}
    split_sentences: dict[str, set] = {s: set() for s in SPLIT_NAMES}
    for sid, group in sentence_groups.items():
        split = assigned_voice[group[0]["voice"]]
        for c in group:
            splits[split].append(c["id"])
            split_voices[split].add(c["voice"])
            split_sentences[split].add(sid)

    # Non-speech clips: no voice, no sentence. Distribute by seed, exempt.
    rng = random.Random(SEED)
    shuffled = list(non_speech)
    rng.shuffle(shuffled)
    n = len(shuffled)
    n_train = int(round(n * TARGETS["train"]))
    n_val = int(round(n * TARGETS["val"]))
    for split, chunk in zip(
        SPLIT_NAMES,
        [shuffled[:n_train], shuffled[n_train : n_train + n_val], shuffled[n_train + n_val :]],
    ):
        splits[split].extend(c["id"] for c in chunk)

    for s in SPLIT_NAMES:
        splits[s] = sorted(splits[s])

    return {
        "seed": SEED,
        "targets": TARGETS,
        "voice_assignment": assigned_voice,
        "non_speech_voice_exempt": True,
        **{s: splits[s] for s in SPLIT_NAMES},
        "counts": {
            s: {
                "clips": len(splits[s]),
                "voices": {v: voice_counts[v] for v in sorted(split_voices[s])},
                "voice_count": len(split_voices[s]),
                "sentence_count": len(split_sentences[s]),
            }
            for s in SPLIT_NAMES
        },
    }


def main() -> None:
    manifest = Path("data/augmented_manifest.jsonl")
    clips = [json.loads(line) for line in manifest.read_text(encoding="utf-8").splitlines() if line.strip()]
    result = build_splits(clips)
    out = Path("data/splits.json")
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    for s in SPLIT_NAMES:
        c = result["counts"][s]
        print(f"{s}: {c['clips']} clips, voices={c['voices']}, sentences={c['sentence_count']}")
    print(f"wrote {out} (seed={SEED})")


if __name__ == "__main__":
    main()
