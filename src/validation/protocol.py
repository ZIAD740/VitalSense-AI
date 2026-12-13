"""M05 - Evaluation protocol: eligibility, window, exclusions, subject split
and reference-leakage guard.

Work-plan task M05: "Predefine eligibility, window and exclusions. Allocate
development and held-out subjects by ID. Prevent reference leakage into video
BPM selection."

Everything here is decided from the reference files only. No video estimate
and no video error is used.

Uses, from the same folder: reference_audit.py (M02) to read the files and
reference_hr.py (M04) for the reference window rule.

Run from the repository root:
    python src/validation/protocol.py --ground-truth Working_Data/DATASET_2

Output (default folder docs/validation/M05/):
    subject_split.csv   one row per subject: eligibility, exclusion reason,
                        stratum and split (development / heldout)
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_audit import find_reference_files, read_reference
from reference_hr import window_problem

SEED = 19                 # team seed (also used in A2)
HELDOUT_FRACTION = 1 / 3
LOW_FPS_HZ = 26.0         # separates the ~23 Hz recordings from the ~30 Hz ones
FORBIDDEN_COLUMNS = ("reference", "ppg", "sensor", "ground_truth", "gt_")


# ---------------------------------------------------------------- eligibility
def eligibility(gt_root: Path) -> pd.DataFrame:
    """A subject is eligible if its 0-40 s reference window is valid (M04)."""
    rows = []
    for subject, path in find_reference_files(gt_root).items():
        ppg, _, time = read_reference(path)
        problem = window_problem(time, ppg)
        rate = (time.size - 1) / (time[-1] - time[0])
        rows.append({
            "subject": subject,
            "eligible": not problem,
            "exclusion_reason": f"REFERENCE_FAILURE:{problem}" if problem else "",
            "stratum": ("fps23" if rate < LOW_FPS_HZ else "fps30")
                       + ("_reference_ok" if not problem else "_reference_unusable"),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- split
def allocate(table: pd.DataFrame, seed: int = SEED,
             heldout_fraction: float = HELDOUT_FRACTION) -> pd.DataFrame:
    """Split subject IDs into development / heldout.

    All subjects are split, eligible or not. Inside each stratum (sorted by
    subject number) a seeded random permutation is drawn and
    round(fraction x n) subjects go to heldout.
    """
    rng = np.random.default_rng(seed)
    held = set()
    for stratum in sorted(table.stratum.unique()):
        members = sorted(table.loc[table.stratum == stratum, "subject"], key=lambda s: int(s[7:]))
        order = rng.permutation(len(members))
        held |= {members[i] for i in order[:round(heldout_fraction * len(members))]}
    out = table.copy()
    out["split"] = np.where(out.subject.isin(held), "heldout", "development")
    return out


# ---------------------------------------------------------------- leakage guard
def check_predictions(predictions: pd.DataFrame) -> None:
    """Refuse a video prediction file that already contains reference
    information or more than one estimate per subject. Video estimates must
    be written BEFORE they are joined with the reference."""
    bad = [c for c in predictions.columns if any(t in c.lower() for t in FORBIDDEN_COLUMNS)]
    if bad:
        raise ValueError(f"Prediction file contains reference columns: {bad}")
    if predictions.subject.duplicated().any():
        raise ValueError("More than one estimate per subject: choose before scoring")


def subjects(split_file: Path, which: str, eligible_only: bool = True) -> list[str]:
    """Subject IDs of 'development' or 'heldout' from the frozen split file."""
    if which not in ("development", "heldout"):
        raise ValueError(which)
    t = pd.read_csv(split_file)
    t = t[t.split == which]
    if eligible_only:
        t = t[t.eligible]
    return list(t.subject)


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ---------------------------------------------------------------- main
def main(argv: list[str] | None = None) -> pd.DataFrame:
    parser = argparse.ArgumentParser(description="M05 evaluation protocol")
    parser.add_argument("--ground-truth", required=True, type=Path)
    parser.add_argument("--out", type=Path, default=Path("docs/validation/M05"))
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)

    table = allocate(eligibility(args.ground_truth))
    path = args.out / "subject_split.csv"
    table.to_csv(path, index=False)
    n = table.groupby("split").eligible.agg(["size", "sum"])
    print(f"M05: eligible {int(table.eligible.sum())}/{len(table)} | "
          f"development {n.loc['development', 'size']} ({n.loc['development', 'sum']} eligible) | "
          f"heldout {n.loc['heldout', 'size']} ({n.loc['heldout', 'sum']} eligible) | "
          f"SHA-256 {sha256(path)}")
    return table


if __name__ == "__main__":
    main()
