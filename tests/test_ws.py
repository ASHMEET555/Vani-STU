"""Test WebSocket duplex endpoint and CallSession streaming protocol."""

import json
from pathlib import Path
import numpy as np
import pytest
import soundfile as sf

from src.server.app import app, CallSession, get_scenario


def test_scenario_audio_endpoint():
    for name in ["pause_1p1s", "fast_caller", "horn_during_agent", "mucs_real_human", "delhi_bazaar_noise"]:
        resp = get_scenario(name)
        assert resp.media_type == "audio/wav"
        assert Path(resp.path).exists()
        assert Path(resp.path).stat().st_size > 1000


def test_call_session_streaming_and_telemetry():
    # Load 1 second of pause_1p1s
    wav_path = "demo/scenarios/pause_1p1s.wav"
    audio, sr = sf.read(wav_path)
    pcm_bytes = (audio[: 8000] * 32767).astype(np.int16).tobytes()

    session = CallSession(mode="replay", clip_id="pause_1p1s")
    chunk_size = 640  # 40 ms = 2 frames
    telemetries = []

    for i in range(0, 640 * 5, chunk_size):
        chunk = pcm_bytes[i : i + chunk_size]
        tels, _ = session.process_pcm(chunk)
        telemetries.extend(tels)

    # 5 chunks * 2 frames = 10 telemetry frames
    assert len(telemetries) == 10

    # Monotonic timestamps
    timestamps = [t["timestamp"] for t in telemetries]
    for i in range(1, len(timestamps)):
        assert timestamps[i] > timestamps[i - 1], f"Non-monotonic timestamp at index {i}: {timestamps[i]} <= {timestamps[i-1]}"

    # Required telemetry fields
    first = telemetries[0]
    for field in ["p_end", "p_nonspeech", "p_speech", "p_pause", "gatekeeper_state", "last_action", "stu_ms_per_hop", "mode", "timestamp"]:
        assert field in first, f"Missing field {field} in telemetry"
    assert first["mode"] == "replay"


def test_ws_endpoint_registered():
    routes = [route.path for route in app.routes]
    assert "/ws/call" in routes
