"""M07 - Error analysis of video heart-rate estimates against the reference.

Work-plan task M07: "Calculate MAE, RMSE, median absolute error, bias and
correlation where useful, with sample counts. Produce scatter and Bland-Altman
plots and limits of agreement, noting assumptions and limitations."

Inputs
    --reference    docs/validation/M04/reference_hr.csv   (M04 reference)
    --split        docs/validation/M05/subject_split.csv  (M05 eligibility + split)
    --predictions  video estimates, one row per subject, columns:
                   subject, status, heart_rate_bpm
                   (checked by protocol.check_predictions: no reference columns)
    or
    --a2-hr-results  the A2 hr_results.csv; only its video columns are used
                   (the reference columns are dropped before pairing).

Only eligible subjects (M05) with a valid reference (M04) and a successful
video estimate are paired. Missing estimates are counted, not scored (their
effect on coverage is M08).

Run from the repository root, e.g.:
    python src/validation/error_analysis.py --a2-hr-results <path>/hr_results.csv

Outputs (default folder docs/validation/M07/):
    error_metrics.csv      metrics with sample counts: all / development / heldout
    fig_scatter.png        estimate vs. reference
    fig_bland_altman.png   difference vs. mean with limits of agreement
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
from protocol import check_predictions

R1_TARGET_BPM = 5.0                  # requirement R1: MAE <= 5 BPM
SUCCESS = {"success", "valid"}       # video status values that carry an estimate


# ---------------------------------------------------------------- inputs
def predictions_from_a2(hr_results: Path) -> pd.DataFrame:
    """Keep only the video side of the A2 results (no reference columns)."""
    a2 = pd.read_csv(hr_results)
    return pd.DataFrame({"subject": a2.subject,
                         "status": a2.status,
                         "heart_rate_bpm": a2.estimated_bpm})


def pair(predictions: pd.DataFrame, reference: pd.DataFrame, split: pd.DataFrame) -> pd.DataFrame:
    """Join video estimates with the reference for eligible subjects."""
    check_predictions(predictions)
    ref = reference[["subject", "status", "reference_bpm"]].rename(columns={"status": "reference_status"})
    t = split[["subject", "eligible", "split"]].merge(ref, on="subject", how="left")
    t = t[t.eligible & (t.reference_status == "valid")]
    t = t.merge(predictions, on="subject", how="left")
    t["scored"] = t.status.isin(SUCCESS) & np.isfinite(t.heart_rate_bpm.astype(float))
    t = t[t.scored].copy()
    t["error_bpm"] = t.heart_rate_bpm - t.reference_bpm          # video - reference
    t["absolute_error_bpm"] = t.error_bpm.abs()
    t["mean_bpm"] = (t.heart_rate_bpm + t.reference_bpm) / 2
    return t[["subject", "split", "reference_bpm", "heart_rate_bpm", "error_bpm",
              "absolute_error_bpm", "mean_bpm"]].reset_index(drop=True)


# ---------------------------------------------------------------- metrics
def metrics(p: pd.DataFrame, group: str) -> dict:
    n = len(p)
    d = p.error_bpm.to_numpy()
    out = {"group": group, "n": n}
    if n == 0:
        return out
    sd = float(np.std(d, ddof=1)) if n > 1 else np.nan
    bias = float(np.mean(d))
    out.update({
        "mae_bpm": float(np.mean(np.abs(d))),
        "rmse_bpm": float(np.sqrt(np.mean(d ** 2))),
        "median_ae_bpm": float(np.median(np.abs(d))),
        "bias_bpm": bias,
        "sd_bpm": sd,
        "loa_lower_bpm": bias - 1.96 * sd,
        "loa_upper_bpm": bias + 1.96 * sd,
        # approximate 95 % CI half-width of each limit (Bland & Altman 1999)
        "loa_ci_halfwidth_bpm": float(stats.t.ppf(0.975, n - 1) * np.sqrt(3 * sd ** 2 / n)) if n > 2 else np.nan,
        "within_5_bpm": int(np.sum(np.abs(d) <= 5)),
        "within_10_bpm": int(np.sum(np.abs(d) <= 10)),
        "pearson_r": float(stats.pearsonr(p.reference_bpm, p.heart_rate_bpm)[0]) if n > 2 else np.nan,
        # assumption checks for the limits of agreement
        "shapiro_p": float(stats.shapiro(d).pvalue) if n >= 3 and sd > 0 else np.nan,
        "proportional_bias_slope": float(stats.linregress(p.mean_bpm, d).slope) if n > 2 else np.nan,
        "proportional_bias_p": float(stats.linregress(p.mean_bpm, d).pvalue) if n > 2 else np.nan,
        "r1_target_bpm": R1_TARGET_BPM,
        "r1_met": bool(np.mean(np.abs(d)) <= R1_TARGET_BPM),
    })
    return out


def metrics_table(p: pd.DataFrame) -> pd.DataFrame:
    rows = [metrics(p, "all")]
    rows += [metrics(p[p.split == s], s) for s in ("development", "heldout")]
    return pd.DataFrame(rows)


def half_frequency_cases(p: pd.DataFrame, tolerance_bpm: float = 6.0) -> pd.DataFrame:
    """Large under-estimates where twice the estimate is close to the reference."""
    big = p[p.error_bpm < -10].copy()
    big["twice_estimate_minus_reference_bpm"] = 2 * big.heart_rate_bpm - big.reference_bpm
    big["near_half_frequency"] = big.twice_estimate_minus_reference_bpm.abs() <= tolerance_bpm
    return big


# ---------------------------------------------------------------- figures
def _style():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.edgecolor": "#bbbbbb", "axes.grid": True, "grid.color": "#eeeeee",
                         "axes.axisbelow": True})
    return plt


MARKERS = {"development": ("o", "#257de0", "Development"), "heldout": ("s", "#f47230", "Held-out")}


def plot_scatter(p: pd.DataFrame, path: Path, title: str) -> None:
    plt = _style()
    lo, hi = 35, 140
    fig, ax = plt.subplots(figsize=(5.2, 5.0))
    x = np.array([lo, hi])
    ax.fill_between(x, x - 5, x + 5, color="#e8f1fc", label="±5 BPM")
    ax.plot(x, x, color="#555555", lw=1, label="Identity (estimate = reference)")
    ax.plot(x, x / 2, color="#8a8a8a", lw=1, ls="--", label="Half of reference")
    for s, (m, c, lab) in MARKERS.items():
        q = p[p.split == s]
        ax.plot(q.reference_bpm, q.heart_rate_bpm, m, ms=6, color=c, mec="white", mew=0.8,
                label=f"{lab} (n={len(q)})")
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo - 15, hi)
    ax.set_xlabel("Reference heart rate, contact PPG (BPM)")
    ax.set_ylabel("Video estimate (BPM)")
    ax.set_title(title, fontsize=9, loc="left")
    ax.legend(fontsize=7.5, frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


def plot_bland_altman(p: pd.DataFrame, m: dict, path: Path, title: str) -> None:
    plt = _style()
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    for s, (mk, c, lab) in MARKERS.items():
        q = p[p.split == s]
        ax.plot(q.mean_bpm, q.error_bpm, mk, ms=6, color=c, mec="white", mew=0.8, label=f"{lab} (n={len(q)})")
    xmax = p.mean_bpm.max() + 4
    for y, txt, ls in ((m["bias_bpm"], "Bias", "-"), (m["loa_upper_bpm"], "+1.96 SD", "--"),
                       (m["loa_lower_bpm"], "−1.96 SD", "--")):
        ax.axhline(y, color="#555555", lw=1, ls=ls)
        ax.text(xmax, y + 1, f"{txt}: {y:.1f}", ha="right", fontsize=7.5, color="#333333")
    ax.axhline(0, color="#bbbbbb", lw=0.8)
    ax.set_xlabel("Mean of estimate and reference (BPM)")
    ax.set_ylabel("Estimate − reference (BPM)")
    ax.set_title(title, fontsize=9, loc="left", pad=22)
    ax.legend(fontsize=7.5, frameon=False, ncol=2, loc="lower left", bbox_to_anchor=(0, 1.0))
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


# ---------------------------------------------------------------- main
def main(argv: list[str] | None = None) -> pd.DataFrame:
    parser = argparse.ArgumentParser(description="M07 error analysis")
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--predictions", type=Path)
    src.add_argument("--a2-hr-results", type=Path)
    parser.add_argument("--reference", type=Path, default=Path("docs/validation/M04/reference_hr.csv"))
    parser.add_argument("--split", type=Path, default=Path("docs/validation/M05/subject_split.csv"))
    parser.add_argument("--label", default="A2 GREEN baseline")
    parser.add_argument("--out", type=Path, default=Path("docs/validation/M07"))
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)

    if args.a2_hr_results is not None:
        predictions = predictions_from_a2(args.a2_hr_results)
    else:
        predictions = pd.read_csv(args.predictions)

    p = pair(predictions, pd.read_csv(args.reference), pd.read_csv(args.split))
    table = metrics_table(p)
    table.to_csv(args.out / "error_metrics.csv", index=False)
    m = table.iloc[0].to_dict()
    plot_scatter(p, args.out / "fig_scatter.png", f"{args.label}: estimate vs. reference")
    plot_bland_altman(p, m, args.out / "fig_bland_altman.png", f"{args.label}: Bland–Altman")
    print(f"M07 ({args.label}): n={m['n']} | MAE {m['mae_bpm']:.2f} | RMSE {m['rmse_bpm']:.2f} | "
          f"median AE {m['median_ae_bpm']:.2f} | bias {m['bias_bpm']:.2f} | "
          f"LoA {m['loa_lower_bpm']:.1f} to {m['loa_upper_bpm']:.1f} | R1 met: {m['r1_met']}")
    return table


if __name__ == "__main__":
    main()
