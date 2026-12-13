"""Tests for M08 coverage (synthetic data - no dataset needed).

Run from the repository root:  python -m pytest tests/validation
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "validation"))

from coverage import summarize, tradeoff, video_attempt

FS = 30.0


def write_rgb(path, bpm=72.0, seconds=45.0, gap_at=None, noise=0.0, seed=0):
    t = np.arange(int(seconds * FS)) / FS
    rng = np.random.default_rng(seed)
    d = {"frame": np.arange(t.size), "timestamp": t}
    for r in ("forehead", "cheek1", "cheek2"):
        d[f"{r}_g"] = 120 + 0.3 * np.sin(2 * np.pi * bpm / 60 * t) + noise * rng.standard_normal(t.size)
    df = pd.DataFrame(d)
    if gap_at is not None:
        df.loc[gap_at, "forehead_g"] = np.nan
    df.to_csv(path, index=False)
    return path


# ------------------------------------------------------------- one attempt
def test_valid_attempt(tmp_path):
    v = video_attempt(write_rgb(tmp_path / "s_rgb.csv", bpm=90))
    assert v["video_status"] == "success" and v["video_bpm"] == pytest.approx(90, abs=0.75)
    assert 0 < v["peak_power_fraction"] <= 1


@pytest.mark.parametrize("kind, code", [("missing", "NO_RGB_FILE"), ("short", "VIDEO_SHORTER_THAN_40S"),
                                        ("nan", "MISSING_FACE_OR_ROI")])
def test_video_engine_failures(tmp_path, kind, code):
    path = tmp_path / "s_rgb.csv"
    if kind == "short":
        write_rgb(path, seconds=30)
    elif kind == "nan":
        write_rgb(path, gap_at=100)                    # missing ROI inside 0-40 s
    v = video_attempt(path)
    assert v["video_status"] == "video_failure" and v["video_error"] == code


def test_missing_sample_after_40s_is_not_a_failure(tmp_path):
    v = video_attempt(write_rgb(tmp_path / "s_rgb.csv", gap_at=int(44 * FS)))
    assert v["video_status"] == "success"


def test_quality_gate_rejects_weak_peak(tmp_path):
    path = write_rgb(tmp_path / "s_rgb.csv", noise=2.0)
    assert video_attempt(path, min_peak_fraction=0.99)["video_status"] == "quality_rejected"
    assert video_attempt(path)["video_status"] == "success"           # no gate = A2


# ------------------------------------------------------------- summary
def table():
    return pd.DataFrame({
        "subject": [f"subject{i}" for i in range(1, 7)],
        "split": ["development"] * 4 + ["heldout"] * 2,
        "eligible": [True, True, True, False, True, True],
        "category": ["valid_estimate", "valid_estimate", "video_engine_failure", "reference_failure",
                     "quality_rejection", "valid_estimate"],
        "error_bpm": [2.0, -4.0, np.nan, np.nan, np.nan, 10.0],
        "peak_power_fraction": [0.3, 0.2, np.nan, np.nan, 0.05, 0.1],
    })


def test_reference_failures_are_not_in_the_denominator():
    s = summarize(table()).set_index("group")
    assert s.loc["all", "reference_failures"] == 1
    assert s.loc["all", "eligible_attempts"] == 5
    assert s.loc["all", "video_engine_failures"] == 1 and s.loc["all", "quality_rejections"] == 1
    assert s.loc["all", "coverage"] == pytest.approx(3 / 5)              # failures count against coverage
    assert s.loc["all", "mae_bpm"] == pytest.approx((2 + 4 + 10) / 3)
    assert not s.loc["all", "r2_met"]
    assert s.loc["development", "coverage"] == pytest.approx(2 / 3)


def test_tradeoff_rejects_lowest_peak_fraction_first():
    t = pd.DataFrame({"split": "development", "eligible": True,
                      "peak_power_fraction": [0.5, 0.4, 0.1], "error_bpm": [1.0, -2.0, -40.0]})
    tr = tradeoff(t).set_index("kept")
    assert tr.loc[3, "coverage"] == 1 and tr.loc[3, "mae_bpm"] == pytest.approx(43 / 3)
    assert tr.loc[2, "coverage"] == pytest.approx(2 / 3) and tr.loc[2, "mae_bpm"] == pytest.approx(1.5)
    assert tr.loc[2, "min_peak_power_fraction"] == 0.4
