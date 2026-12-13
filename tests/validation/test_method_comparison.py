"""Tests for M09 method comparison (synthetic data - no dataset needed).

Run from the repository root:  python -m pytest tests/validation
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "validation"))

from method_comparison import (
    METHODS,
    estimate,
    holm,
    leave_one_out,
    paired,
    run,
)

FS = 30.0
SKIN = np.array([180.0, 130.0, 110.0])          # mean R, G, B of skin
PULSE_DIR = np.array([0.33, 0.77, 0.53])        # blood-volume pulse colour direction (Wang 2017)


def synthetic_rgb(bpm=96.0, motion_hz=0.9, motion=0.0, seconds=45.0):
    t = np.arange(int(seconds * FS)) / FS
    p = 0.004 * np.sin(2 * np.pi * bpm / 60 * t)
    m = motion * np.sin(2 * np.pi * motion_hz * t)            # intensity change, all channels
    d = {"timestamp": t}
    for r in ("forehead", "cheek1", "cheek2"):
        rgb = SKIN * (1 + m)[:, None] * (1 + p[:, None] * PULSE_DIR)
        for i, c in enumerate("rgb"):
            d[f"{r}_{c}"] = rgb[:, i]
    return pd.DataFrame(d)


# ------------------------------------------------------------- methods
@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize("setting", ["A2", "M06"])
def test_every_method_finds_a_clean_pulse(method, setting):
    assert estimate(synthetic_rgb(bpm=96), FS, method, setting) == pytest.approx(96, abs=1.5)


def test_chrom_and_pos_remove_intensity_artefacts_green_does_not():
    rgb = synthetic_rgb(bpm=96, motion_hz=0.9, motion=0.02)   # strong light/motion change at 54 BPM
    assert estimate(rgb, FS, "GREEN", "A2") == pytest.approx(54, abs=1.5)
    assert estimate(rgb, FS, "CHROM", "A2") == pytest.approx(96, abs=1.5)
    assert estimate(rgb, FS, "POS", "A2") == pytest.approx(96, abs=1.5)


def test_unknown_method_or_setting_is_refused():
    with pytest.raises(KeyError):
        estimate(synthetic_rgb(), FS, "ICA", "A2")
    with pytest.raises(KeyError):
        estimate(synthetic_rgb(), FS, "POS", "B")


# ------------------------------------------------------------- statistics
def errors_table(abs_err: dict[str, list[float]]):
    rows = []
    for m, values in abs_err.items():
        for i, v in enumerate(values):
            rows.append({"subject": f"subject{i + 1}", "setting": "A2", "method": m,
                         "error_bpm": -v, "absolute_error_bpm": v})
    return pd.DataFrame(rows)


def test_paired_comparison_counts_and_direction():
    e = errors_table({"GREEN": [20, 30, 1, 2, 40], "CHROM": [1, 2, 1, 2, 1], "POS": [1, 2, 1, 2, 1]})
    p = paired(e).set_index(["method_a", "method_b"])
    g = p.loc[("GREEN", "CHROM")]
    assert g.mae_difference_bpm == pytest.approx((19 + 28 + 39) / 5)
    assert (g.a_better, g.ties, g.b_better) == (0, 2, 3)
    assert g.ci95_low_bpm > 0                                  # CHROM clearly better
    c = p.loc[("CHROM", "POS")]
    assert c.ties == 5 and c.wilcoxon_p == 1.0                # identical errors


def test_holm_correction():
    assert holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])


def test_leave_one_out_detects_ranking_driven_by_one_subject():
    e = errors_table({"GREEN": [30, 30, 30], "CHROM": [1, 1, 20], "POS": [2, 2, 2]})
    loo = leave_one_out(e).iloc[0]
    assert loo.ranking_all_subjects == "POS < CHROM < GREEN"
    assert loo.subjects_that_change_ranking == "subject3"     # without it CHROM would be first


# ------------------------------------------------------------- protocol guard
def test_heldout_subjects_are_refused(tmp_path):
    split = tmp_path / "subject_split.csv"
    pd.DataFrame({"subject": ["subject1", "subject2"], "eligible": True,
                  "split": ["development", "heldout"]}).to_csv(split, index=False)
    with pytest.raises(ValueError, match="development-only"):
        run(tmp_path, tmp_path, ["subject1", "subject2"], split)
