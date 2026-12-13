"""Tests for M05 evaluation protocol (synthetic data - no dataset needed).

Run from the repository root:  python -m pytest tests/validation
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "validation"))

from protocol import allocate, check_predictions, eligibility, subjects

FS = 30.0


def write(folder, number, tie_at=None, seconds=60.0):
    t = np.arange(int(seconds * FS)) / FS
    if tie_at is not None:
        t[tie_at] = t[tie_at - 1]
    ppg = np.sin(2 * np.pi * 1.2 * t)
    np.savetxt(folder / f"subject{number}.txt", np.vstack([ppg, np.full(t.size, 72.0), t]))


# ------------------------------------------------------------- eligibility / exclusions
def test_eligibility_and_exclusion_reason(tmp_path):
    write(tmp_path, 1)                    # clean
    write(tmp_path, 2, tie_at=300)        # tie at 10 s  -> excluded
    write(tmp_path, 3, tie_at=1500)       # tie at 50 s  -> still eligible
    write(tmp_path, 4, seconds=30)        # too short    -> excluded
    e = eligibility(tmp_path).set_index("subject")
    assert e.loc["subject1", "eligible"] and e.loc["subject3", "eligible"]
    assert e.loc["subject2", "exclusion_reason"] == "REFERENCE_FAILURE:TIE_IN_0_40S"
    assert e.loc["subject4", "exclusion_reason"] == "REFERENCE_FAILURE:SHORTER_THAN_40S"
    assert e.loc["subject2", "stratum"] == "fps30_reference_unusable"


# ------------------------------------------------------------- split
def strata_table(n_a=30, n_b=12):
    ids = [f"subject{i}" for i in range(1, n_a + n_b + 1)]
    return pd.DataFrame({"subject": ids, "eligible": True,
                         "stratum": ["a"] * n_a + ["b"] * n_b})


def test_split_is_reproducible_disjoint_and_stratified():
    s1, s2 = allocate(strata_table()), allocate(strata_table())
    pd.testing.assert_frame_equal(s1, s2)                       # same seed -> same split
    assert s1.subject.is_unique and set(s1.split) == {"development", "heldout"}
    assert (s1.split == "heldout").sum() == 14                  # 10 + 4
    assert ((s1.stratum == "b") & (s1.split == "heldout")).sum() == 4


def test_different_seed_gives_different_split():
    assert not allocate(strata_table(), seed=1).split.equals(allocate(strata_table()).split)


def test_subjects_helper(tmp_path):
    table = allocate(strata_table())
    table.loc[0, "eligible"] = False
    path = tmp_path / "subject_split.csv"
    table.to_csv(path, index=False)
    held = subjects(path, "heldout")
    dev_all = subjects(path, "development", eligible_only=False)
    assert set(held).isdisjoint(dev_all)
    assert len(held) + len(dev_all) == 42 - int(table.loc[0, "split"] == "heldout")


# ------------------------------------------------------------- leakage guard
def test_prediction_file_without_reference_is_accepted():
    check_predictions(pd.DataFrame({"subject": ["subject1"], "heart_rate_bpm": [70.0],
                                    "status": ["success"]}))


@pytest.mark.parametrize("column", ["reference_bpm", "ppg_peak", "sensor_hr", "gt_bpm"])
def test_prediction_file_with_reference_is_refused(column):
    with pytest.raises(ValueError, match="reference columns"):
        check_predictions(pd.DataFrame({"subject": ["subject1"], column: [70.0]}))


def test_one_estimate_per_subject():
    with pytest.raises(ValueError, match="one estimate"):
        check_predictions(pd.DataFrame({"subject": ["subject1"] * 2, "heart_rate_bpm": [60, 120]}))
