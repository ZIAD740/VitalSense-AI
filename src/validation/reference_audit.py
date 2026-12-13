"""M02 - Reference audit (UBFC-rPPG DATASET_2 ground truth).

Work-plan task M02: "Read ground_truth.txt (PPG, HR, timestamps). Check NaN,
ties, gaps and sampling rates for every subject. Produce reproducible QC table."

Each ground_truth.txt has three rows (dataset README):
    row 1: contact PPG signal
    row 2: heart rate reported by the pulse oximeter (BPM)
    row 3: timestamps (seconds)

The audit only READS the files. It reports facts; decisions about what to do
with a flagged subject belong to M03 (timestamps) and M05 (eligibility).

Run from the repository root:
    python src/validation/reference_audit.py --ground-truth Working_Data/DATASET_2

<folder> may be the original dataset folder (DATASET_2/subjectN/ground_truth.txt)
or the A2 evidence bundle folder (Ground_Truth/subjectN.txt).

Outputs (default folder docs/validation/M02/):
    reference_qc.csv              QC table, one row per subject
    fig_timestamp_intervals.png   largest interval and ties per subject
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd

# ---------------------------------------------------------------- settings
WINDOW_S = 40.0          # nominal analysis window used by the project (0-40 s)
GAP_FLAG_S = 0.25        # ~ shortest beat period in the 0.7-3.5 Hz band (1/3.5 Hz)
HR_PLAUSIBLE = (30.0, 220.0)
FLAT_RUN_FLAG = 10       # identical consecutive PPG samples (~0.33 s at 30 Hz)

SUBJECT_RE = re.compile(r"subject(\d+)", re.IGNORECASE)


# ---------------------------------------------------------------- reading
def find_reference_files(root: Path) -> dict[str, Path]:
    """Map 'subjectN' -> file, for both supported folder layouts.

    Raises if a subject appears twice, so that pairing errors are never silent.
    """
    root = Path(root)
    if not root.exists():
        raise FileNotFoundError(f"Folder not found: {root}")
    found: dict[str, Path] = {}
    for path in sorted(root.rglob("*.txt")):
        name = path.parent.name if path.name == "ground_truth.txt" else path.stem
        match = SUBJECT_RE.fullmatch(name)
        if match is None:
            continue
        sid = f"subject{int(match.group(1))}"
        if sid in found:
            raise ValueError(f"Duplicate reference for {sid}: {found[sid]} and {path}")
        found[sid] = path
    if not found:
        raise FileNotFoundError(f"No ground_truth files found under {root}")
    return dict(sorted(found.items(), key=lambda kv: int(kv[0][7:])))


def read_reference(path: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (ppg, hr, time). Raises ValueError if the file is not 3 rows."""
    data = np.loadtxt(path, dtype=float, ndmin=2)
    if data.shape[0] != 3:
        raise ValueError(f"{path.name}: expected 3 rows (PPG, HR, time), got {data.shape[0]}")
    return data[0], data[1], data[2]


# ---------------------------------------------------------------- checks
def tie_runs(time: np.ndarray) -> list[tuple[int, int]]:
    """Runs of >= 2 consecutive samples with the same timestamp (first, last index)."""
    runs, i, equal = [], 0, np.diff(time) == 0
    while i < equal.size:
        if equal[i]:
            j = i
            while j + 1 < equal.size and equal[j + 1]:
                j += 1
            runs.append((i, j + 1))
            i = j + 1
        else:
            i += 1
    return runs


def longest_flat_run(values: np.ndarray) -> int:
    """Longest run of identical consecutive values (flat line / saturation)."""
    values = values[np.isfinite(values)]
    if values.size == 0:
        return 0
    edges = np.r_[-1, np.flatnonzero(np.diff(values) != 0), values.size - 1]
    return int(np.diff(edges).max())


def audit_subject(subject: str, ppg: np.ndarray, hr: np.ndarray, time: np.ndarray) -> dict:
    rel = time - time[0]
    dt = np.diff(time)
    in_win = rel[:-1] < WINDOW_S            # interval starts inside 0-40 s
    runs = tie_runs(time)
    gaps = dt > GAP_FLAG_S
    lo, hi = HR_PLAUSIBLE
    hr_bad = np.isfinite(hr) & ((hr < lo) | (hr > hi))
    duration = float(rel[-1])

    row = {
        "subject": subject,
        "samples": int(time.size),
        "rows_equal_length": bool(ppg.size == hr.size == time.size),
        # --- NaN ---------------------------------------------------------
        "ppg_nan": int(np.sum(~np.isfinite(ppg))),
        "hr_nan": int(np.sum(~np.isfinite(hr))),
        "time_nan": int(np.sum(~np.isfinite(time))),
        # --- sampling rate -----------------------------------------------
        "duration_s": round(duration, 3),
        "sampling_rate_hz": (time.size - 1) / duration if duration > 0 else np.nan,
        "median_interval_ms": 1000 * float(np.median(dt)),
        "min_interval_ms": 1000 * float(dt.min()),
        "max_interval_ms": 1000 * float(dt.max()),
        "covers_40s": bool(duration >= WINDOW_S),
        # --- ties --------------------------------------------------------
        "n_ties": int(np.sum(dt == 0)),
        "longest_tie_run": max((b - a + 1 for a, b in runs), default=0),
        "tie_times_s": ";".join(f"{rel[a]:.3f}" for a, _ in runs),
        "ties_in_window": int(np.sum((dt == 0) & in_win)),
        "n_backward": int(np.sum(dt < 0)),
        "strictly_increasing": bool(np.all(dt > 0)),
        # --- gaps --------------------------------------------------------
        "n_gaps_over_250ms": int(gaps.sum()),
        "gaps_in_window": int(np.sum(gaps & in_win)),
        "max_interval_in_window_ms": 1000 * float(dt[in_win].max()),
        # --- extra quality checks -----------------------------------------
        "hr_min": float(np.nanmin(hr)),
        "hr_max": float(np.nanmax(hr)),
        "hr_dropouts": int(hr_bad.sum()),
        "hr_dropouts_in_window": int(np.sum(hr_bad & (rel < WINDOW_S))),
        "ppg_longest_flat_run": longest_flat_run(ppg),
    }

    flags = []
    if not row["rows_equal_length"]:
        flags.append("UNEQUAL_ROWS")
    if row["ppg_nan"] or row["hr_nan"] or row["time_nan"]:
        flags.append("NAN")
    if row["n_ties"]:
        flags.append("TIES_IN_WINDOW" if row["ties_in_window"] else "TIES_OUTSIDE_WINDOW")
    if row["n_backward"]:
        flags.append("BACKWARD_TIME")
    if row["gaps_in_window"]:
        flags.append("GAP_IN_WINDOW")
    if not row["covers_40s"]:
        flags.append("SHORTER_THAN_40S")
    if row["hr_dropouts"]:
        flags.append("HR_DROPOUTS")
    if row["ppg_longest_flat_run"] >= FLAT_RUN_FLAG:
        flags.append("PPG_FLAT_RUN")
    row["qc_flags"] = ";".join(flags) or "OK"
    # A2 rule (reproduces the A2 "Invalid reference data" failures):
    row["a2_rule_pass"] = bool(row["strictly_increasing"] and "NAN" not in flags)
    return row


def audit_folder(root: Path) -> pd.DataFrame:
    rows = []
    for subject, path in find_reference_files(root).items():
        ppg, hr, time = read_reference(path)
        rows.append(audit_subject(subject, ppg, hr, time))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- figure
def plot_intervals(qc: pd.DataFrame, path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.edgecolor": "#bbbbbb", "axes.grid": True, "grid.color": "#eeeeee",
                         "axes.axisbelow": True})
    x = np.arange(len(qc))
    fig, ax = plt.subplots(figsize=(10, 3.2))
    ax.bar(x, qc.max_interval_ms, width=.6, color="#b6d5f8", label="Largest interval, whole file")
    ax.bar(x, qc.max_interval_in_window_ms, width=.6, color="#257de0", label="Largest interval, 0–40 s")
    inside = (qc.ties_in_window > 0).to_numpy()
    outside = ((qc.n_ties > 0) & (qc.ties_in_window == 0)).to_numpy()
    ax.plot(x[outside], np.full(outside.sum(), 1080), "v", ms=6, color="#8a8a8a",
            label="Tie outside 0–40 s only")
    ax.plot(x[inside], np.full(inside.sum(), 1080), "v", ms=6, color="#f47230", label="Tie inside 0–40 s")
    ax.axhline(GAP_FLAG_S * 1000, color="#8a8a8a", lw=1, ls="--")
    ax.text(-0.9, GAP_FLAG_S * 1000 + 15, "gap flag 250 ms", fontsize=7, color="#555")
    ax.set_xticks(x, [s.replace("subject", "") for s in qc.subject], fontsize=7)
    ax.set_xlabel("Subject")
    ax.set_ylabel("Reference interval (ms)")
    ax.set_ylim(0, 1150)
    ax.set_xlim(-1, len(qc))
    ax.legend(fontsize=7.5, ncol=4, frameon=False, loc="upper left", bbox_to_anchor=(0, 1.16))
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


# ---------------------------------------------------------------- main
def main(argv: list[str] | None = None) -> pd.DataFrame:
    parser = argparse.ArgumentParser(description="M02 reference audit")
    parser.add_argument("--ground-truth", required=True, type=Path)
    parser.add_argument("--out", type=Path, default=Path("docs/validation/M02"))
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)

    qc = audit_folder(args.ground_truth)
    qc.to_csv(args.out / "reference_qc.csv", index=False)
    plot_intervals(qc, args.out / "fig_timestamp_intervals.png")
    print(f"M02: {len(qc)} subjects | NaN: {int((qc.ppg_nan + qc.hr_nan + qc.time_nan).sum())} | "
          f"subjects with ties: {int((qc.n_ties > 0).sum())} | A2 rule pass: {int(qc.a2_rule_pass.sum())}")
    return qc


if __name__ == "__main__":
    main()
