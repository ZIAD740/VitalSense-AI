"""Tests for M10 quality gate (synthetic data - no dataset needed).

Run from the repository root:  python -m pytest tests/validation
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "validation"))

from quality_gate import (
    AGREEMENT_MAX_BPM,
    SNR_MIN_DB,
    decide,
    indicators,
    outcome,
    verify,
)

FS = 30.0
SKIN = np.array([180.0, 130.0, 110.0])
PULSE_DIR = np.array([0.33, 0.77, 0.53])


def video(bpm=84.0, seconds=45.0, face_missing=0.0, pulse=0.004, noise=0.0, seed=0):
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * FS)) / FS
    p = pulse * np.sin(2 * np.pi * bpm / 60 * t)
    d = {"frame": np.arange(t.size), "timestamp": t,
         "face_detected": True, "roi_valid": True, "confidence": 0.93}
    for r in ("forehead", "cheek1", "cheek2"):
        rgb = SKIN * (1 + p[:, None] * PULSE_DIR) * (1 + noise * rng.standard_normal((t.size, 3)))
        for i, c in enumerate("rgb"):
            d[f"{r}_{c}"] = rgb[:, i]
    df = pd.DataFrame(d)
    if face_missing:
        df.loc[: int(face_missing * 40 * FS), ["face_detected", "roi_valid"]] = False
    return df


# ------------------------------------------------------------- indicators
def test_good_video_passes_with_correct_rate():
    ind = indicators(video(bpm=84))
    assert ind["video_bpm"] == pytest.approx(84, abs=0.5)
    assert ind["face_coverage"] == 1.0 and ind["snr_db"] > SNR_MIN_DB
    assert ind["chrom_pos_difference_bpm"] < AGREEMENT_MAX_BPM
    assert decide(ind) == ("success", "")


def test_short_video_is_too_short():
    ind = indicators(video(seconds=30))
    assert decide(ind) == ("rejected", "TOO_SHORT") and "video_bpm" not in ind


def test_missing_face_is_no_face():
    ind = indicators(video(face_missing=0.2))            # no face in the first 20 % of 0-40 s
    assert ind["face_coverage"] < 0.9
    assert decide(ind) == ("rejected", "NO_FACE")


def test_noise_without_pulse_is_low_signal_quality():
    ind = indicators(video(pulse=0.0, noise=0.01, seed=3))
    assert decide(ind) == ("rejected", "LOW_SIGNAL_QUALITY")


# ------------------------------------------------------------- decision rule
BASE = {"duration_s": 60.0, "face_coverage": 1.0, "snr_db": 2.0, "chrom_pos_difference_bpm": 0.5}


@pytest.mark.parametrize("change, expected", [
    ({}, ("success", "")),
    ({"snr_db": SNR_MIN_DB - 0.01}, ("rejected", "LOW_SIGNAL_QUALITY")),
    ({"chrom_pos_difference_bpm": AGREEMENT_MAX_BPM + 0.01}, ("rejected", "LOW_SIGNAL_QUALITY")),
    ({"face_coverage": 0.89}, ("rejected", "NO_FACE")),
    ({"duration_s": 39.9}, ("rejected", "TOO_SHORT")),
])
def test_decision_rule(change, expected):
    assert decide({**BASE, **change}) == expected


def test_outcome_counts_rejections_against_coverage():
    t = pd.DataFrame([{**BASE, "error_bpm": 1.0}, {**BASE, "error_bpm": -2.0},
                      {**BASE, "snr_db": -9.0, "error_bpm": -40.0}])
    o = outcome(t)
    assert (o["accepted"], o["rejected"]) == (2, 1)
    assert o["coverage"] == pytest.approx(2 / 3) and o["mae_bpm"] == pytest.approx(1.5)


# ------------------------------------------------------------- protocol
def test_verify_refuses_without_frozen_config(tmp_path):
    with pytest.raises(FileNotFoundError, match="calibrate"):
        verify(tmp_path, tmp_path, tmp_path / "split.csv", tmp_path)
