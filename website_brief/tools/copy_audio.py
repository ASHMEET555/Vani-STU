"""Copy scenario WAV files to website_brief/04_audio/ and generate manifest.json."""

import json
from pathlib import Path
import shutil
import soundfile as sf
import subprocess

def main():
    root = Path(__file__).resolve().parents[2]
    audio_dst = root / "website_brief" / "04_audio"
    audio_dst.mkdir(parents=True, exist_ok=True)

    # Check ffmpeg availability
    ffmpeg_available = False
    try:
        res = subprocess.run(["ffmpeg", "-version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        ffmpeg_available = (res.returncode == 0)
    except Exception:
        ffmpeg_available = False

    scenarios = [
        {
            "id": "pause_1p1s",
            "src": root / "demo" / "scenarios" / "pause_1p1s.wav",
            "source_clip": "data/wav/two_clause_0062.wav (validation split)",
            "description": "1.10 s thinking pause after clause A ending with connective 'to'"
        },
        {
            "id": "fast_caller",
            "src": root / "demo" / "scenarios" / "fast_caller.wav",
            "source_clip": "data/wav/two_clause_0009.wav (validation split)",
            "description": "Caller speaking at fast tempo (~2.98 words/sec)"
        },
        {
            "id": "horn_during_agent",
            "src": root / "demo" / "scenarios" / "horn_during_agent.wav",
            "source_clip": "ESC-50 car horn (1-17124-A-43.wav, target 43) overlaid on synthetic telephony channel",
            "description": "Acoustic noise transient during agent turn"
        }
    ]

    manifest = {
        "ffmpeg_installed": ffmpeg_available,
        "mp3_conversion_status": "converted_64kbps" if ffmpeg_available else "skipped (ffmpeg not installed on system)",
        "files": []
    }

    for sc in scenarios:
        dst_wav = audio_dst / f"{sc['id']}.wav"
        shutil.copy2(sc["src"], dst_wav)

        info = sf.info(dst_wav)
        entry = {
            "scenario_id": sc["id"],
            "filename": dst_wav.name,
            "duration_sec": info.duration,
            "sample_rate_hz": info.samplerate,
            "channels": info.channels,
            "format": info.format,
            "subtype": info.subtype,
            "size_bytes": dst_wav.stat().st_size,
            "source": sc["source_clip"],
            "description": sc["description"]
        }

        if ffmpeg_available:
            dst_mp3 = audio_dst / f"{sc['id']}.mp3"
            cmd = ["ffmpeg", "-y", "-i", str(dst_wav), "-b:a", "64k", str(dst_mp3)]
            subprocess.run(cmd, check=True)
            entry["mp3_filename"] = dst_mp3.name
            entry["mp3_size_bytes"] = dst_mp3.stat().st_size

        manifest["files"].append(entry)

    with open(audio_dst / "manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    print(f"Audio files copied. Manifest written to {audio_dst / 'manifest.json'}")
    print(f"FFmpeg available: {ffmpeg_available}")

if __name__ == "__main__":
    main()
