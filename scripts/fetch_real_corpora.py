"""Stream and ingest 500 varied sentences from Hinglish-Everyday-Conversations-1M
and 50 real audio clips from MUCS-Hinglish into data/ for training and evaluation.

Uses Hugging Face streaming mode to avoid downloading large multi-gigabyte archives.
"""

import io
import json
import logging
from pathlib import Path
import random
import re
import sys

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import datasets
from datasets import load_dataset
import librosa
import numpy as np
import soundfile as sf
from src.audio.telephony import simulate_telephony

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def stream_hinglish_everyday_sentences(
    target_count: int = 500,
    output_path: Path = Path("data/sentences_everyday_500.jsonl"),
) -> list[dict]:
    """
    Stream diverse, multi-clause conversational Hinglish sentences from
    Abhishekcr448/Hinglish-Everyday-Conversations-1M.
    Filters for length, variety, questions, and natural connectives.
    """
    logger.info("Connecting to Hugging Face: Abhishekcr448/Hinglish-Everyday-Conversations-1M (streaming)...")
    ds = load_dataset("Abhishekcr448/Hinglish-Everyday-Conversations-1M", split="train", streaming=True)

    connectives = ["aur", "ki", "toh", "to", "lekin", "matlab", "woh", "wo", "par", "kyunki", "isliye", "warna", "yaar", "bhai"]
    seen_hashes = set()
    collected = []

    # Stream through and select varied sentences
    for idx, row in enumerate(ds):
        candidates = [row.get("input", ""), row.get("output", "")]
        for text in candidates:
            text = text.strip()
            # Clean punctuation and check length (6 to 25 words)
            words = text.split()
            if len(words) < 6 or len(words) > 25:
                continue

            # Check uniqueness
            simplified = re.sub(r"[^\w\s]", "", text.lower())
            if simplified in seen_hashes:
                continue
            seen_hashes.add(simplified)

            # Check if it has a natural connective or question
            has_conn = any(c in words for c in connectives)
            is_q = text.endswith("?")

            # Two-clause splitting if connective exists
            clause_a, clause_b = "", ""
            if has_conn:
                for c in connectives:
                    if f" {c} " in f" {text} ":
                        parts = text.split(f" {c} ", 1)
                        if len(parts) == 2 and len(parts[0].split()) >= 3 and len(parts[1].split()) >= 2:
                            clause_a = f"{parts[0].strip()} {c}"
                            clause_b = parts[1].strip()
                            break

            entry = {
                "id": f"everyday_{len(collected):04d}",
                "text": text,
                "is_question": is_q,
                "has_connective": bool(clause_a),
                "clause_a": clause_a if clause_a else None,
                "clause_b": clause_b if clause_b else None,
                "source": "Abhishekcr448/Hinglish-Everyday-Conversations-1M",
            }
            collected.append(entry)

            if len(collected) >= target_count:
                break

        if len(collected) >= target_count:
            break

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        for item in collected:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

    logger.info("Successfully ingested %d varied sentences -> %s", len(collected), output_path)
    return collected


def stream_mucs_audio_clips(
    target_count: int = 50,
    output_dir: Path = Path("data/real_mucs"),
) -> list[dict]:
    """
    Stream 50 real human code-switched audio clips from dianavdavidson/MUCS-Hinglish.
    Converts to 8 kHz mono, applies telephony simulation, and creates labels.csv.
    """
    logger.info("Connecting to Hugging Face: dianavdavidson/MUCS-Hinglish (streaming)...")
    ds = load_dataset("dianavdavidson/MUCS-Hinglish", split="train", streaming=True)
    ds = ds.cast_column("audio", datasets.Audio(decode=False))

    wav_dir = output_dir / "wav"
    wav_dir.mkdir(parents=True, exist_ok=True)
    manifest = []
    labels_csv_rows = ["clip_id,duration_s,transcription,source"]

    for idx, row in enumerate(ds):
        try:
            audio_info = row.get("audio", {})
            audio_bytes = audio_info.get("bytes")
            if not audio_bytes:
                continue

            # Decode with soundfile
            audio_data, orig_sr = sf.read(io.BytesIO(audio_bytes))
            if audio_data.ndim > 1:
                audio_data = audio_data.mean(axis=1)

            duration = len(audio_data) / orig_sr
            # Filter for clips between 2.0s and 10.0s
            if duration < 2.0 or duration > 10.0:
                continue

            # Resample to 8000 Hz telephony standard
            if orig_sr != 8000:
                audio_8k = librosa.resample(audio_data.astype(np.float32), orig_sr=orig_sr, target_sr=8000)
            else:
                audio_8k = audio_data.astype(np.float32)

            # Apply standard 300-3400 Hz telephony simulation
            audio_telephony = simulate_telephony(audio_8k, orig_sr=8000, target_sr=8000)

            clip_id = f"mucs_{len(manifest):04d}"
            wav_path = wav_dir / f"{clip_id}.wav"

            # Save 16-bit PCM WAV
            pcm_16 = (np.clip(audio_telephony, -1.0, 1.0) * 32767).astype(np.int16)
            sf.write(wav_path, pcm_16, 8000, subtype="PCM_16")

            transcript = row.get("transcript", "") or row.get("transcription", "")
            transcript_clean = transcript.replace(",", " ").replace('"', "")

            entry = {
                "clip_id": clip_id,
                "duration_s": round(len(audio_telephony) / 8000.0, 3),
                "transcription": transcript_clean,
                "wav_path": str(wav_path.as_posix()),
                "source": "dianavdavidson/MUCS-Hinglish",
            }
            manifest.append(entry)
            labels_csv_rows.append(f"{clip_id},{entry['duration_s']},\"{transcript_clean}\",MUCS-Hinglish")

            if len(manifest) >= target_count:
                break

        except Exception as e:
            logger.warning("Skipping clip due to error: %s", e)
            continue

    # Write labels CSV
    labels_csv_path = output_dir / "labels.csv"
    labels_csv_path.write_text("\n".join(labels_csv_rows), encoding="utf-8")

    manifest_json_path = output_dir / "manifest.json"
    manifest_json_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    logger.info("Successfully streamed and processed %d real audio clips -> %s", len(manifest), output_dir)
    return manifest


def main():
    print("=" * 60)
    print("VaniSTU: Streaming 500 Hinglish Everyday Sentences + 50 Real MUCS Clips")
    print("=" * 60)

    # 1. Stream 500 varied sentences from Hinglish-Everyday-Conversations-1M
    sentences = stream_hinglish_everyday_sentences(target_count=500)
    print(f"Collected {len(sentences)} sentences:")
    n_conn = sum(1 for s in sentences if s["has_connective"])
    n_q = sum(1 for s in sentences if s["is_question"])
    print(f"  - Compound sentences with thinking connectives: {n_conn}")
    print(f"  - Questions: {n_q}")

    # 2. Stream 50 real audio clips from MUCS-Hinglish
    clips = stream_mucs_audio_clips(target_count=50)
    print(f"Processed {len(clips)} real code-switched audio clips at 8 kHz telephony standard in data/real_mucs/")


if __name__ == "__main__":
    main()
