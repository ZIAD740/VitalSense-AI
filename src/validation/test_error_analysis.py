"""Tests for M07 error analysis (synthetic numbers - no dataset needed).

Run from the repository root:  python -m pytest tests/validation
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "validation"))

from error_analysis import (
    half_frequency_cases,
    metrics,
    metrics_table,
    pair,
)


def inputs(estimates, references, splits=None, statuses=None):
    n = len(estimates)
    ids = [f"subject{i + 1}" for i in range(n)]
    pred = pd.DataFrame({"subject": ids, "status": statuses or ["success"] * n, "heart_rate_bpm": estimates})
    ref = pd.DataFrame({"subject": ids, "status": "valid", "reference_bpm": references})
    split = pd.DataFrame({"subject": ids, "eligible": True,
                          "split": splits or ["development"] * n})
    return pred, ref, split


# ------------------------------------------------------------- metrics
def test_metrics_on_known_errors():
    pred, ref, split = inputs([62, 78, 95, 110], [60, 80, 100, 100])   # errors +2, -2, -5, +10
    m = metrics(pair(pred, ref, split), "all")
    assert m["n"] == 4
    assert m["mae_bpm"] == pytest.approx(4.75)
    assert m["rmse_bpm"] == pytest.approx(np.sqrt((4 + 4 + 25 + 100) / 4))
    assert m["median_ae_bpm"] == pytest.approx(3.5)
    assert m["bias_bpm"] == pytest.approx(1.25)
    sd = np.std([2, -2, -5, 10], ddof=1)
    assert m["loa_upper_bpm"] == pytest.approx(1.25 + 1.96 * sd)
    assert m["within_5_bpm"] == 3 and m["within_10_bpm"] == 4
    assert m["r1_met"]                                  # 4.75 <= 5


def test_perfect_agreement():
    pred, ref, split = inputs([60, 80, 100, 120], [60, 80, 100, 120])
    m = metrics(pair(pred, ref, split), "all")
    assert m["mae_bpm"] == 0 and m["bias_bpm"] == 0 and m["pearson_r"] == pytest.approx(1)


def test_r1_not_met():
    pred, ref, split = inputs([50, 80, 100], [100, 80, 100])           # one error of -50
    assert not metrics(pair(pred, ref, split), "all")["r1_met"]


# ------------------------------------------------------------- pairing rules
def test_only_eligible_valid_successful_subjects_are_scored():
    pred, ref, split = inputs([60, 70, 80, np.nan], [60, 70, 80, 90],
                              statuses=["success", "rejected", "success", "success"])
    split.loc[2, "eligible"] = False                                   # subject3 not eligible
    p = pair(pred, ref, split)
    assert list(p.subject) == ["subject1"]


def test_prediction_file_with_reference_column_is_refused():
    pred, ref, split = inputs([60], [60])
    pred["reference_bpm"] = 60
    with pytest.raises(ValueError, match="reference columns"):
        pair(pred, ref, split)


def test_metrics_per_split():
    pred, ref, split = inputs([60, 70, 80], [60, 70, 90], splits=["development", "development", "heldout"])
    t = metrics_table(pair(pred, ref, split)).set_index("group")
    assert t.loc["all", "n"] == 3 and t.loc["development", "n"] == 2 and t.loc["heldout", "n"] == 1
    assert t.loc["heldout", "mae_bpm"] == 10


def test_half_frequency_cases():
    pred, ref, split = inputs([50, 60, 99], [100, 100, 100])
    h = half_frequency_cases(pair(pred, ref, split)).set_index("subject")
    assert h.loc["subject1", "near_half_frequency"]                    # 2 x 50 = 100
    assert not h.loc["subject2", "near_half_frequency"]                # 2 x 60 = 120
    assert "subject3" not in h.index                                   # small error
