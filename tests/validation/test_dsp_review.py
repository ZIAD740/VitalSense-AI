"""Tests for M06 DSP review (synthetic signals - no dataset needed).

Run from the repository root:  python -m pytest tests/validation
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "validation"))

from dsp_review import (
    bandpass,
    green_signal,
    run,
    select_bpm,
    spectrum,
    video_bpm,
)

FS = 30.0


def rgb_frame(forehead, cheek1, cheek2, fs=FS):
    t = np.arange(forehead.size) / fs
    d = {"timestamp": t}
    for name, g in (("forehead", forehead), ("cheek1", cheek1), ("cheek2", cheek2)):
        d[f"{name}_g"] = g
    return pd.DataFrame(d)


def pulse(bpm, seconds=45, amp=0.3, level=120.0, fs=FS):
    t = np.arange(int(seconds * fs)) / fs
    return level + amp * np.sin(2 * np.pi * bpm / 60 * t)


# ------------------------------------------------------------- A2 equivalence
def test_mean_normalization_is_the_a2_formula():
    rgb = rgb_frame(pulse(72), pulse(72, level=90), pulse(72, level=100))
    grid = np.arange(int(40 * FS)) / FS
    v = np.array([np.interp(grid, rgb.timestamp, rgb[c]) for c in ("forehead_g", "cheek1_g", "cheek2_g")])
    expected = np.mean(v / v.mean(axis=1, keepdims=True) - 1, axis=0)
    np.testing.assert_allclose(green_signal(rgb, FS, "mean"), expected)


@pytest.mark.parametrize("bpm", [60.0, 90.0, 120.0])
def test_baseline_finds_a_clean_pulse(bpm):
    rgb = rgb_frame(pulse(bpm), pulse(bpm), pulse(bpm))
    assert video_bpm(rgb, FS) == pytest.approx(bpm, abs=0.75)


# ------------------------------------------------------------- normalization
def test_zscore_stops_one_noisy_roi_from_dominating():
    rng = np.random.default_rng(0)
    clean = pulse(108, amp=0.3)
    noisy = 120 + 6.0 * np.sin(2 * np.pi * 0.9 * np.arange(clean.size) / FS) + rng.normal(0, 0.1, clean.size)
    rgb = rgb_frame(noisy, clean, clean)              # forehead: large artefact at 54 BPM
    assert video_bpm(rgb, FS, normalization="mean") == pytest.approx(54, abs=1.5)
    assert video_bpm(rgb, FS, normalization="zscore") == pytest.approx(108, abs=1.5)


def test_unknown_normalization_is_refused():
    with pytest.raises(ValueError):
        green_signal(rgb_frame(pulse(70), pulse(70), pulse(70)), FS, "median")


# ------------------------------------------------------------- FFT resolution
def test_zero_padding_gives_finer_estimate():
    true_bpm = 73.0                                    # between two 1.5 BPM bins
    x = bandpass(np.sin(2 * np.pi * true_bpm / 60 * np.arange(int(40 * FS)) / FS), FS)
    coarse = select_bpm(*spectrum(x, FS))
    fine = select_bpm(*spectrum(x, FS, resolution_bpm=0.1))
    assert abs(fine - true_bpm) < abs(coarse - true_bpm)
    assert fine == pytest.approx(true_bpm, abs=0.2)


# ------------------------------------------------------------- half-frequency / alternative peaks
def spectrum_with(peaks):
    f = np.linspace(0, 5, 2001)
    p = np.zeros_like(f)
    for hz, height in peaks:
        p += height * np.exp(-((f - hz) / 0.01) ** 2)
    return f, p


def test_half_frequency_check_doubles_when_harmonic_is_strong():
    f, p = spectrum_with([(1.0, 1.0), (2.0, 0.8)])     # peak 60 BPM, strong 120 BPM
    assert select_bpm(f, p, rule="double", theta=0.5) == pytest.approx(120, abs=0.5)
    assert select_bpm(f, p, rule="double", theta=0.9) == pytest.approx(60, abs=0.5)


def test_half_frequency_check_keeps_peak_without_harmonic():
    f, p = spectrum_with([(1.2, 1.0), (2.4, 0.1)])
    assert select_bpm(f, p, rule="double", theta=0.5) == pytest.approx(72, abs=0.5)


def test_harmonic_sum_prefers_peak_with_harmonic_support():
    f, p = spectrum_with([(1.0, 1.0), (1.5, 0.9), (3.0, 0.9)])
    assert select_bpm(f, p, rule="max") == pytest.approx(60, abs=0.5)
    assert select_bpm(f, p, rule="harmsum", theta=1.0) == pytest.approx(90, abs=0.5)


# ------------------------------------------------------------- protocol guard
def test_heldout_subjects_are_refused(tmp_path):
    split = tmp_path / "subject_split.csv"
    pd.DataFrame({"subject": ["subject1", "subject2"], "eligible": True,
                  "split": ["development", "heldout"]}).to_csv(split, index=False)
    with pytest.raises(ValueError, match="development-only"):
        run(tmp_path, tmp_path, ["subject1", "subject2"], split)
