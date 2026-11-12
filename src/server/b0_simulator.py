"""Baseline B0 gatekeeper simulation (SPEC Section 11).

Prisma default 500ms silence threshold, no STU, no text rules, no merge window.
"""

from typing import List, Optional
from src.control.gatekeeper import Action


class B0Gatekeeper:
    """Simulates Baseline B0 (SPEC Section 11):
    - In listening: commits after 500ms of silence.
    - In agent_speaking: energy VAD falsely triggers barge-in on acoustic noise transients.
    """

    def __init__(self, silence_threshold_ms: float = 500.0, hop_ms: float = 20.0):
        self.silence_threshold_frames = int(silence_threshold_ms / hop_ms)  # 25 frames
        self.consecutive_silence_frames = 0
        self.current_text = ""
        self.state = "LISTENING"
        self.last_action = "none"
        self.speech_started = False

    def set_agent_speaking(self, speaking: bool = True):
        self.state = "AGENT_SPEAKING" if speaking else "LISTENING"
        self.last_action = "none"

    def handle_frame(
        self,
        is_speech: bool,
        energy_spike: bool = False,
        transcript: Optional[str] = None,
    ) -> List[Action]:
        actions: List[Action] = []
        if transcript:
            self.current_text = transcript.strip()

        # If agent is speaking, energy VAD triggers false barge-in on loud noise transients
        if self.state == "AGENT_SPEAKING":
            if energy_spike:
                self.state = "INTERRUPTED"
                self.last_action = "false_barge_in"
                actions.append(Action("interrupt_tts"))
                actions.append(Action("false_barge_in"))
            return actions

        if self.state == "INTERRUPTED":
            return actions

        if is_speech:
            self.speech_started = True
            self.consecutive_silence_frames = 0
            self.state = "LISTENING"
        else:
            # Silence is only counted after caller speech has begun
            if self.speech_started:
                self.consecutive_silence_frames += 1

        if self.state == "LISTENING" and self.consecutive_silence_frames >= self.silence_threshold_frames:
            # 500 ms silence reached -> fire immediately!
            self.consecutive_silence_frames = 0
            self.state = "COMMITTED"
            actions.append(Action("commit"))
            if self.current_text:
                actions.append(Action("fire_llm", text=self.current_text))
                self.current_text = ""
            self.last_action = "commit"

        return actions

    def reset(self):
        self.consecutive_silence_frames = 0
        self.current_text = ""
        self.state = "LISTENING"
        self.last_action = "none"
        self.speech_started = False
