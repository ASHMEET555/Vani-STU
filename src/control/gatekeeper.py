"""Duplex gatekeeper state machine for VaniSTU (SPEC Section 10).

Pure class with no I/O. Decides turn-taking, thinking-pause holds, segment merging,
and acoustic barge-in gating.
"""

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import List, Optional
import yaml

from src.control.text_rules import ends_mid_thought, is_question

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[2] / "configs" / "final.yaml"


class GatekeeperState(str, Enum):
    LISTENING = "LISTENING"
    COMMIT_SENT = "COMMIT_SENT"
    HOLD = "HOLD"
    AGENT_SPEAKING = "AGENT_SPEAKING"


@dataclass
class Action:
    type: str  # 'commit', 'fire_llm', 'interrupt_tts', 'hold', 'allow_barge_in', 'block_barge_in'
    text: Optional[str] = None

    def __repr__(self):
        if self.text:
            return f"Action({self.type}, text={self.text!r})"
        return f"Action({self.type})"

    def __eq__(self, other):
        if isinstance(other, str):
            return self.type == other
        if isinstance(other, Action):
            return self.type == other.type and self.text == other.text
        return False


class GatekeeperStateMachine:
    """
    Pure state machine implementing SPEC Section 10 duplex turn-taking.
    """

    def __init__(
        self,
        config_path: Optional[str | Path] = None,
        tau: Optional[float] = None,
        n_consecutive: Optional[int] = None,
        barge_in_threshold: Optional[float] = None,
        barge_in_window_ms: Optional[int] = None,
        merge_window_sec: Optional[float] = None,
    ):
        # Load thresholds from configs/final.yaml
        cfg_path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
        cfg = {}
        if cfg_path.exists():
            with open(cfg_path, "r", encoding="utf-8") as f:
                raw_cfg = yaml.safe_load(f) or {}
                cfg = raw_cfg.get("gatekeeper", {})

        self.tau = float(tau if tau is not None else cfg.get("prob_end_threshold", 0.6))
        self.n_consecutive = int(n_consecutive if n_consecutive is not None else cfg.get("consecutive_end_frames", 2))
        self.barge_in_threshold = float(
            barge_in_threshold if barge_in_threshold is not None else cfg.get("speech_barge_in_threshold", 0.6)
        )
        self.barge_in_window_ms = int(
            barge_in_window_ms if barge_in_window_ms is not None else cfg.get("barge_in_window_ms", 200)
        )
        self.merge_window_sec = float(
            merge_window_sec if merge_window_sec is not None else cfg.get("merge_window_sec", 2.0)
        )
        self.merge_window_ms = self.merge_window_sec * 1000.0

        # State machine variables
        self.state: GatekeeperState = GatekeeperState.LISTENING
        self.consecutive_end_frames: int = 0
        self.current_text: str = ""
        self.buffered_text: str = ""
        self.hold_start_ms: Optional[float] = None
        self.current_time_ms: float = 0.0
        self.speech_prob_history: List[float] = []
        self.interrupted_in_turn: bool = False
        self.speech_started: bool = False

    def handle_stu_probs(
        self,
        p_end: float,
        p_nonspeech: float,
        p_speech: float,
        frame_rms: Optional[float] = None,
    ) -> List[Action]:
        actions: List[Action] = []

        if p_speech > 0.35:
            self.speech_started = True

        if self.state == GatekeeperState.AGENT_SPEAKING:
            # Track speech probability history (assuming 20ms frame hop)
            max_frames = max(1, int(self.barge_in_window_ms / 20))
            self.speech_prob_history.append(p_speech)
            if len(self.speech_prob_history) > max_frames:
                self.speech_prob_history.pop(0)

            mean_speech = sum(self.speech_prob_history) / len(self.speech_prob_history)

            if mean_speech > self.barge_in_threshold and not self.interrupted_in_turn:
                self.interrupted_in_turn = True
                actions.append(Action("allow_barge_in"))
                actions.append(Action("interrupt_tts"))
                self.state = GatekeeperState.LISTENING
            else:
                # High energy acoustic noise transient -> block false barge-in
                is_noise_transient = (p_nonspeech > 0.4) if frame_rms is None else (frame_rms > 0.025 and p_nonspeech > 0.4)
                if is_noise_transient:
                    actions.append(Action("block_barge_in"))

            return actions

        # When in LISTENING or HOLD
        # End-of-turn is evaluated only after caller speech has started
        can_evaluate_end = self.speech_started or bool(self.current_text) or bool(self.buffered_text)
        if can_evaluate_end and p_end >= self.tau:
            self.consecutive_end_frames += 1
        else:
            self.consecutive_end_frames = 0

        if self.state == GatekeeperState.LISTENING:
            if self.consecutive_end_frames >= self.n_consecutive:
                self.consecutive_end_frames = 0
                self.state = GatekeeperState.COMMIT_SENT
                actions.append(Action("commit"))
                # If transcript is already present, verify completeness
                if self.current_text:
                    actions.extend(self._process_commit_text(self.current_text))

        return actions

    def handle_transcript(self, text: str, is_final: bool = False) -> List[Action]:
        actions: List[Action] = []
        clean_text = text.strip()
        if not clean_text:
            return actions

        self.current_text = clean_text
        self.speech_started = True

        # If question-final transcript arrives, we can commit and fire immediately
        if is_question(clean_text) and is_final:
            full_text = self._combine_text(clean_text)
            actions.append(Action("commit"))
            actions.append(Action("fire_llm", text=full_text))
            self.state = GatekeeperState.LISTENING
            self.buffered_text = ""
            self.current_text = ""
            self.hold_start_ms = None
            self.speech_started = False
            return actions

        if self.state == GatekeeperState.COMMIT_SENT:
            actions.extend(self._process_commit_text(clean_text))

        return actions

    def _process_commit_text(self, text: str) -> List[Action]:
        actions: List[Action] = []
        full_text = self._combine_text(text)

        if ends_mid_thought(full_text):
            # Incomplete thought ending in connective or filler -> HOLD
            self.state = GatekeeperState.HOLD
            self.hold_start_ms = self.current_time_ms
            self.buffered_text = full_text
            self.current_text = ""
            actions.append(Action("hold"))
        else:
            # Complete sentence -> FIRE LLM
            actions.append(Action("fire_llm", text=full_text))
            self.state = GatekeeperState.LISTENING
            self.buffered_text = ""
            self.current_text = ""
            self.hold_start_ms = None
            self.speech_started = False

        return actions

    def _combine_text(self, new_text: str) -> str:
        if self.buffered_text and new_text:
            if self.buffered_text.rstrip().endswith(new_text.strip()):
                return self.buffered_text.strip()
            return f"{self.buffered_text.strip()} {new_text.strip()}".strip()
        return (new_text or self.buffered_text).strip()

    def handle_speech_start(self) -> List[Action]:
        actions: List[Action] = []
        if self.state == GatekeeperState.HOLD:
            # User resumed speaking within merge window!
            self.state = GatekeeperState.LISTENING
            self.hold_start_ms = None
            self.consecutive_end_frames = 0
        return actions

    def handle_agent_audio_started(self) -> List[Action]:
        self.state = GatekeeperState.AGENT_SPEAKING
        self.speech_prob_history.clear()
        self.interrupted_in_turn = False
        return []

    def handle_agent_audio_ended(self) -> List[Action]:
        if self.state == GatekeeperState.AGENT_SPEAKING:
            self.state = GatekeeperState.LISTENING
        self.speech_prob_history.clear()
        self.interrupted_in_turn = False
        return []

    def handle_timer_tick(self, now_ms: float) -> List[Action]:
        self.current_time_ms = now_ms
        actions: List[Action] = []

        if self.state == GatekeeperState.HOLD and self.hold_start_ms is not None:
            elapsed = now_ms - self.hold_start_ms
            if elapsed >= self.merge_window_ms:
                # Merge window timed out -> fire the accumulated text
                fired_text = self.buffered_text.strip()
                if fired_text:
                    actions.append(Action("fire_llm", text=fired_text))
                self.state = GatekeeperState.LISTENING
                self.buffered_text = ""
                self.current_text = ""
                self.hold_start_ms = None

        return actions
