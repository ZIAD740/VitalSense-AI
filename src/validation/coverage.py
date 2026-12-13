"""M08 - Coverage: coverage over eligible attempts, failure types, errors,
rejection and the accuracy/coverage trade-off.

Work-plan task M08: "Calculate coverage over eligible attempts and distinguish
reference failure from video-engine failure. Report errors, rejection and
accuracy/coverage trade-offs to avoid hiding failures."
Requirement R2 (work plan p. 14): "coverage >= 90% of eligible attempts.
Report valid counts, failures and reference causes separately."

Engine evaluated: the A2 GREEN method (frozen baseline), run on the RGB
signals of every subject (method code from dsp_review.py, M06).

Uses, from the same folder: reference_audit.py (M02), reference_hr.py (M04),
dsp_review.py (M06).

Run from the repository root:
    python src/validation/coverage.py --rgb <local RGB_Features folder> \
        --ground-truth Working_Data/DATASET_2

Outputs (default folder docs/validation/M08/):
    coverage_by_subject.csv     one row per subject: failure category, estimate, error
    coverage_summary.csv        coverage and errors for all / development / heldout
    tradeoff_development.csv    accuracy vs. coverage when rejecting by peak strength
    fig_tradeoff_development.png
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dsp_review import BAND_HZ, REGIONS, bandpass, green_signal, spectrum
from reference_audit import find_reference_files, read_reference
from reference_hr import WINDOW_S, reference_bpm, window_problem

R2_TARGET = 0.90
R1_TARGET_BPM = 5.0


# ---------------------------------------------------------------- one attempt
def video_attempt(rgb_file: Path, min_peak_fraction: float | None = None) -> dict:
    """Run the A2 GREEN method on one subject's RGB file, video-only.

    status: success | video_failure | quality_rejected
    peak_power_fraction = largest in-band power / total in-band power (A2 indicator)
    """
    if not Path(rgb_file).is_file():
        return {"video_status": "video_failure", "video_error": "NO_RGB_FILE"}
    rgb = pd.read_csv(rgb_file)
    t = rgb.timestamp.to_numpy()
    if t.size < 2 or np.any(np.diff(t) <= 0):
        return {"video_status": "video_failure", "video_error": "BAD_VIDEO_TIMESTAMPS"}
    if t[-1] < WINDOW_S:
        return {"video_status": "video_failure", "video_error": "VIDEO_SHORTER_THAN_40S"}
    window = t <= WINDOW_S + np.median(np.diff(t))          # 0-40 s plus one sample
    green = rgb.loc[window, [f"{r}_g" for r in REGIONS]].to_numpy()
    if not np.isfinite(green).all():                       # A2 strict rule
        return {"video_status": "video_failure", "video_error": "MISSING_FACE_OR_ROI"}
    fs = 1 / np.median(np.diff(t))
    f, p = spectrum(bandpass(green_signal(rgb, fs), fs), fs)
    band = (f >= BAND_HZ[0]) & (f <= BAND_HZ[1])
    k = int(np.argmax(p[band]))
    out = {"video_bpm": float(f[band][k] * 60), "fs_hz": fs,
           "peak_power_fraction": float(p[band][k] / p[band].sum())}
    if min_peak_fraction is not None and out["peak_power_fraction"] < min_peak_fraction:
        out.update(video_status="quality_rejected", video_error="LOW_PEAK_POWER_FRACTION")
    else:
        out.update(video_status="success", video_error="")
    return out


# ---------------------------------------------------------------- all subjects
def by_subject(rgb_dir: Path, gt_root: Path, split_file: Path,
               min_peak_fraction: float | None = None) -> pd.DataFrame:
    files = find_reference_files(gt_root)
    split = pd.read_csv(split_file)
    rows = []
    for s, sp in zip(split.subject, split.split):
        ppg, _, time = read_reference(files[s])
        problem = window_problem(time, ppg)
        row = {"subject": s, "split": sp, "eligible": not problem}
        if problem:                                        # not an eligible attempt
            row.update(category="reference_failure", reference_cause=problem)
            rows.append(row)
            continue
        v = video_attempt(Path(rgb_dir) / f"{s}_rgb.csv", min_peak_fraction)
        row.update(v)
        row["category"] = {"success": "valid_estimate", "video_failure": "video_engine_failure",
                           "quality_rejected": "quality_rejection"}[v["video_status"]]
        row["reference_cause"] = ""
        if "fs_hz" in v:
            row["reference_bpm"] = reference_bpm(time, ppg, v["fs_hz"])
            row["error_bpm"] = v["video_bpm"] - row["reference_bpm"]
        rows.append(row)
    cols = ["subject", "split", "eligible", "category", "reference_cause", "video_status", "video_error",
            "video_bpm", "reference_bpm", "error_bpm", "peak_power_fraction", "fs_hz"]
    return pd.DataFrame(rows).reindex(columns=cols)


def summarize(t: pd.DataFrame) -> pd.DataFrame:
    """Coverage over eligible attempts and errors of the valid estimates."""
    out = []
    for group, q in (("all", t), ("development", t[t.split == "development"]),
                     ("heldout", t[t.split == "heldout"])):
        attempts = q[q.eligible]
        valid = attempts[attempts.category == "valid_estimate"]
        e = valid.error_bpm.to_numpy()
        out.append({
            "group": group,
            "subjects": len(q),
            "reference_failures": int((q.category == "reference_failure").sum()),
            "eligible_attempts": len(attempts),
            "video_engine_failures": int((attempts.category == "video_engine_failure").sum()),
            "quality_rejections": int((attempts.category == "quality_rejection").sum()),
            "valid_estimates": len(valid),
            "coverage": len(valid) / len(attempts) if len(attempts) else np.nan,
            "r2_met": bool(len(attempts) and len(valid) / len(attempts) >= R2_TARGET),
            "mae_bpm": float(np.mean(np.abs(e))) if e.size else np.nan,
            "rmse_bpm": float(np.sqrt(np.mean(e ** 2))) if e.size else np.nan,
            "median_ae_bpm": float(np.median(np.abs(e))) if e.size else np.nan,
            "bias_bpm": float(np.mean(e)) if e.size else np.nan,
            "within_5_bpm": int(np.sum(np.abs(e) <= 5)),
            "within_10_bpm": int(np.sum(np.abs(e) <= 10)),
            "r1_met": bool(e.size and np.mean(np.abs(e)) <= R1_TARGET_BPM),
        })
    return pd.DataFrame(out)


def tradeoff(t: pd.DataFrame) -> pd.DataFrame:
    """Accuracy vs. coverage on DEVELOPMENT subjects when estimates with the
    lowest peak power fraction are rejected first (video-only indicator)."""
    d = t[(t.split == "development") & t.eligible & t.peak_power_fraction.notna()]
    d = d.sort_values("peak_power_fraction", ascending=False).reset_index(drop=True)
    rows = []
    for k in range(len(d), 0, -1):
        kept = d.iloc[:k]
        a = kept.error_bpm.abs()
        rows.append({"kept": k, "eligible_attempts": len(d), "coverage": k / len(d),
                     "min_peak_power_fraction": float(kept.peak_power_fraction.min()),
                     "mae_bpm": float(a.mean()), "median_ae_bpm": float(a.median()),
                     "errors_over_10_bpm": int((a > 10).sum())})
    return pd.DataFrame(rows)


def plot_tradeoff(tr: pd.DataFrame, path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.edgecolor": "#bbbbbb", "axes.grid": True, "grid.color": "#eeeeee",
                         "axes.axisbelow": True})
    fig, ax = plt.subplots(figsize=(6.2, 3.9))
    ax.axhspan(0, R1_TARGET_BPM, color="#e8f1fc")
    ax.axvline(R2_TARGET * 100, color="#8a8a8a", lw=1, ls="--")
    ax.plot(tr.coverage * 100, tr.mae_bpm, "-o", color="#257de0", ms=4, lw=1.5)
    ax.text(R2_TARGET * 100 + 1, 1.0, "R2: coverage\n≥ 90 %", ha="left", fontsize=7.5, color="#555")
    ax.text(2, R1_TARGET_BPM - 1.6, "R1: MAE ≤ 5 BPM", fontsize=7.5, color="#555")
    ax.set_xlim(0, 102)
    ax.set_ylim(0, None)
    ax.set_xlabel("Coverage of eligible attempts (%)")
    ax.set_ylabel("MAE of kept estimates (BPM)")
    ax.set_title("A2 GREEN, development subjects: rejecting lowest peak power fraction first",
                 fontsize=8.5, loc="left")
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


# ---------------------------------------------------------------- main
def main(argv: list[str] | None = None) -> pd.DataFrame:
    parser = argparse.ArgumentParser(description="M08 coverage")
    parser.add_argument("--rgb", required=True, type=Path)
    parser.add_argument("--ground-truth", required=True, type=Path)
    parser.add_argument("--split", type=Path, default=Path("docs/validation/M05/subject_split.csv"))
    parser.add_argument("--min-peak-fraction", type=float, default=None,
                        help="optional quality gate (default: none, as in A2)")
    parser.add_argument("--out", type=Path, default=Path("docs/validation/M08"))
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)

    t = by_subject(args.rgb, args.ground_truth, args.split, args.min_peak_fraction)
    s = summarize(t)
    tr = tradeoff(t)
    t.to_csv(args.out / "coverage_by_subject.csv", index=False)
    s.to_csv(args.out / "coverage_summary.csv", index=False)
    tr.to_csv(args.out / "tradeoff_development.csv", index=False)
    plot_tradeoff(tr, args.out / "fig_tradeoff_development.png")
    with pd.option_context("display.width", 220):
        print(s.round(3).to_string(index=False))
    return s


if __name__ == "__main__":
    main()
