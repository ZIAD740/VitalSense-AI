"""M10 - Quality criteria: video-only rejection indicators, calibration on
development subjects, verification on held-out subjects.

Work-plan task M10: "Agree on video-only rejection indicators with Ziad.
Calibrate on development subjects and verify on held-out subjects. Review
Hagar's quality messages without medical claims."

Engine: CHROM with the M06 processing (recommended in M09).

Video-only indicators (V08: face coverage, motion and peak strength), each
mapped to an agreed error code of the interface contract (work plan p. 12):

    duration_s                  < 40 s                      -> TOO_SHORT
    face_coverage               frames 0-40 s with face and valid ROIs
                                < FACE_COVERAGE_MIN         -> NO_FACE
    snr_db                      peak strength: power within 0.1 Hz of the
                                chosen peak and its 2nd harmonic vs. the
                                rest of the 0.7-3.5 Hz band (dB)
                                < SNR_MIN_DB                -> LOW_SIGNAL_QUALITY
    chrom_pos_difference_bpm    |CHROM - POS| on the same video: two
                                independent colour methods should agree
                                > AGREEMENT_MAX_BPM         -> LOW_SIGNAL_QUALITY
    intensity_instability_pct   SD of the mean skin brightness (0-40 s, % of
                                its mean): motion / lighting changes
                                reported, not used (no relation to error on
                                development subjects)

None of these uses the reference. The reference is used only to calibrate on
development subjects and to verify on held-out subjects.

Two steps (run once each, in this order):
    python src/validation/quality_gate.py calibrate --rgb <RGB folder> --ground-truth Working_Data/DATASET_2
    python src/validation/quality_gate.py verify    --rgb <RGB folder> --ground-truth Working_Data/DATASET_2

calibrate  development subjects only; writes the indicator table, the
           threshold grid and the FROZEN gate (quality_gate_config.json)
verify     held-out subjects only; refuses to run unless the frozen config
           exists; applies it unchanged

Outputs (default folder docs/validation/M10/):
    quality_indicators_development.csv
    threshold_grid_development.csv
    quality_gate_config.json
    verification_heldout.csv
    verification_summary.csv
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dsp_review import (
    REGIONS,
    bandpass,
    reference_with_resolution,
    spectrum,
)
from method_comparison import estimate, pulse
from reference_audit import find_reference_files, read_reference
from reference_hr import WINDOW_S

ENGINE = {"method": "CHROM", "setting": "M06"}       # M09 recommendation
RESOLUTION_BPM = 0.1                                  # M06 setting
# Frozen thresholds (justification in M10 report §3):
FACE_COVERAGE_MIN = 0.90
SNR_MIN_DB = -3.0
AGREEMENT_MAX_BPM = 10.0


# ---------------------------------------------------------------- indicators
def indicators(rgb: pd.DataFrame) -> dict:
    """All video-only quality indicators and the engine estimate for one video."""
    t = rgb.timestamp.to_numpy()
    duration = float(t[-1] - t[0]) if t.size > 1 else 0.0
    out = {"duration_s": duration}
    in_window = rgb.timestamp <= WINDOW_S
    ok = rgb.loc[in_window, "face_detected"].astype(bool) & rgb.loc[in_window, "roi_valid"].astype(bool)
    out["face_coverage"] = float(ok.mean()) if len(ok) else 0.0
    if duration < WINDOW_S or out["face_coverage"] < FACE_COVERAGE_MIN:
        return out                                     # no signal analysis possible
    fs = 1 / np.median(np.diff(t))
    x = bandpass(pulse(rgb, fs, ENGINE["method"], "zscore"), fs)
    f, p = spectrum(x, fs, RESOLUTION_BPM)
    band = (f >= 0.7) & (f <= 3.5)
    fb, pb = f[band], p[band]
    f0 = fb[int(np.argmax(pb))]
    near = (np.abs(fb - f0) <= 0.1) | (np.abs(fb - 2 * f0) <= 0.1)
    w = rgb.loc[in_window]
    brightness = np.mean([w[f"{r}_r"] + w[f"{r}_g"] + w[f"{r}_b"] for r in REGIONS], axis=0)
    out.update({
        "fs_hz": fs,
        "video_bpm": float(f0 * 60),
        "snr_db": float(10 * np.log10(pb[near].sum() / pb[~near].sum())),
        "chrom_pos_difference_bpm": float(abs(f0 * 60 - estimate(rgb, fs, "POS", ENGINE["setting"]))),
        "intensity_instability_pct": float(np.std(brightness / brightness.mean() - 1) * 100),
    })
    return out


def decide(ind: dict, snr_min=SNR_MIN_DB, agreement_max=AGREEMENT_MAX_BPM,
           face_min=FACE_COVERAGE_MIN) -> tuple[str, str]:
    """(status, error_code) using only the video indicators."""
    if ind["duration_s"] < WINDOW_S:
        return "rejected", "TOO_SHORT"
    if ind["face_coverage"] < face_min:
        return "rejected", "NO_FACE"
    if ind["snr_db"] < snr_min or ind["chrom_pos_difference_bpm"] > agreement_max:
        return "rejected", "LOW_SIGNAL_QUALITY"
    return "success", ""


# ---------------------------------------------------------------- data
def subjects(split_file: Path, which: str) -> list[str]:
    t = pd.read_csv(split_file)
    return list(t[(t.split == which) & t.eligible].subject)


def table(rgb_dir: Path, gt_root: Path, subject_ids: list[str]) -> pd.DataFrame:
    files = find_reference_files(gt_root)
    rows = []
    for s in subject_ids:
        ind = indicators(pd.read_csv(Path(rgb_dir) / f"{s}_rgb.csv"))
        row = {"subject": s, **ind}
        if "fs_hz" in ind:
            ppg, _, time = read_reference(files[s])
            row["reference_bpm"] = reference_with_resolution(time, ppg, ind["fs_hz"], RESOLUTION_BPM)
            row["error_bpm"] = ind["video_bpm"] - row["reference_bpm"]
        rows.append(row)
    return pd.DataFrame(rows)


def outcome(t: pd.DataFrame, **thresholds) -> dict:
    decisions = [decide(r, **thresholds) for r in t.to_dict("records")]
    kept = t[[d[0] == "success" for d in decisions]]
    e = kept.error_bpm.abs()
    return {"eligible_attempts": len(t), "accepted": len(kept), "rejected": len(t) - len(kept),
            "coverage": len(kept) / len(t) if len(t) else np.nan,
            "mae_bpm": float(e.mean()) if len(e) else np.nan,
            "errors_over_5_bpm": int((e > 5).sum()), "errors_over_10_bpm": int((e > 10).sum())}


# ---------------------------------------------------------------- calibrate
def calibrate(rgb_dir, gt_root, split_file, out: Path) -> dict:
    dev = table(rgb_dir, gt_root, subjects(split_file, "development"))
    dev.to_csv(out / "quality_indicators_development.csv", index=False)
    grid = []
    for snr in (-np.inf, -3.0, -2.0, -1.0, -0.5, 0.0, 1.0):
        for agree in (np.inf, 10.0, 7.0, 5.0, 3.0):
            grid.append({"snr_min_db": snr, "agreement_max_bpm": agree,
                         **outcome(dev, snr_min=snr, agreement_max=agree)})
    pd.DataFrame(grid).to_csv(out / "threshold_grid_development.csv", index=False)
    chosen = outcome(dev)
    config = {
        "engine": ENGINE, "fft_resolution_bpm": RESOLUTION_BPM,
        "thresholds": {"face_coverage_min": FACE_COVERAGE_MIN, "snr_min_db": SNR_MIN_DB,
                       "chrom_pos_difference_max_bpm": AGREEMENT_MAX_BPM, "duration_min_s": WINDOW_S},
        "error_codes": {"duration": "TOO_SHORT", "face_coverage": "NO_FACE",
                        "snr / agreement": "LOW_SIGNAL_QUALITY"},
        "development_range": {"snr_db_min": float(dev.snr_db.min()),
                              "chrom_pos_difference_bpm_max": float(dev.chrom_pos_difference_bpm.max()),
                              "face_coverage_min": float(dev.face_coverage.min())},
        "development_result": chosen,
        "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    (out / "quality_gate_config.json").write_text(json.dumps(config, indent=2) + "\n")
    return config


# ---------------------------------------------------------------- verify
def verify(rgb_dir, gt_root, split_file, out: Path) -> pd.DataFrame:
    cfg_path = out / "quality_gate_config.json"
    if not cfg_path.is_file():
        raise FileNotFoundError("Run 'calibrate' first: the gate must be frozen before held-out verification")
    cfg = json.loads(cfg_path.read_text())
    th = cfg["thresholds"]
    if (th["face_coverage_min"], th["snr_min_db"], th["chrom_pos_difference_max_bpm"]) != \
            (FACE_COVERAGE_MIN, SNR_MIN_DB, AGREEMENT_MAX_BPM):
        raise ValueError("Thresholds in the code differ from the frozen config")
    held = table(rgb_dir, gt_root, subjects(split_file, "heldout"))
    dec = [decide(r) for r in held.to_dict("records")]
    held["status"] = [d[0] for d in dec]
    held["error_code"] = [d[1] for d in dec]
    held.to_csv(out / "verification_heldout.csv", index=False)
    s = outcome(held)
    s.update({"config_sha256": hashlib.sha256(cfg_path.read_bytes()).hexdigest(),
              "r1_met": bool(s["mae_bpm"] <= 5.0), "r2_met": bool(s["coverage"] >= 0.90)})
    pd.DataFrame([s]).to_csv(out / "verification_summary.csv", index=False)
    return pd.DataFrame([s])


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="M10 quality gate")
    parser.add_argument("step", choices=["calibrate", "verify"])
    parser.add_argument("--rgb", required=True, type=Path)
    parser.add_argument("--ground-truth", required=True, type=Path)
    parser.add_argument("--split", type=Path, default=Path("docs/validation/M05/subject_split.csv"))
    parser.add_argument("--out", type=Path, default=Path("docs/validation/M10"))
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    if args.step == "calibrate":
        print(json.dumps(calibrate(args.rgb, args.ground_truth, args.split, args.out), indent=2))
    else:
        print(verify(args.rgb, args.ground_truth, args.split, args.out).to_string(index=False))


if __name__ == "__main__":
    main()
