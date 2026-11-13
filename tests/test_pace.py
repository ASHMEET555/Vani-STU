"""Unit tests for pace controller and WPS_REF calibration."""

import pytest
from src.control.pace import words_per_second, compute_tts_speed, calibrate_wps_ref


def test_words_per_second():
    # 4 words in 2.0 seconds -> 2.0 WPS
    wps = words_per_second("mera naam ramesh hai", 2000.0)
    assert abs(wps - 2.0) < 1e-4

    # 0 ms duration -> 0.0 WPS
    assert words_per_second("test", 0) == 0.0


def test_clipping_at_both_ends():
    # Extremely slow speaker -> clipped to speed_min (0.85)
    speed_slow = compute_tts_speed(wps=0.5, wps_ref=2.0, speed_min=0.85, speed_max=1.15)
    assert speed_slow == 0.85

    # Extremely fast speaker -> clipped to speed_max (1.15)
    speed_fast = compute_tts_speed(wps=5.0, wps_ref=2.0, speed_min=0.85, speed_max=1.15)
    assert speed_fast == 1.15


def test_known_wps_gives_expected_speed():
    # Exactly matches reference -> speed 1.0
    speed_ref = compute_tts_speed(wps=2.0, wps_ref=2.0)
    assert speed_ref == 1.0

    # 1.1x faster -> speed 1.1
    speed_elevated = compute_tts_speed(wps=2.2, wps_ref=2.0)
    assert speed_elevated == 1.1


def test_calibration_runs_and_saves(tmp_path):
    out_file = tmp_path / "pace.yaml"
    median_wps, count = calibrate_wps_ref(out_config_path=out_file)
    assert count >= 80
    assert 2.0 <= median_wps <= 2.5
