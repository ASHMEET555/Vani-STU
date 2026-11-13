"""FastAPI application with /ws/call duplex endpoint for VaniSTU."""

import asyncio
import json
import logging
import os
from pathlib import Path
import time
from typing import Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from src.control.gatekeeper import GatekeeperStateMachine, Action
from src.control.pace import compute_tts_speed, words_per_second
from src.server.b0_simulator import B0Gatekeeper
from src.server.gnani_adapter import ReplaySTTAdapter, ReplayTTSAdapter
from src.server.llm_adapter import LLMAdapter
from src.server.stu_runner import STURunner, HOP_BYTES

logger = logging.getLogger("vanistu.server")

STATIC_DIR = Path(__file__).resolve().parents[2] / "static"
STATIC_DIR.mkdir(parents=True, exist_ok=True)

SCENARIOS_DIR = Path(__file__).resolve().parents[2] / "demo" / "scenarios"

app = FastAPI(title="VaniSTU Duplex Server")


@app.middleware("http")
async def add_no_cache_header(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/api/scenarios/{name}")
def get_scenario(name: str):
    wav_path = SCENARIOS_DIR / f"{name}.wav"
    if wav_path.exists():
        return FileResponse(wav_path, media_type="audio/wav")
    return {"error": "Scenario not found"}, 404


@app.get("/")
async def root():
    index_file = STATIC_DIR / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return {"message": "VaniSTU Server running. Connect to /ws/call"}


class CallSession:
    """Handles a single duplex WebSocket call session."""

    def __init__(self, mode: str = "replay", clip_id: Optional[str] = None):
        self.mode = mode
        self.clip_id = clip_id or "default"
        self.stu_runner = STURunner(clip_id=self.clip_id)
        self.gatekeeper = GatekeeperStateMachine()
        self.b0_gatekeeper = B0Gatekeeper()
        self.llm_adapter = LLMAdapter(live=(mode == "live"))
        self.stt_adapter = ReplaySTTAdapter()
        self.tts_adapter = ReplayTTSAdapter()

        self.current_time_ms = 0.0
        self.last_telemetry_time = 0.0
        self.accumulated_pcm = bytearray()
        self.transcript_text = ""
        self.last_action_name = "none"
        self.b0_last_action = "none"
        self.current_speed = 1.0
        self.consumed_stt_events = set()

        # In horn_during_agent scenario, agent is speaking at start
        if self.clip_id == "horn_during_agent":
            self.gatekeeper.handle_agent_audio_started()
            self.b0_gatekeeper.set_agent_speaking(True)
            self.transcript_text = "Agent: Aapka account verify ho gaya hai, kripya do minute line par bane rahein."

        # Load cached transcript events if in replay mode
        self.stt_events = []
        if self.mode == "replay":
            try:
                self.stt_events = self.stt_adapter.get_events(self.clip_id)
            except Exception:
                self.stt_events = []

    def process_pcm(self, pcm_data: bytes) -> tuple[list[dict], list[bytes]]:
        """
        Process a chunk of 8kHz 16-bit PCM bytes.
        Returns (list_of_telemetry_dicts, list_of_agent_audio_bytes).
        """
        telemetries = []
        agent_audios = []

        frame_results = self.stu_runner.feed_pcm(pcm_data)
        for probs, stu_ms, frame_rms in frame_results:
            self.current_time_ms += 20.0  # Each frame is 20ms

            # Classes: 0: SPEECH, 1: NON_SPEECH, 2: THINKING_PAUSE, 3: END_OF_TURN
            p_speech = float(probs[0])
            p_nonspeech = float(probs[1])
            p_pause = float(probs[2])
            p_end = float(probs[3])

            frame_actions = []

            # Check STT events sequentially based on timestamp in replay mode
            matched_text = None
            if self.stt_events:
                for idx, ev in enumerate(self.stt_events):
                    if idx not in self.consumed_stt_events:
                        ev_time = ev.get("time_ms", 0.0)
                        if self.current_time_ms >= ev_time:
                            self.consumed_stt_events.add(idx)
                            ev_text = ev.get("text", "")
                            if ev_text:
                                matched_text = ev_text
                                self.transcript_text = ev_text
                                is_final = ev.get("is_final", False)
                                gk_trans_actions = self.gatekeeper.handle_transcript(ev_text, is_final=is_final)
                                for act in gk_trans_actions:
                                    frame_actions.append(act.type)
                                    self._execute_action(act, agent_audios)

            # Update timer on gatekeeper
            timer_actions = self.gatekeeper.handle_timer_tick(self.current_time_ms)
            for act in timer_actions:
                frame_actions.append(act.type)
                self._execute_action(act, agent_audios)

            # STU probabilities event to gatekeeper
            gk_actions = self.gatekeeper.handle_stu_probs(p_end, p_nonspeech, p_speech, frame_rms=frame_rms)
            for act in gk_actions:
                frame_actions.append(act.type)
                self._execute_action(act, agent_audios)

            # Prioritize significant action if any
            if frame_actions:
                priority_order = ["fire_llm", "hold", "interrupt_tts", "allow_barge_in", "block_barge_in", "commit"]
                chosen = frame_actions[-1]
                for p in priority_order:
                    if p in frame_actions:
                        chosen = p
                        break
                self.last_action_name = chosen
            else:
                self.last_action_name = "none"

            # Update B0 Baseline simulator
            is_speech_frame = (p_speech > 0.5)
            # Energy VAD spike detection for baseline (horn / acoustic transient)
            energy_spike = (frame_rms > 0.025)
            b0_acts = self.b0_gatekeeper.handle_frame(
                is_speech_frame,
                energy_spike=energy_spike,
                transcript=matched_text or self.transcript_text,
            )
            if b0_acts:
                self.b0_last_action = b0_acts[-1].type
            else:
                self.b0_last_action = "none"

            # Telemetry record (at each 20ms frame = 50 Hz, well above >=10 Hz requirement)
            telem = {
                "type": "telemetry",
                "timestamp": round(self.current_time_ms, 1),
                "p_speech": round(p_speech, 4),
                "p_nonspeech": round(p_nonspeech, 4),
                "p_pause": round(p_pause, 4),
                "p_end": round(p_end, 4),
                "gatekeeper_state": self.gatekeeper.state.value,
                "last_action": self.last_action_name,
                "actions": frame_actions,
                "stu_ms_per_hop": round(stu_ms, 2),
                "mode": self.mode,
                "speed": self.current_speed,
                "transcript": self.transcript_text,
                "b0_state": self.b0_gatekeeper.state,
                "b0_last_action": self.b0_last_action,
            }
            telemetries.append(telem)

        return telemetries, agent_audios

    def _execute_action(self, action: Action, agent_audios: list[bytes]):
        self.last_action_name = action.type
        if action.type == "fire_llm" and action.text:
            # Caller pace calculation & speed adaptation
            wps = words_per_second(action.text, self.current_time_ms)
            self.current_speed = compute_tts_speed(wps)

            # Generate constrained LLM response
            reply, llm_mode = self.llm_adapter.generate_reply(action.text)

            # Generate TTS audio
            try:
                audio = self.tts_adapter.get_audio(reply, speed=self.current_speed)
                agent_audios.append(audio)
                self.gatekeeper.handle_agent_audio_started()
            except Exception as e:
                logger.warning("TTS generation skipped: %s", e)

        elif action.type == "interrupt_tts":
            # Interrupt agent audio
            agent_audios.clear()
            self.gatekeeper.handle_agent_audio_ended()


@app.websocket("/ws/call")
async def websocket_call(websocket: WebSocket):
    await websocket.accept()
    mode = "replay"
    session: Optional[CallSession] = None

    try:
        while True:
            message = await websocket.receive()
            if message.get("type") == "websocket.disconnect":
                break
            if "bytes" in message and message["bytes"]:
                pcm_bytes = message["bytes"]
                if session is None:
                    session = CallSession(mode=mode)

                telemetries, agent_audios = session.process_pcm(pcm_bytes)

                # Send telemetry frames
                for telem in telemetries:
                    await websocket.send_text(json.dumps(telem))

                # Send agent audio binary frames
                for audio_bytes in agent_audios:
                    await websocket.send_bytes(audio_bytes)

            elif "text" in message and message["text"]:
                data = json.loads(message["text"])
                msg_type = data.get("type")
                if msg_type == "start":
                    mode = data.get("mode", "replay")
                    clip_id = data.get("clip_id", "default")
                    session = CallSession(mode=mode, clip_id=clip_id)
                    await websocket.send_text(json.dumps({
                        "type": "started",
                        "mode": mode,
                        "clip_id": clip_id,
                        "status": "ready"
                    }))
                elif msg_type in ("stop", "reset"):
                    clip_id = data.get("clip_id", "pause_1p1s")
                    session = CallSession(mode=mode, clip_id=clip_id)
                    await websocket.send_text(json.dumps({
                        "type": "reset_ack",
                        "status": "ready",
                        "clip_id": clip_id,
                    }))
                elif msg_type == "finish":
                    await websocket.send_text(json.dumps({
                        "type": "finished",
                        "status": "complete",
                    }))
                elif msg_type == "transcript":
                    if session:
                        text = data.get("text", "")
                        is_final = data.get("is_final", False)
                        acts = session.gatekeeper.handle_transcript(text, is_final=is_final)
                        agent_audios = []
                        for act in acts:
                            session._execute_action(act, agent_audios)
                        for audio_bytes in agent_audios:
                            await websocket.send_bytes(audio_bytes)

    except WebSocketDisconnect:
        logger.info("WebSocket disconnected")
    except Exception as e:
        logger.debug("WebSocket session closed: %s", e)
