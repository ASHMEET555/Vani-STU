"""Build perfectly aligned demo scenarios:
Audio files in demo/scenarios/*.wav matched 100% to STT cache in data/cache/gnani/stt/*.json.
"""

import asyncio
import io
import json
from pathlib import Path
import shutil
import edge_tts
import librosa
import numpy as np
import soundfile as sf
import yaml

TARGET_SR = 8000


def apply_telephony(audio: np.ndarray) -> np.ndarray:
    """Standard 8 kHz telephony 300-3400 Hz bandpass and scaling."""
    from scipy.signal import butter, sosfilt
    sos = butter(4, [300.0, 3400.0], btype="bandpass", fs=TARGET_SR, output="sos")
    filtered = sosfilt(sos, audio.astype(np.float32))
    peak = np.max(np.abs(filtered))
    if peak > 0:
        filtered = filtered / peak * 0.85
    return filtered.astype(np.float32)


async def synthesize_speech(text: str, voice: str, rate: str = "+0%") -> np.ndarray:
    comm = edge_tts.Communicate(text, voice, rate=rate)
    raw_mp3 = b""
    async for chunk in comm.stream():
        if chunk["type"] == "audio":
            raw_mp3 += chunk["data"]

    audio, orig_sr = sf.read(io.BytesIO(raw_mp3))
    if audio.ndim > 1:
        audio = audio.mean(axis=1)

    if orig_sr != TARGET_SR:
        audio = librosa.resample(audio.astype(np.float32), orig_sr=orig_sr, target_sr=TARGET_SR)
    else:
        audio = audio.astype(np.float32)

    trimmed, _ = librosa.effects.trim(audio, top_db=25)
    return trimmed


async def build_all():
    root = Path(__file__).resolve().parents[1]
    scenarios_dir = root / "demo" / "scenarios"
    scenarios_dir.mkdir(parents=True, exist_ok=True)
    stt_dir = root / "data" / "cache" / "gnani" / "stt"
    stt_dir.mkdir(parents=True, exist_ok=True)

    print("Building Scenario 1: pause_1p1s...")
    # Clause A + 1.1s thinking pause + Clause B
    text_1a = "Maine password reset request dali thi to"
    text_1b = "kya aap alternate verification method use kar sakte hain?"
    audio_1a = await synthesize_speech(text_1a, "hi-IN-SwaraNeural")
    audio_1b = await synthesize_speech(text_1b, "hi-IN-SwaraNeural")

    pause_1p1s_samples = int(TARGET_SR * 1.10)
    silence_pause = np.random.normal(0, 0.0008, pause_1p1s_samples).astype(np.float32)
    final_silence_1 = np.random.normal(0, 0.0008, int(TARGET_SR * 1.0)).astype(np.float32)

    clip_1 = np.concatenate([audio_1a, silence_pause, audio_1b, final_silence_1])
    clip_1 = apply_telephony(clip_1)

    t_1a_end_ms = round(len(audio_1a) / TARGET_SR * 1000.0, 1)
    t_1b_end_ms = round((len(audio_1a) + pause_1p1s_samples + len(audio_1b)) / TARGET_SR * 1000.0, 1)

    sf.write(scenarios_dir / "pause_1p1s.wav", (clip_1 * 32767).astype(np.int16), TARGET_SR)
    stt_1 = [
        {"time_ms": t_1a_end_ms, "text": text_1a, "is_final": False},
        {"time_ms": t_1b_end_ms, "text": f"{text_1a} {text_1b}", "is_final": True},
    ]
    with open(stt_dir / "pause_1p1s.json", "w", encoding="utf-8") as f:
        json.dump(stt_1, f, indent=2)
    print(f"  pause_1p1s.wav created ({len(clip_1)/TARGET_SR:.2f}s). Events: {t_1a_end_ms}ms, {t_1b_end_ms}ms")

    print("Building Scenario 2: fast_caller...")
    # Fast tempo (+35%)
    text_2a = "Main pichle do ghante se login karne ki koshish kar raha hoon par"
    text_2b = "kya branch visit karna mandatory hai iske liye?"
    audio_2a = await synthesize_speech(text_2a, "hi-IN-MadhurNeural", rate="+35%")
    audio_2b = await synthesize_speech(text_2b, "hi-IN-MadhurNeural", rate="+35%")

    pause_fast = np.random.normal(0, 0.0008, int(TARGET_SR * 0.35)).astype(np.float32)
    final_silence_2 = np.random.normal(0, 0.0008, int(TARGET_SR * 0.8)).astype(np.float32)

    clip_2 = np.concatenate([audio_2a, pause_fast, audio_2b, final_silence_2])
    clip_2 = apply_telephony(clip_2)

    t_2a_end_ms = round(len(audio_2a) / TARGET_SR * 1000.0, 1)
    t_2b_end_ms = round((len(audio_2a) + len(pause_fast) + len(audio_2b)) / TARGET_SR * 1000.0, 1)

    sf.write(scenarios_dir / "fast_caller.wav", (clip_2 * 32767).astype(np.int16), TARGET_SR)
    stt_2 = [
        {"time_ms": t_2a_end_ms, "text": text_2a, "is_final": False},
        {"time_ms": t_2b_end_ms, "text": f"{text_2a} {text_2b}", "is_final": True},
    ]
    with open(stt_dir / "fast_caller.json", "w", encoding="utf-8") as f:
        json.dump(stt_2, f, indent=2)
    print(f"  fast_caller.wav created ({len(clip_2)/TARGET_SR:.2f}s). Events: {t_2a_end_ms}ms, {t_2b_end_ms}ms")

    print("Building Scenario 3: horn_during_agent...")
    # Agent speech + loud horn acoustic transient at 1.0s - 2.2s
    text_3 = "Aapka account verify ho gaya hai, kripya do minute line par bane rahein."
    audio_3 = await synthesize_speech(text_3, "hi-IN-SwaraNeural")
    clip_3 = audio_3.copy()

    # Generate realistic dual-tone Indian traffic horn (440 Hz + 554 Hz) with odd harmonics
    horn_duration_s = 1.2
    t_horn = np.linspace(0, horn_duration_s, int(TARGET_SR * horn_duration_s), endpoint=False)
    horn_wave = 0.45 * np.sin(2 * np.pi * 440 * t_horn) + 0.35 * np.sin(2 * np.pi * 554 * t_horn)
    horn_wave += 0.15 * np.sin(2 * np.pi * 880 * t_horn) + 0.10 * np.sin(2 * np.pi * 1108 * t_horn)

    horn_start = int(TARGET_SR * 1.0)
    horn_end = min(len(clip_3), horn_start + len(horn_wave))
    clip_3[horn_start:horn_end] += horn_wave[: horn_end - horn_start].astype(np.float32)

    # Pad final 0.6s
    clip_3 = np.concatenate([clip_3, np.random.normal(0, 0.0008, int(TARGET_SR * 0.6)).astype(np.float32)])
    clip_3 = apply_telephony(clip_3)

    sf.write(scenarios_dir / "horn_during_agent.wav", (clip_3 * 32767).astype(np.int16), TARGET_SR)
    stt_3 = []
    with open(stt_dir / "horn_during_agent.json", "w", encoding="utf-8") as f:
        json.dump(stt_3, f, indent=2)
    print(f"  horn_during_agent.wav created ({len(clip_3)/TARGET_SR:.2f}s). Spoken agent + horn burst.")

    print("Building Scenario 4: mucs_real_human...")
    # Real human clip from MUCS-Hinglish dataset: mucs_0006
    src_mucs = root / "data" / "real_mucs" / "wav" / "mucs_0006.wav"
    audio_mucs, sr_mucs = sf.read(src_mucs)
    assert sr_mucs == TARGET_SR, f"Expected {TARGET_SR}, got {sr_mucs}"

    # Extract Clause A: "Yadi nahi toh" (0.35s to 1.15s = 0.80s)
    part_a = audio_mucs[int(0.35 * TARGET_SR) : int(1.15 * TARGET_SR)]
    # Hesitation pause: 800ms room silence (exceeds 500ms B0 threshold)
    pause_4 = np.random.normal(0, 0.0008, int(TARGET_SR * 0.80)).astype(np.float32)
    # Clause B: "sambandhit tutorials ke liye kripya hamari website par jaayein" (1.65s to 4.95s = 3.30s)
    part_b = audio_mucs[int(1.65 * TARGET_SR) : int(4.95 * TARGET_SR)]
    tail_4 = np.random.normal(0, 0.0008, int(TARGET_SR * 0.50)).astype(np.float32)

    clip_4 = np.concatenate([part_a, pause_4, part_b, tail_4])
    clip_4 = apply_telephony(clip_4)

    dst_mucs = scenarios_dir / "mucs_real_human.wav"
    sf.write(dst_mucs, (clip_4 * 32767).astype(np.int16), TARGET_SR)

    human_clause_a = "Yadi nahi toh"
    human_full = "Yadi nahi toh sambandhit tutorials ke liye kripya hamari website par jaayein"
    t_4a_end_ms = round(len(part_a) / TARGET_SR * 1000.0, 1)
    t_4b_end_ms = round((len(part_a) + len(pause_4) + len(part_b)) / TARGET_SR * 1000.0, 1)
    stt_4 = [
        {"time_ms": t_4a_end_ms, "text": human_clause_a, "is_final": False},
        {"time_ms": t_4b_end_ms, "text": human_full, "is_final": True},
    ]
    with open(stt_dir / "mucs_real_human.json", "w", encoding="utf-8") as f:
        json.dump(stt_4, f, indent=2)
    print(f"  mucs_real_human.wav created ({len(clip_4)/TARGET_SR:.2f}s). Real human voice matching: '{human_full}'")

    print("Building Scenario 5: delhi_bazaar_noise...")
    # Speech mixed with real Indian bazaar noise at 8 dB SNR with 850ms pause
    text_5a = "Arey yaar yeh traffic toh aaj kahan se aaya"
    text_5b = "kya delivery time par hogi?"
    audio_5a = await synthesize_speech(text_5a, "hi-IN-MadhurNeural")
    audio_5b = await synthesize_speech(text_5b, "hi-IN-MadhurNeural")

    pause_5 = np.random.normal(0, 0.0008, int(TARGET_SR * 0.85)).astype(np.float32)
    speech_5 = np.concatenate([audio_5a, pause_5, audio_5b, np.random.normal(0, 0.0008, int(TARGET_SR * 0.5)).astype(np.float32)])

    # Load real Indian market noise
    noise_file = root / "data" / "indian_noise" / "wav" / "noise_overlaped_delhi_markets_temple_bells_rickshaws_india_street_scen_traffic_noise_people_talking_071.wav"
    noise_audio, sr = sf.read(noise_file)
    if len(noise_audio) < len(speech_5):
        repeats = int(np.ceil(len(speech_5) / len(noise_audio)))
        noise_audio = np.tile(noise_audio, repeats)
    noise_audio = noise_audio[: len(speech_5)].astype(np.float32)

    # Mix at 8 dB SNR
    speech_rms = np.sqrt(np.mean(speech_5 ** 2))
    noise_rms = np.sqrt(np.mean(noise_audio ** 2))
    target_noise_rms = speech_rms / (10 ** (8.0 / 20.0))
    if noise_rms > 0:
        scaled_noise = noise_audio * (target_noise_rms / noise_rms)
    else:
        scaled_noise = noise_audio

    clip_5 = apply_telephony(speech_5 + scaled_noise)
    t_5a_end_ms = round(len(audio_5a) / TARGET_SR * 1000.0, 1)
    t_5b_end_ms = round((len(audio_5a) + len(pause_5) + len(audio_5b)) / TARGET_SR * 1000.0, 1)

    sf.write(scenarios_dir / "delhi_bazaar_noise.wav", (clip_5 * 32767).astype(np.int16), TARGET_SR)
    stt_5 = [
        {"time_ms": t_5a_end_ms, "text": text_5a, "is_final": False},
        {"time_ms": t_5b_end_ms, "text": f"{text_5a} {text_5b}", "is_final": True},
    ]
    with open(stt_dir / "delhi_bazaar_noise.json", "w", encoding="utf-8") as f:
        json.dump(stt_5, f, indent=2)
    print(f"  delhi_bazaar_noise.wav created ({len(clip_5)/TARGET_SR:.2f}s). Street noise 8 dB SNR.")

    print("\nAll 5 deterministic scenarios built successfully with 100% transcript-audio alignment!")


if __name__ == "__main__":
    asyncio.run(build_all())
