"""Tests for M04 reference definition (synthetic data - no dataset needed).

Run from the repository root:  python -m pytest tests/validation
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "validation"))

from reference_hr import (
    reference_bpm,
    reference_table,
    sensor_mean_hr,
    sync_review,
    window_problem,
)

FS = 30.0


def recording(bpm=72.0, seconds=60.0):
    t = np.arange(int(seconds * FS)) / FS
    ppg = np.sin(2 * np.pi * bpm / 60 * t) + 0.4 * np.sin(4 * np.pi * bpm / 60 * t + 0.8)
    return t, ppg, np.full(t.size, bpm)


# ------------------------------------------------------------- reference definition
@pytest.mark.parametrize("bpm", [48.0, 72.0, 120.0, 180.0])
def test_reference_recovers_known_rate(bpm):
    t, ppg, _ = recording(bpm)
    assert reference_bpm(t, ppg, FS) == pytest.approx(bpm, abs=0.75)   # half an FFT bin


def test_reference_uses_only_the_first_40_seconds():
    t, ppg, _ = recording(72, seconds=70)
    late = t >= 41
    ppg[late] = np.sin(2 * np.pi * 2.0 * t[late])        # 120 BPM after the window
    assert reference_bpm(t, ppg, FS) == pytest.approx(72, abs=0.75)


def test_reference_is_independent_of_a_time_offset():
    t, ppg, _ = recording(90)
    assert reference_bpm(t + 1234.5, ppg, FS) == reference_bpm(t, ppg, FS)


@pytest.mark.parametrize("edit, reason", [
    (lambda t, p: t.__setitem__(300, t[299]), "TIE_IN_0_40S"),
    (lambda t, p: t.__setitem__(300, t[298]), "BACKWARD_TIME_IN_0_40S"),
    (lambda t, p: p.__setitem__(300, np.nan), "NAN_IN_0_40S"),
])
def test_invalid_windows_are_refused(edit, reason):
    t, ppg, _ = recording()
    edit(t, ppg)
    assert window_problem(t, ppg) == reason
    with pytest.raises(ValueError, match=reason):
        reference_bpm(t, ppg, FS)


def test_short_recording_and_problems_after_40s():
    t, ppg, _ = recording(seconds=30)
    assert window_problem(t, ppg) == "SHORTER_THAN_40S"
    t, ppg, _ = recording()
    t[1500] = t[1499]                                    # tie at 50 s: not used
    assert window_problem(t, ppg) == ""


# ------------------------------------------------------------- sensor HR (descriptive)
def test_sensor_mean_keeps_dropouts_separate():
    t, _, hr = recording(80)
    hr[:300] = 1.0                                       # oximeter dropouts
    mean_all, mean_valid, n_drop = sensor_mean_hr(t, hr)
    assert mean_valid == pytest.approx(80) and n_drop == 300 and mean_all < 70


# ------------------------------------------------------------- tables
def test_reference_table_and_sync_review(tmp_path):
    t, ppg, hr = recording(66)
    np.savetxt(tmp_path / "subject1.txt", np.vstack([ppg, hr, t]))
    t2 = t.copy()
    t2[300] = t2[299]
    np.savetxt(tmp_path / "subject2.txt", np.vstack([ppg, hr, t2]))
    meta = tmp_path / "video_metadata.csv"
    pd.DataFrame({"subject": ["subject1"], "fps": [FS], "decoded_frames": [t.size],
                  "duration_s": [t[-1]]}).to_csv(meta, index=False)

    ref = reference_table(tmp_path, meta).set_index("subject")
    assert ref.loc["subject1", "status"] == "valid"
    assert ref.loc["subject1", "grid_rate_source"] == "video_fps"
    assert ref.loc["subject1", "reference_bpm"] == pytest.approx(66, abs=0.75)
    assert ref.loc["subject2", "invalid_reason"] == "TIE_IN_0_40S"
    assert ref.loc["subject2", "grid_rate_source"] == "reference_rate"
    assert ref.loc["subject2", "sensor_mean_hr_bpm"] == pytest.approx(66)   # still reported

    sync = sync_review(tmp_path, meta).iloc[0]
    assert sync.one_sample_per_frame
    assert sync.max_abs_offset_0_40s_ms == pytest.approx(0, abs=1e-6)
    assert sync.timebase_difference_bpm == 0
