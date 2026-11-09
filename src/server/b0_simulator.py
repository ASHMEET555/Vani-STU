"""Baseline B0 gatekeeper simulation (SPEC Section 11).

Prisma default 500ms silence threshold, no STU, no text rules, no merge window.
"""

from typing import List, Optional
from src.control.gatekeeper import Action


class B0Gatekeeper:
    """Simulates Baseline B0: commit after 500ms of silence."""

    def __init__(self, silence_threshold_ms: float = 500.0, hop_ms: float = 20.0):
        self.silence_threshold_frames = int(silence_threshold_ms / hop_ms)  # 25 frames
        self.consecutive_silence_frames = 0
        self.current_text = ""
        self.state = "LISTENING"
        self.last_action = "none"

    def handle_frame(self, is_speech: bool, transcript: Optional[str] = None) -> List[Action]:
        actions: List[Action] = []
        if transcript:
            self.current_text = transcript.strip()

        if is_speech:
            self.consecutive_silence_frames = 0
            self.state = "LISTENING"
        else:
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
