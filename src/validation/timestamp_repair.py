"""M03 - Timestamp issues: review of the repeated-timestamp cases.

Work-plan task M03: "Review the nine repeated-timestamp cases in A2. Compare
strict rejection with documented collapse or spacing sensitivity rules.
Repair does not establish original clock accuracy; log rejected cases."

Uses, from the same folder: reference_audit.py (M02) to read the files and
find the ties, and reference_hr.py (M04) for the reference heart rate.

Rules compared for every subject that has a repeated timestamp:

  strict_file     A2 rule: any tie anywhere in the file -> reject.
  strict_window   Same rule, but only inside the 0-40 s analysis window.
  collapse        Samples sharing one timestamp are merged; their PPG values are
                  averaged. (Changes data: one sample fewer per tie.)
  spacing         Sample order is kept; the tied samples are spread evenly
                  between their nearest neighbours with strictly increasing
                  time. Rejected if: more than 2 samples share a time, the tie
                  touches the first/last sample, time goes backwards, or a
                  timestamp would move more than 150 ms. (A2 rule.)
  spacing_window  Spacing rule applied only to ties inside 0-40 s.

For each rule the log records accept/reject, the reason, the largest timestamp
change and the resulting reference heart rate, so the effect of each rule on
the reference can be compared.

Repaired timestamps are an assumption, not a measurement: they are for
sensitivity analysis only.

Run from the repository root:
    python src/validation/timestamp_repair.py --ground-truth Working_Data/DATASET_2

Output (default folder docs/validation/M03/):
    timestamp_repair_log.csv   one row per subject x rule
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_audit import find_reference_files, read_reference, tie_runs
from reference_hr import reference_bpm, window_indices

MAX_TIE_RUN = 2          # spacing rule: at most 2 samples may share a timestamp
MAX_SHIFT_S = 0.150      # spacing rule: largest allowed timestamp change
RULES = ["strict_file", "strict_window", "collapse", "spacing", "spacing_window"]

# A2 report, Appendix C, Table 17 (transcribed for comparison)
A2_TABLE17 = {
    "subject1": ("completed", 21.33, 106.55), "subject4": ("completed", 22.33, 111.04),
    "subject5": ("completed", 87.67, 100.54), "subject9": ("completed", 22.00, 115.56),
    "subject10": ("rejected", np.nan, np.nan), "subject18": ("completed", 21.00, 115.59),
    "subject37": ("completed", 20.00, 63.03), "subject46": ("rejected", np.nan, np.nan),
    "subject49": ("rejected", np.nan, np.nan),
}


# ---------------------------------------------------------------- repair rules
def collapse(time: np.ndarray, ppg: np.ndarray):
    """Merge samples with the same timestamp; average their PPG values."""
    if np.any(np.diff(time) < 0):
        return None, None, "BACKWARD_TIME"
    unique_t, inverse = np.unique(time, return_inverse=True)
    values = np.bincount(inverse, weights=ppg) / np.bincount(inverse)
    return unique_t, values, ""


def spacing(time: np.ndarray, only: slice | None = None):
    """Spread tied samples evenly between their neighbours (A2 rule).

    Returns (new_time, largest_shift_s, reason). new_time is None if rejected.
    ``only`` limits the repair to ties inside that index range.
    """
    if np.any(np.diff(time) < 0):
        return None, np.nan, "BACKWARD_TIME"
    runs = tie_runs(time)
    if only is not None:
        runs = [(a, b) for a, b in runs if a < only.stop]
    new = time.copy()
    largest = 0.0
    for first, last in runs:
        if last - first + 1 > MAX_TIE_RUN:
            return None, np.nan, "MORE_THAN_2_SAMPLES_SHARE_TIME"
        if first == 0 or last == time.size - 1:
            return None, np.nan, "TIE_AT_FIRST_OR_LAST_SAMPLE"
        grid = np.linspace(time[first - 1], time[last + 1], last - first + 3)[1:-1]
        largest = max(largest, float(np.max(np.abs(grid - time[first:last + 1]))))
        new[first:last + 1] = grid
    if largest > MAX_SHIFT_S:
        return None, largest, "SHIFT_OVER_150_MS"
    return new, largest, ""


# ---------------------------------------------------------------- review
def review_subject(subject: str, ppg: np.ndarray, time: np.ndarray) -> list[dict]:
    runs = tie_runs(time)
    rel = time - time[0]
    win = window_indices(time)
    fs = (time.size - 1) / (time[-1] - time[0])   # reference's own rate (see report)
    ties_in_window = any(a < win.stop for a, _ in runs)
    base = {
        "subject": subject,
        "tie_times_s": ";".join(f"{rel[a]:.3f}" for a, _ in runs),
        "samples_sharing_time": ";".join(str(b - a + 1) for a, b in runs),
        "tie_inside_0_40s": ties_in_window,
        "grid_rate_hz": fs,
    }
    rows = []

    def add(rule, accepted, reason="", shift=np.nan, t=None, v=None, changed=False):
        bpm = reference_bpm(t, v, fs) if accepted else np.nan
        rows.append({**base, "rule": rule, "result": "accepted" if accepted else "rejected",
                     "rejection_reason": reason, "data_changed": changed,
                     "max_time_shift_ms": shift * 1000, "reference_bpm": bpm})

    # strict rules: no data change
    strict_ok = bool(np.all(np.diff(time) > 0))
    add("strict_file", strict_ok, "" if strict_ok else "TIE_IN_FILE", 0.0, time, ppg)
    add("strict_window", not ties_in_window, "TIE_IN_0_40S" if ties_in_window else "", 0.0, time, ppg)
    # collapse
    ct, cv, why = collapse(time, ppg)
    add("collapse", ct is not None, why, 0.0, ct, cv, changed=True)
    # spacing (whole file, A2 rule) and spacing inside the window only
    st, shift, why = spacing(time)
    add("spacing", st is not None, why, shift, st, ppg, changed=True)
    st, shift, why = spacing(time, only=win)
    add("spacing_window", st is not None, why, shift, st, ppg, changed=ties_in_window)
    return rows


def review_folder(root: Path) -> pd.DataFrame:
    rows = []
    for subject, path in find_reference_files(root).items():
        ppg, _, time = read_reference(path)
        if tie_runs(time):
            rows += review_subject(subject, ppg, time)
    log = pd.DataFrame(rows)
    a2 = log.subject.map(A2_TABLE17)
    log["a2_table17_result"] = np.where(log.rule == "spacing", a2.str[0], "")
    log["a2_table17_shift_ms"] = np.where(log.rule == "spacing", a2.str[1], np.nan)
    log["a2_table17_bpm"] = np.where(log.rule == "spacing", a2.str[2], np.nan)
    return log


# ---------------------------------------------------------------- main
def main(argv: list[str] | None = None) -> pd.DataFrame:
    parser = argparse.ArgumentParser(description="M03 timestamp review")
    parser.add_argument("--ground-truth", required=True, type=Path)
    parser.add_argument("--out", type=Path, default=Path("docs/validation/M03"))
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)

    log = review_folder(args.ground_truth)
    log.to_csv(args.out / "timestamp_repair_log.csv", index=False)
    acc = log[log.result == "accepted"].groupby("rule").size().reindex(RULES, fill_value=0)
    print(f"M03: {log.subject.nunique()} subjects with ties | accepted per rule: {acc.to_dict()}")
    return log


if __name__ == "__main__":
    main()
