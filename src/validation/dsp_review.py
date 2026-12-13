"""M06 - DSP review of the A2 GREEN heart-rate method.

Work-plan task M06: "Review 0.7-3.5 Hz filtering, normalization, FFT
resolution, half-frequency and alternative-peak problems. Propose testable
changes for Ziad to implement."

The A2 GREEN method (assignment2_evidence/code/evaluate_video.py) is
re-implemented exactly and each item is varied ONE AT A TIME, then the
proposed combination. Everything runs on DEVELOPMENT subjects only (M05);
held-out subjects are refused so they stay untouched for the final test.

Uses, from the same folder: reference_audit.py (M02), reference_hr.py (M04).

Run from the repository root:
    python src/validation/dsp_review.py --rgb RGB_Features \
        --ground-truth Working_Data/DATASET_2

Output (default folder docs/validation/M06/):
    dsp_review_development.csv   one row per variant x development subject
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.signal import butter, detrend, find_peaks, sosfiltfilt

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_audit import find_reference_files, read_reference
from reference_hr import WINDOW_S, reference_bpm, window_indices

REGIONS = ("forehead", "cheek1", "cheek2")
BAND_HZ = (0.7, 3.5)


# ---------------------------------------------------------------- signal
def green_signal(rgb: pd.DataFrame, fs: float, normalization: str = "mean") -> np.ndarray:
    """Combined green signal of the three ROIs on the 0-40 s analysis grid.

    mean    A2: each ROI divided by its mean, minus 1, then averaged
    local   each ROI divided by its 1 s moving average, minus 1, then averaged
    zscore  A2 normalization, then each ROI scaled to unit SD before averaging
    """
    t = rgb.timestamp.to_numpy()
    grid = np.arange(int(WINDOW_S * fs)) / fs
    v = np.array([np.interp(grid, t, rgb[f"{r}_g"].to_numpy()) for r in REGIONS])
    if normalization == "mean":
        z = v / v.mean(axis=1, keepdims=True) - 1
    elif normalization == "local":
        w = int(np.round(fs))
        kernel = np.ones(w) / w
        z = np.array([c / np.convolve(np.r_[np.full(w // 2, c[0]), c, np.full(w - 1 - w // 2, c[-1])],
                                      kernel, "valid") - 1 for c in v])
    elif normalization == "zscore":
        z = v / v.mean(axis=1, keepdims=True) - 1
        z = (z - z.mean(axis=1, keepdims=True)) / z.std(axis=1, keepdims=True)
    else:
        raise ValueError(normalization)
    return z.mean(axis=0)


def bandpass(x: np.ndarray, fs: float, band=BAND_HZ, order: int = 3) -> np.ndarray:
    """A2 filter: detrend, unit SD, Butterworth band-pass, zero-phase."""
    x = detrend(x)
    x = x / np.std(x)
    return sosfiltfilt(butter(order, band, btype="bandpass", fs=fs, output="sos"), x)


def spectrum(x: np.ndarray, fs: float, resolution_bpm: float | None = None):
    """Hann-windowed power spectrum; optional zero-padding to a finer bin spacing."""
    n = len(x) if resolution_bpm is None else max(len(x), int(np.round(fs * 60 / resolution_bpm)))
    f = np.fft.rfftfreq(n, 1 / fs)
    return f, np.abs(np.fft.rfft(x * np.hanning(len(x)), n=n)) ** 2


# ---------------------------------------------------------------- peak selection
def select_bpm(f, p, band=BAND_HZ, rule: str = "max", theta: float = 0.5, tol_bpm: float = 3.0) -> float:
    """max        A2: largest in-band peak
    double     half-frequency check: if power near 2x the peak >= theta x peak power, take 2x
    harmsum    alternative peaks: among the 5 largest peaks, the one with the
               largest P(f) + theta x P(2f)"""
    b = (f >= band[0]) & (f <= band[1])
    fb, pb = f[b], p[b]
    k = int(np.argmax(pb))

    def near(target):
        m = np.abs(fb - target) * 60 <= tol_bpm
        return (pb[m].max(), fb[m][np.argmax(pb[m])]) if m.any() else (0.0, None)

    if rule == "max":
        return float(fb[k] * 60)
    if rule == "double":
        p2, f2 = near(2 * fb[k])
        return float((f2 if f2 is not None and p2 / pb[k] >= theta else fb[k]) * 60)
    if rule == "harmsum":
        idx, _ = find_peaks(np.r_[0, pb, 0])
        idx = idx - 1
        idx = idx[np.argsort(pb[idx])[::-1]][:5]
        score = [pb[j] + theta * near(2 * fb[j])[0] for j in idx]
        return float(fb[idx[int(np.argmax(score))]] * 60)
    raise ValueError(rule)


def video_bpm(rgb: pd.DataFrame, fs: float, normalization="mean", band=BAND_HZ, order=3,
              resolution_bpm=None, rule="max", theta=0.5) -> float:
    x = bandpass(green_signal(rgb, fs, normalization), fs, band, order)
    f, p = spectrum(x, fs, resolution_bpm)
    return select_bpm(f, p, band, rule, theta)


def reference_with_resolution(time, ppg, fs, resolution_bpm) -> float:
    """M04 reference with the same zero-padding (only for the FFT-resolution test)."""
    if resolution_bpm is None:
        return reference_bpm(time, ppg, fs)
    sl = window_indices(time)
    grid = np.arange(int(WINDOW_S * fs)) / fs
    x = bandpass(np.interp(grid, time[sl] - time[0], ppg[sl]), fs)
    f, p = spectrum(x, fs, resolution_bpm)
    return select_bpm(f, p)


# ---------------------------------------------------------------- variants
VARIANTS = [
    ("0 baseline", "A2 GREEN (no change)", {}),
    ("1 filtering", "band 0.7-3.0 Hz", {"band": (0.7, 3.0)}),
    ("1 filtering", "band 0.8-3.5 Hz", {"band": (0.8, 3.5)}),
    ("1 filtering", "filter order 5", {"order": 5}),
    ("2 normalization", "1 s moving-average", {"normalization": "local"}),
    ("2 normalization", "z-score per ROI", {"normalization": "zscore"}),
    ("3 FFT resolution", "zero-pad to 0.1 BPM", {"resolution_bpm": 0.1}),
    ("4 half-frequency", "2x check, theta 0.3", {"rule": "double", "theta": 0.3}),
    ("4 half-frequency", "2x check, theta 0.5", {"rule": "double", "theta": 0.5}),
    ("4 half-frequency", "2x check, theta 0.7", {"rule": "double", "theta": 0.7}),
    ("5 alternative peaks", "harmonic sum, weight 0.5", {"rule": "harmsum", "theta": 0.5}),
    ("5 alternative peaks", "harmonic sum, weight 1.0", {"rule": "harmsum", "theta": 1.0}),
    ("6 proposed", "P1: z-score per ROI", {"normalization": "zscore"}),
    ("6 proposed", "P1 + P2: z-score + zero-pad 0.1 BPM", {"normalization": "zscore", "resolution_bpm": 0.1}),
    ("6 proposed", "P1 + P2 + 2x check 0.5", {"normalization": "zscore", "resolution_bpm": 0.1,
                                               "rule": "double", "theta": 0.5}),
]


def development_subjects(split_file: Path) -> list[str]:
    t = pd.read_csv(split_file)
    return list(t[(t.split == "development") & t.eligible].subject)


def run(rgb_dir: Path, gt_root: Path, subjects: list[str], split_file: Path) -> pd.DataFrame:
    split = pd.read_csv(split_file).set_index("subject")
    held = [s for s in subjects if split.loc[s, "split"] != "development"]
    if held:
        raise ValueError(f"M06 is development-only; refused held-out subjects: {held}")
    files = find_reference_files(gt_root)
    rows = []
    for s in subjects:
        rgb = pd.read_csv(Path(rgb_dir) / f"{s}_rgb.csv")
        fs = 1 / np.median(np.diff(rgb.timestamp))          # video rate, as in A2
        ppg, _, time = read_reference(files[s])
        refs = {}
        for group, name, kw in VARIANTS:
            res = kw.get("resolution_bpm")
            if res not in refs:
                refs[res] = reference_with_resolution(time, ppg, fs, res)
            est = video_bpm(rgb, fs, **kw)
            rows.append({"group": group, "variant": name, "subject": s, "fs_hz": fs,
                         "reference_bpm": refs[res], "video_bpm": est, "error_bpm": est - refs[res]})
    return pd.DataFrame(rows)


def summary(results: pd.DataFrame) -> pd.DataFrame:
    def agg(g):
        e = g.error_bpm.abs()
        return pd.Series({"n": len(g), "mae_bpm": e.mean(), "median_ae_bpm": e.median(),
                          "within_5_bpm": int((e <= 5).sum()), "errors_over_10_bpm": int((e > 10).sum())})
    order = list(dict.fromkeys(results.variant))
    out = results.groupby(["group", "variant"], sort=False).apply(agg, include_groups=False).reset_index()
    for c in ("n", "within_5_bpm", "errors_over_10_bpm"):
        out[c] = out[c].astype(int)
    return out.set_index("variant").loc[order].reset_index()


def main(argv: list[str] | None = None) -> pd.DataFrame:
    parser = argparse.ArgumentParser(description="M06 DSP review (development subjects only)")
    parser.add_argument("--rgb", required=True, type=Path, help="folder with subjectN_rgb.csv")
    parser.add_argument("--ground-truth", required=True, type=Path)
    parser.add_argument("--split", type=Path, default=Path("docs/validation/M05/subject_split.csv"))
    parser.add_argument("--out", type=Path, default=Path("docs/validation/M06"))
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)

    results = run(args.rgb, args.ground_truth, development_subjects(args.split), args.split)
    results.to_csv(args.out / "dsp_review_development.csv", index=False)
    table = summary(results)
    with pd.option_context("display.width", 200):
        print(table.round(2).to_string(index=False))
    return table


if __name__ == "__main__":
    main()
