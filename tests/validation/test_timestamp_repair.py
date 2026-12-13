"""Tests for M03 timestamp repair rules (synthetic data - no dataset needed).

Run from the repository root:  python -m pytest tests/validation
"""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "validation"))

from timestamp_repair import (
    collapse,
    reference_bpm,
    review_subject,
    spacing,
    window_indices,
)

FS = 30.0


def recording(seconds=60.0, bpm=72.0):
    t = np.arange(int(seconds * FS)) / FS
    return t, np.sin(2 * np.pi * bpm / 60 * t)


# ------------------------------------------------------------- collapse
def test_collapse_merges_and_averages():
    t, v = collapse(np.array([0, 1, 1, 2.0]), np.array([0, 2, 4, 6.0]))[:2]
    np.testing.assert_allclose(t, [0, 1, 2])
    np.testing.assert_allclose(v, [0, 3, 6])


def test_collapse_rejects_backward_time():
    assert collapse(np.array([0, 2, 1.0]), np.zeros(3))[2] == "BACKWARD_TIME"


# ------------------------------------------------------------- spacing
def test_spacing_spreads_tie_between_neighbours():
    t = np.array([0.0, 0.033, 0.066, 0.066, 0.132, 0.165])
    new, shift, reason = spacing(t)
    assert reason == ""
    np.testing.assert_allclose(new, [0.0, 0.033, 0.066, 0.099, 0.132, 0.165])
    assert shift == pytest.approx(0.033)
    assert np.all(np.diff(new) > 0)


@pytest.mark.parametrize("t, reason", [
    (np.array([0, 1, 1, 1, 2.0]), "MORE_THAN_2_SAMPLES_SHARE_TIME"),
    (np.array([0, 1, 2, 2.0]), "TIE_AT_FIRST_OR_LAST_SAMPLE"),
    (np.array([0, 0, 1, 2.0]), "TIE_AT_FIRST_OR_LAST_SAMPLE"),
    (np.array([0, 1, 0.5, 2.0]), "BACKWARD_TIME"),
    (np.array([0, 0.1, 0.1, 0.6]), "SHIFT_OVER_150_MS"),
])
def test_spacing_rejections(t, reason):
    new, _, why = spacing(t)
    assert new is None and why == reason


def test_spacing_window_ignores_ties_after_40s():
    t, _ = recording()
    t[-1] = t[-2]                                   # tie at the last sample (~60 s)
    assert spacing(t)[2] == "TIE_AT_FIRST_OR_LAST_SAMPLE"
    assert spacing(t, only=window_indices(t))[2] == ""


# ------------------------------------------------------------- reference effect
def test_reference_bpm_recovers_known_rate():
    t, v = recording(bpm=90)
    assert reference_bpm(t, v, FS) == pytest.approx(90, abs=0.75)


def test_reference_bpm_refuses_tie_in_window():
    t, v = recording()
    t[300] = t[299]
    with pytest.raises(ValueError):
        reference_bpm(t, v, FS)


# ------------------------------------------------------------- full review
def test_review_tie_outside_window():
    t, v = recording()
    t[1500] = t[1499]                               # ~50 s
    rows = {r["rule"]: r for r in review_subject("s", v, t)}
    assert rows["strict_file"]["result"] == "rejected"
    assert rows["strict_window"]["result"] == "accepted"
    assert rows["strict_window"]["reference_bpm"] == pytest.approx(72, abs=0.75)
    assert not rows["strict_window"]["data_changed"]


def test_review_tie_inside_window_all_repairs_agree():
    t, v = recording()
    t[300] = t[299]                                 # ~10 s
    rows = {r["rule"]: r for r in review_subject("s", v, t)}
    assert rows["strict_window"]["rejection_reason"] == "TIE_IN_0_40S"
    bpms = [rows[k]["reference_bpm"] for k in ("collapse", "spacing", "spacing_window")]
    assert max(bpms) - min(bpms) < 1e-6
