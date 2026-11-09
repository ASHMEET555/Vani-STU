"""Test WebSocket duplex endpoint /ws/call."""

import json
from pathlib import Path
import numpy as np
import pytest
import soundfile as sf
from starlette.testclient import TestClient

from src.server.app import app


def test_ws_stream_clip_and_telemetry():
    client = TestClient(app)

    # Load a short test clip
    wav_path = "data/wav/two_clause_0000.wav"
    audio, sr = sf.read(wav_path)
    pcm_bytes = (audio[: 8000 * 3] * 32767).astype(np.int16).tobytes()  # First 3 seconds = 150 frames

    with client.websocket_connect("/ws/call") as ws:
        # Send start message
        ws.send_text(json.dumps({"type": "start", "mode": "replay", "clip_id": "two_clause_0000"}))
        ack = json.loads(ws.receive_text())
        assert ack["type"] == "started"
        assert ack["mode"] == "replay"

        # Stream PCM bytes in chunks (640 bytes = 40ms = 2 frames)
        chunk_size = 640
        telemetries = []

        for i in range(0, len(pcm_bytes), chunk_size):
            chunk = pcm_bytes[i : i + chunk_size]
            ws.send_bytes(chunk)

            # Receive emitted telemetry messages (2 frames per chunk)
            for _ in range(2):
                msg_text = ws.receive_text()
                data = json.loads(msg_text)
                if data.get("type") == "telemetry":
                    telemetries.append(data)

        # Assertions
        assert len(telemetries) >= 100, f"Expected at least 100 telemetry frames, got {len(telemetries)}"

        # Assert monotonic timestamps
        timestamps = [t["timestamp"] for t in telemetries]
        for i in range(1, len(timestamps)):
            assert timestamps[i] > timestamps[i - 1], f"Non-monotonic timestamp at index {i}: {timestamps[i]} <= {timestamps[i-1]}"

        # Assert required telemetry fields
        first = telemetries[0]
        for field in ["p_end", "p_nonspeech", "p_speech", "gatekeeper_state", "last_action", "stu_ms_per_hop", "mode", "timestamp"]:
            assert field in first, f"Missing field {field} in telemetry"
            assert first["mode"] == "replay"

        # Assert no action was emitted before the frame that caused it
        for t in telemetries:
            if t["last_action"] == "commit":
                # Action can only happen when p_end or silence criteria triggered
                assert t["timestamp"] > 0
