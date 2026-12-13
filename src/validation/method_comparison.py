"""M09 - Comparisons: GREEN, CHROM and POS on identical subjects and windows.

Work-plan task M09: "Evaluate GREEN, CHROM and POS on identical subjects/
windows; use paired comparisons where appropriate. Do not rank methods from
one subject."

Design
    * Identical subjects: the eligible DEVELOPMENT subjects (M05). Held-out
      subjects are refused: the method choice must not use them.
    * Identical window: 0-40 s on the video frame-rate grid (as A2).
    * Identical processing after the colour combination: each method gives one
      pulse signal per ROI; the three ROI signals are combined, then the same
      band-pass (0.7-3.5 Hz) and FFT peak are used for every method.
    * Two processing settings, so the ranking is not tied to one setting:
        A2   ROI average as in A2, 1.5 BPM FFT bins (frozen baseline)
        M06  z-score per ROI + 0.1 BPM FFT bins (changes proposed in M06)
    * Paired comparisons: per-subject absolute errors of two methods on the
      same subject; Wilcoxon signed-rank test (Holm-corrected for 3 pairs),
      paired bootstrap 95 % CI of the MAE difference, wins/ties/losses.
    * Not from one subject: all subjects are used, and a leave-one-subject-out
      check reports whether the MAE ranking changes when any single subject is
      removed.

Methods
    GREEN  green channel of each ROI / its mean - 1 (A2, Verkruysse et al. 2008)
    CHROM  de Haan & Jeanne 2013: per 1.6 s window, channels / window mean,
           X = 3R - 2G, Y = 1.5R + G - 1.5B, both band-passed,
           S = X - (std X / std Y) Y, Hann overlap-add
    POS    Wang et al. 2017 (Algorithm 1): per 1.6 s sliding window,
           channels / window mean, S1 = G - B, S2 = -2R + G + B,
           h = S1 + (std S1 / std S2) S2, zero mean, overlap-add

Uses, from the same folder: reference_audit.py (M02), reference_hr.py (M04),
dsp_review.py (M06).

Run from the repository root:
    python src/validation/method_comparison.py --rgb <local RGB_Features folder> \
        --ground-truth Working_Data/DATASET_2

Outputs (default folder docs/validation/M09/):
    method_errors_development.csv       one row per subject x method x setting
    method_metrics_development.csv      MAE, RMSE, ... per method and setting
    paired_comparisons_development.csv  paired tests per method pair and setting
    fig_paired_errors_development.png
"""

from __future__ import annotations

import argparse
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from scipy.signal import butter, sosfiltfilt

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dsp_review import (
    BAND_HZ,
    REGIONS,
    bandpass,
    reference_with_resolution,
    select_bpm,
    spectrum,
)
from reference_audit import find_reference_files, read_reference
from reference_hr import WINDOW_S

METHODS = ("GREEN", "CHROM", "POS")
SETTINGS = {"A2": {"combine": "mean", "resolution_bpm": None},
            "M06": {"combine": "zscore", "resolution_bpm": 0.1}}
WINDOW_SEC = 1.6        # CHROM / POS window length (de Haan 2013, Wang 2017)
SEED = 19
N_BOOT = 10000


# ---------------------------------------------------------------- rPPG methods
def green(rgb: np.ndarray, fs: float) -> np.ndarray:
    g = rgb[:, 1]
    return g / g.mean() - 1


def chrom(rgb: np.ndarray, fs: float) -> np.ndarray:
    n = len(rgb)
    w = int(np.ceil(WINDOW_SEC * fs))
    w += w % 2                                    # even length for 50 % overlap
    half = w // 2
    sos = butter(3, BAND_HZ, btype="bandpass", fs=fs, output="sos")
    out = np.zeros(n)
    hann = np.hanning(w)
    for start in range(0, n - w + 1, half):
        c = rgb[start:start + w] / rgb[start:start + w].mean(axis=0)
        x = 3 * c[:, 0] - 2 * c[:, 1]
        y = 1.5 * c[:, 0] + c[:, 1] - 1.5 * c[:, 2]
        xf, yf = sosfiltfilt(sos, x), sosfiltfilt(sos, y)
        s = xf - (np.std(xf) / np.std(yf)) * yf
        out[start:start + w] += s * hann
    return out


def pos(rgb: np.ndarray, fs: float) -> np.ndarray:
    n = len(rgb)
    w = int(np.ceil(WINDOW_SEC * fs))
    proj = np.array([[0, 1, -1], [-2, 1, 1]])
    out = np.zeros(n)
    for end in range(w, n + 1):
        c = rgb[end - w:end] / rgb[end - w:end].mean(axis=0)
        s = proj @ c.T
        h = s[0] + (np.std(s[0]) / np.std(s[1])) * s[1]
        out[end - w:end] += h - h.mean()
    return out


METHOD_FUNCS = {"GREEN": green, "CHROM": chrom, "POS": pos}


def roi_rgb(rgb: pd.DataFrame, fs: float) -> dict[str, np.ndarray]:
    """RGB of each ROI on the 0-40 s grid (frames x 3)."""
    t = rgb.timestamp.to_numpy()
    grid = np.arange(int(WINDOW_S * fs)) / fs
    return {r: np.column_stack([np.interp(grid, t, rgb[f"{r}_{c}"].to_numpy()) for c in "rgb"])
            for r in REGIONS}


def pulse(rgb: pd.DataFrame, fs: float, method: str, combine: str = "mean") -> np.ndarray:
    """Method applied to each ROI, then the ROI signals are combined."""
    sig = np.array([METHOD_FUNCS[method](c, fs) for c in roi_rgb(rgb, fs).values()])
    if combine == "zscore":
        sig = (sig - sig.mean(axis=1, keepdims=True)) / sig.std(axis=1, keepdims=True)
    elif combine != "mean":
        raise ValueError(combine)
    return sig.mean(axis=0)


def estimate(rgb: pd.DataFrame, fs: float, method: str, setting: str) -> float:
    cfg = SETTINGS[setting]
    x = bandpass(pulse(rgb, fs, method, cfg["combine"]), fs)
    return select_bpm(*spectrum(x, fs, cfg["resolution_bpm"]))


# ---------------------------------------------------------------- run
def development_subjects(split_file: Path) -> list[str]:
    t = pd.read_csv(split_file)
    return list(t[(t.split == "development") & t.eligible].subject)


def run(rgb_dir: Path, gt_root: Path, subjects: list[str], split_file: Path) -> pd.DataFrame:
    split = pd.read_csv(split_file).set_index("subject")
    held = [s for s in subjects if split.loc[s, "split"] != "development"]
    if held:
        raise ValueError(f"M09 is development-only; refused held-out subjects: {held}")
    files = find_reference_files(gt_root)
    rows = []
    for s in subjects:
        rgb = pd.read_csv(Path(rgb_dir) / f"{s}_rgb.csv")
        fs = 1 / np.median(np.diff(rgb.timestamp))
        ppg, _, time = read_reference(files[s])
        for setting, cfg in SETTINGS.items():
            ref = reference_with_resolution(time, ppg, fs, cfg["resolution_bpm"])
            for m in METHODS:
                est = estimate(rgb, fs, m, setting)
                rows.append({"subject": s, "setting": setting, "method": m, "fs_hz": fs,
                             "reference_bpm": ref, "video_bpm": est, "error_bpm": est - ref,
                             "absolute_error_bpm": abs(est - ref)})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- statistics
def metrics(errors: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (setting, m), g in errors.groupby(["setting", "method"], sort=False):
        e = g.error_bpm.to_numpy()
        rows.append({"setting": setting, "method": m, "n": len(e),
                     "mae_bpm": np.mean(np.abs(e)), "rmse_bpm": np.sqrt(np.mean(e ** 2)),
                     "median_ae_bpm": np.median(np.abs(e)), "bias_bpm": np.mean(e),
                     "within_5_bpm": int(np.sum(np.abs(e) <= 5)), "within_10_bpm": int(np.sum(np.abs(e) <= 10)),
                     "errors_over_10_bpm": int(np.sum(np.abs(e) > 10))})
    return pd.DataFrame(rows)


def holm(p: list[float]) -> list[float]:
    order = np.argsort(p)
    adj = np.empty(len(p))
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(p) - rank) * p[i]))
        adj[i] = running
    return list(adj)


def paired(errors: pd.DataFrame, tie_bpm: float = 1.51) -> pd.DataFrame:
    """Paired comparison of absolute errors for every method pair.

    A subject is a tie when the two absolute errors differ by at most one FFT
    bin of the 40 s window (60 * fs / N = 1.500-1.501 BPM for these frame
    rates; 1.51 avoids counting a one-bin difference as a win)."""
    rng = np.random.default_rng(SEED)
    rows = []
    for setting, g in errors.groupby("setting", sort=False):
        wide = g.pivot(index="subject", columns="method", values="absolute_error_bpm")
        block = []
        for a, b in combinations(METHODS, 2):
            d = (wide[a] - wide[b]).to_numpy()          # > 0: method a worse
            boot = np.array([d[rng.integers(0, len(d), len(d))].mean() for _ in range(N_BOOT)])
            nonzero = d[d != 0]
            p = stats.wilcoxon(nonzero).pvalue if nonzero.size >= 1 else 1.0
            block.append({"setting": setting, "method_a": a, "method_b": b, "n": len(d),
                          "mae_a_bpm": wide[a].mean(), "mae_b_bpm": wide[b].mean(),
                          "mae_difference_bpm": d.mean(),
                          "ci95_low_bpm": np.percentile(boot, 2.5), "ci95_high_bpm": np.percentile(boot, 97.5),
                          "a_better": int(np.sum(d < -tie_bpm)), "ties": int(np.sum(np.abs(d) <= tie_bpm)),
                          "b_better": int(np.sum(d > tie_bpm)), "wilcoxon_p": p})
        for row, adj in zip(block, holm([r["wilcoxon_p"] for r in block])):
            row["wilcoxon_p_holm"] = adj
        rows += block
    return pd.DataFrame(rows)


def leave_one_out(errors: pd.DataFrame) -> pd.DataFrame:
    """Does the MAE ranking change if any one subject is removed?"""
    rows = []
    for setting, g in errors.groupby("setting", sort=False):
        wide = g.pivot(index="subject", columns="method", values="absolute_error_bpm")[list(METHODS)]
        full = tuple(wide.mean().sort_values().index)
        changed = [s for s in wide.index if tuple(wide.drop(index=s).mean().sort_values().index) != full]
        rows.append({"setting": setting, "ranking_all_subjects": " < ".join(full),
                     "subjects_that_change_ranking": ";".join(changed), "n_changes": len(changed)})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- figure
def plot(errors: pd.DataFrame, path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.edgecolor": "#bbbbbb", "axes.grid": True, "grid.color": "#eeeeee",
                         "axes.axisbelow": True})
    fig, axes = plt.subplots(1, 2, figsize=(9, 4), sharey=True)
    x = np.arange(len(METHODS))
    for ax, setting in zip(axes, SETTINGS):
        wide = errors[errors.setting == setting].pivot(index="subject", columns="method",
                                                       values="absolute_error_bpm")[list(METHODS)]
        for _, row in wide.iterrows():
            ax.plot(x, row.to_numpy(), "-", color="#c9d6e3", lw=0.8, zorder=1)
        for i, m in enumerate(METHODS):
            ax.plot(np.full(len(wide), x[i]), wide[m], "o", ms=4, color="#257de0", alpha=0.7, zorder=2)
            ax.plot([x[i] - 0.22, x[i] + 0.22], [wide[m].median()] * 2, color="#f47230", lw=2, zorder=3)
        ax.set_xticks(x, METHODS)
        ax.set_title(f"{setting} processing (n = {len(wide)} development subjects)", fontsize=9, loc="left")
        ax.axhline(5, color="#8a8a8a", lw=1, ls="--")
    axes[0].set_ylabel("Absolute error (BPM)")
    axes[0].plot([], [], "-", color="#c9d6e3", label="same subject")
    axes[0].plot([], [], "-", color="#f47230", lw=2, label="median")
    axes[0].plot([], [], "--", color="#8a8a8a", label="5 BPM")
    axes[0].legend(fontsize=7.5, frameon=False, loc="upper right")
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


# ---------------------------------------------------------------- main
def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="M09 method comparison (development subjects only)")
    parser.add_argument("--rgb", required=True, type=Path)
    parser.add_argument("--ground-truth", required=True, type=Path)
    parser.add_argument("--split", type=Path, default=Path("docs/validation/M05/subject_split.csv"))
    parser.add_argument("--out", type=Path, default=Path("docs/validation/M09"))
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)

    errors = run(args.rgb, args.ground_truth, development_subjects(args.split), args.split)
    m, p, loo = metrics(errors), paired(errors), leave_one_out(errors)
    errors.to_csv(args.out / "method_errors_development.csv", index=False)
    m.to_csv(args.out / "method_metrics_development.csv", index=False)
    p.merge(loo, on="setting").to_csv(args.out / "paired_comparisons_development.csv", index=False)
    plot(errors, args.out / "fig_paired_errors_development.png")
    with pd.option_context("display.width", 220, "display.max_columns", 30):
        print(m.round(2).to_string(index=False)); print(p.round(3).to_string(index=False)); print(loo.to_string(index=False))


if __name__ == "__main__":
    main()
