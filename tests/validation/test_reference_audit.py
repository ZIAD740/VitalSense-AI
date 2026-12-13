"""Tests for M02 reference audit (synthetic data - no dataset needed).

Run from the repository root:  python -m pytest tests/validation
"""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "validation"))

from reference_audit import (
    audit_folder,
    audit_subject,
    find_reference_files,
    longest_flat_run,
    read_reference,
    tie_runs,
)

FS = 30.0


def clean_reference(seconds=60.0, bpm=72.0):
    t = np.arange(int(seconds * FS)) / FS
    ppg = np.sin(2 * np.pi * bpm / 60 * t)
    hr = np.full(t.size, bpm)
    return ppg, hr, t


def write(path, ppg, hr, t):
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savetxt(path, np.vstack([ppg, hr, t]))


# ------------------------------------------------------------- reading
def test_finds_both_folder_layouts(tmp_path):
    write(tmp_path / "Ground_Truth" / "subject7.txt", *clean_reference())
    write(tmp_path / "DATASET_2" / "subject12" / "ground_truth.txt", *clean_reference())
    files = find_reference_files(tmp_path)
    assert list(files) == ["subject7", "subject12"]
    ppg, hr, t = read_reference(files["subject12"])
    assert ppg.size == hr.size == t.size == 1800


def test_duplicate_subject_is_an_error(tmp_path):
    write(tmp_path / "subject3.txt", *clean_reference())
    write(tmp_path / "x" / "subject3" / "ground_truth.txt", *clean_reference())
    with pytest.raises(ValueError, match="Duplicate"):
        find_reference_files(tmp_path)


def test_wrong_number_of_rows_is_an_error(tmp_path):
    np.savetxt(tmp_path / "subject1.txt", np.ones((2, 10)))
    with pytest.raises(ValueError, match="3 rows"):
        read_reference(tmp_path / "subject1.txt")


# ------------------------------------------------------------- checks
def test_clean_file_has_no_flags():
    row = audit_subject("s", *clean_reference())
    assert row["qc_flags"] == "OK" and row["a2_rule_pass"]
    assert row["sampling_rate_hz"] == pytest.approx(FS)
    assert row["median_interval_ms"] == pytest.approx(1000 / FS)


def test_nan_is_counted():
    ppg, hr, t = clean_reference()
    ppg[10], hr[20] = np.nan, np.nan
    row = audit_subject("s", ppg, hr, t)
    assert row["ppg_nan"] == 1 and row["hr_nan"] == 1
    assert "NAN" in row["qc_flags"] and not row["a2_rule_pass"]


def test_tie_inside_and_outside_window():
    ppg, hr, t = clean_reference()
    t[300] = t[299]      # ~10 s, inside 0-40 s
    t[1500] = t[1499]    # ~50 s, outside
    row = audit_subject("s", ppg, hr, t)
    assert row["n_ties"] == 2 and row["ties_in_window"] == 1
    assert row["tie_times_s"] == "9.967;49.967"
    assert "TIES_IN_WINDOW" in row["qc_flags"] and not row["a2_rule_pass"]


def test_tie_only_outside_window():
    ppg, hr, t = clean_reference()
    t[1500] = t[1499]
    row = audit_subject("s", ppg, hr, t)
    assert "TIES_OUTSIDE_WINDOW" in row["qc_flags"]


def test_gap_is_detected_and_located():
    ppg, hr, t = clean_reference()
    t[600:] += 0.5       # 0.53 s interval at ~20 s
    row = audit_subject("s", ppg, hr, t)
    assert row["n_gaps_over_250ms"] == 1 and row["gaps_in_window"] == 1
    assert row["max_interval_ms"] == pytest.approx(533.3, abs=0.1)
    assert "GAP_IN_WINDOW" in row["qc_flags"] and row["a2_rule_pass"]


def test_backward_time_short_file_dropouts_and_flat_line():
    ppg, hr, t = clean_reference(seconds=30)
    t[100] = t[98]       # goes backwards
    hr[:50] = 1.0        # oximeter dropout values
    ppg[200:215] = 0.5   # flat line of 15 samples
    row = audit_subject("s", ppg, hr, t)
    assert row["n_backward"] == 1 and row["hr_dropouts"] == 50
    assert row["ppg_longest_flat_run"] == 15
    for flag in ("BACKWARD_TIME", "SHORTER_THAN_40S", "HR_DROPOUTS", "PPG_FLAT_RUN"):
        assert flag in row["qc_flags"]


def test_helpers():
    assert tie_runs(np.array([0, 1, 1, 2, 3, 3, 3, 4.0])) == [(1, 2), (4, 6)]
    assert longest_flat_run(np.array([1, 2, 2, 2, 3.0])) == 3


def test_audit_folder_one_row_per_subject(tmp_path):
    for n in (1, 3, 10):
        write(tmp_path / f"subject{n}.txt", *clean_reference())
    qc = audit_folder(tmp_path)
    assert list(qc.subject) == ["subject1", "subject3", "subject10"]
