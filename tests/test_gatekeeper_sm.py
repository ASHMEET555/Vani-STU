"""Unit tests for duplex gatekeeper state machine (SPEC Section 10)."""

import pytest
from src.control.gatekeeper import Action, GatekeeperStateMachine, GatekeeperState


def test_no_action_when_no_events_arrive():
    sm = GatekeeperStateMachine()
    assert sm.state == GatekeeperState.LISTENING
    # No actions on timer tick if no pending holds
    actions = sm.handle_timer_tick(100.0)
    assert actions == []


def test_pause_then_resume_then_merge():
    """
    (a) Pause then resume then merge:
    Caller speaks clause 1 ending in connective ('aur').
    STU signals pause/end -> commit. Text verified as incomplete -> HOLD (no fire_llm yet).
    User resumes speaking within merge window -> speech_start.
    Caller finishes clause 2. STU signals end -> commit. Complete text -> one merged fire_llm.
    """
    sm = GatekeeperStateMachine()
    sm.handle_timer_tick(0.0)

    # Clause 1 transcript arrives
    sm.handle_transcript("mera order track karna hai aur", is_final=False)

    # STU fires p_end > 0.6 for 2 consecutive frames
    act1 = sm.handle_stu_probs(p_end=0.85, p_nonspeech=0.1, p_speech=0.05)
    assert act1 == []  # frame 1 (n=1)

    act2 = sm.handle_stu_probs(p_end=0.88, p_nonspeech=0.1, p_speech=0.02)
    # Consecutive threshold met: emits commit, then sees "aur" -> emits hold
    assert Action("commit") in act2
    assert Action("hold") in act2
    assert not any(a.type == "fire_llm" for a in act2)
    assert sm.state == GatekeeperState.HOLD

    # Caller pauses for 1100 ms (less than 2000 ms merge window)
    sm.handle_timer_tick(1100.0)
    assert sm.state == GatekeeperState.HOLD

    # Caller resumes speech
    act_resume = sm.handle_speech_start()
    assert act_resume == []
    assert sm.state == GatekeeperState.LISTENING

    # Clause 2 transcript arrives
    sm.handle_transcript("delivery date kab tak aayegi?", is_final=False)

    # Clause 2 end: 2 frames of p_end
    sm.handle_stu_probs(p_end=0.9, p_nonspeech=0.05, p_speech=0.05)
    final_actions = sm.handle_stu_probs(p_end=0.92, p_nonspeech=0.05, p_speech=0.03)

    assert Action("commit") in final_actions
    fire_actions = [a for a in final_actions if a.type == "fire_llm"]
    assert len(fire_actions) == 1
    # Check that merged text is present
    assert "mera order track karna hai aur delivery date kab tak aayegi?" in fire_actions[0].text


def test_horn_during_agent_speech_blocked():
    """
    (b) Horn during agent speech: barge-in blocked; no interrupt_tts.
    """
    sm = GatekeeperStateMachine()
    sm.handle_agent_audio_started()
    assert sm.state == GatekeeperState.AGENT_SPEAKING

    # High non-speech / horn burst (p_nonspeech=0.95, p_speech=0.05)
    actions = []
    for _ in range(15):  # 300 ms of horn noise
        acts = sm.handle_stu_probs(p_end=0.0, p_nonspeech=0.95, p_speech=0.05)
        actions.extend(acts)

    assert not any(a.type == "interrupt_tts" for a in actions)
    assert Action("block_barge_in") in actions
    assert sm.state == GatekeeperState.AGENT_SPEAKING


def test_user_speech_during_agent_speech_interrupts_once():
    """
    (c) User speech during agent speech with p_speech above threshold: interrupt_tts emitted once.
    """
    sm = GatekeeperStateMachine()
    sm.handle_agent_audio_started()
    assert sm.state == GatekeeperState.AGENT_SPEAKING

    all_actions = []
    # 200 ms of user speech: 10 frames of p_speech=0.85 (> threshold 0.6)
    for _ in range(12):
        acts = sm.handle_stu_probs(p_end=0.05, p_nonspeech=0.05, p_speech=0.85)
        all_actions.extend(acts)

    interrupt_actions = [a for a in all_actions if a.type == "interrupt_tts"]
    assert len(interrupt_actions) == 1
    assert Action("allow_barge_in") in all_actions
    assert sm.state == GatekeeperState.LISTENING


def test_question_final_transcript_commits_immediately():
    """
    (d) Question-final transcript: commit without waiting for merge window.
    """
    sm = GatekeeperStateMachine()
    acts = sm.handle_transcript("kya mera parcel deliver ho gaya?", is_final=True)
    assert Action("commit") in acts
    assert any(a.type == "fire_llm" and "kya mera parcel deliver ho gaya?" in a.text for a in acts)
