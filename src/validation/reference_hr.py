"""M04 - Reference definition: the reference heart rate for video evaluation.

Work-plan task M04: "Agree with Ziad on contact PPG FFT in the same 40-second
window. Keep mean sensor HR as a separate descriptive measure. Review
synchronization; no waveform agreement claims without calibration."

Reference definition (agreed with Ziad):
    reference BPM = dominant frequency x 60 of the CONTACT PPG (row 1 of
    ground_truth.txt) in the SAME 0-40 s window and on the SAME time grid as
    the video analysis:
      1. time zero = first reference sample (first video frame for video)
      2. linear resampling at the video rate fs: N = int(40 * fs) samples
      3. linear detrend, divide by standard deviation
      4. Butterworth band-pass 0.7-3.5 Hz, order 3, zero-phase (sosfiltfilt)
      5. Hann window, one-sided FFT, largest in-band power bin x 60
    The reference never uses the video estimate.

Descriptive only (never the reference):
    mean of the oximeter HR (row 2) inside 0-40 s, reported (a) with all values,
    as in A2, and (b) without dropout values (< 30 or > 220 BPM).

Uses reference_audit.py (M02) from the same folder to read the files.

Run from the repository root:
    python src/validation/reference_hr.py --ground-truth Working_Data/DATASET_2 \
        --video-metadata assignment2_evidence/results/video_metadata.csv

Outputs (default folder docs/validation/M04/):
    reference_hr.csv   reference BPM and descriptive sensor HR, one row per subject
    sync_review.csv    reference timing vs. video frames, one row per decoded video
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.signal import butter, detrend, sosfiltfilt

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_audit import find_reference_files, read_reference

WINDOW_S = 40.0
BAND_HZ = (0.7, 3.5)
FILTER_ORDER = 3
SENSOR_HR_VALID = (30.0, 220.0)


# ---------------------------------------------------------------- reference
def window_indices(time: np.ndarray) -> slice:
    """Samples needed to cover 0-40 s (one extra sample at the end)."""
    rel = time - time[0]
    stop = int(np.searchsorted(rel, WINDOW_S, side="left")) + 1
    return slice(0, min(stop, time.size))


def window_problem(time: np.ndarray, ppg: np.ndarray) -> str:
    """Empty string if the 0-40 s reference window can be used, else the reason."""
    if time[-1] - time[0] < WINDOW_S:
        return "SHORTER_THAN_40S"
    sl = window_indices(time)
    dt = np.diff(time[sl])
    if not (np.isfinite(time[sl]).all() and np.isfinite(ppg[sl]).all()):
        return "NAN_IN_0_40S"
    if np.any(dt < 0):
        return "BACKWARD_TIME_IN_0_40S"
    if np.any(dt == 0):
        return "TIE_IN_0_40S"
    return ""


def reference_bpm(time: np.ndarray, ppg: np.ndarray, fs: float) -> float:
    """Reference heart rate (BPM) from the contact PPG, as defined above."""
    problem = window_problem(time, ppg)
    if problem:
        raise ValueError(problem)
    sl = window_indices(time)
    grid = np.arange(int(WINDOW_S * fs)) / fs
    x = detrend(np.interp(grid, time[sl] - time[0], ppg[sl]))
    sos = butter(FILTER_ORDER, BAND_HZ, btype="bandpass", fs=fs, output="sos")
    x = sosfiltfilt(sos, x / np.std(x))
    freqs = np.fft.rfftfreq(x.size, 1 / fs)
    power = np.abs(np.fft.rfft(x * np.hanning(x.size))) ** 2
    band = (freqs >= BAND_HZ[0]) & (freqs <= BAND_HZ[1])
    return float(freqs[band][np.argmax(power[band])] * 60)


def sensor_mean_hr(time: np.ndarray, hr: np.ndarray) -> tuple[float, float, int]:
    """Descriptive oximeter HR in 0-40 s: (mean of all values, mean without
    dropouts, number of dropout samples)."""
    values = hr[(time - time[0]) < WINDOW_S]
    lo, hi = SENSOR_HR_VALID
    valid = values[(values >= lo) & (values <= hi)]
    return (float(values.mean()), float(valid.mean()) if valid.size else np.nan,
            int(values.size - valid.size))


# ---------------------------------------------------------------- tables
def video_rates(video_metadata: Path | None) -> dict[str, float]:
    if video_metadata is None:
        return {}
    meta = pd.read_csv(video_metadata)
    meta = meta[meta.fps.notna()]
    return dict(zip(meta.subject, meta.fps))


def reference_table(gt_root: Path, video_metadata: Path | None) -> pd.DataFrame:
    rates = video_rates(video_metadata)
    rows = []
    for subject, path in find_reference_files(gt_root).items():
        ppg, hr, time = read_reference(path)
        if subject in rates:
            fs, source = float(rates[subject]), "video_fps"
        else:   # video never decoded in A2: use the reference's own rate
            fs, source = (time.size - 1) / (time[-1] - time[0]), "reference_rate"
        problem = window_problem(time, ppg)
        bpm = np.nan if problem else reference_bpm(time, ppg, fs)
        s_all, s_valid, n_drop = sensor_mean_hr(time, hr)
        rows.append({
            "subject": subject,
            "status": "invalid" if problem else "valid",
            "invalid_reason": problem,
            "grid_rate_hz": fs,
            "grid_rate_source": source,
            "reference_bpm": bpm,
            "fft_resolution_bpm": 60 * fs / int(WINDOW_S * fs),
            "sensor_mean_hr_bpm": s_all,
            "sensor_mean_hr_without_dropouts_bpm": s_valid,
            "sensor_dropouts_0_40s": n_drop,
            "sensor_minus_reference_bpm": s_all - bpm,
        })
    return pd.DataFrame(rows)


def sync_review(gt_root: Path, video_metadata: Path) -> pd.DataFrame:
    """Compare the reference timing with the decoded video frames."""
    files = find_reference_files(gt_root)
    meta = pd.read_csv(video_metadata)
    meta = meta[meta.decoded_frames.notna()]
    rows = []
    for m in meta.itertuples():
        ppg, _, time = read_reference(files[m.subject])
        rel = time - time[0]
        frames = int(m.decoded_frames)
        one_per_frame = frames == time.size
        k = np.arange(min(int(WINDOW_S * m.fps) + 1, time.size))
        offset = rel[k] - k / m.fps            # reference time - video frame time
        ts_bpm = reference_bpm(time, ppg, m.fps)
        fi_bpm = reference_bpm(np.arange(time.size) / m.fps, ppg, m.fps) if one_per_frame else np.nan
        rows.append({
            "subject": m.subject,
            "reference_samples": time.size,
            "video_frames": frames,
            "one_sample_per_frame": one_per_frame,
            "reference_duration_s": rel[-1],
            "video_duration_s": m.duration_s,
            "duration_difference_ms": 1000 * (rel[-1] - m.duration_s),
            "reference_rate_hz": (time.size - 1) / rel[-1],
            "video_fps": m.fps,
            "offset_at_40s_ms": 1000 * offset[-1],
            "max_abs_offset_0_40s_ms": 1000 * float(np.max(np.abs(offset))),
            "reference_bpm_reference_timestamps": ts_bpm,
            "reference_bpm_video_frame_times": fi_bpm,
            "timebase_difference_bpm": fi_bpm - ts_bpm,
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- main
def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="M04 reference definition")
    parser.add_argument("--ground-truth", required=True, type=Path)
    parser.add_argument("--video-metadata", type=Path, default=None,
                        help="A2 video_metadata.csv (video rate and frame counts)")
    parser.add_argument("--out", type=Path, default=Path("docs/validation/M04"))
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)

    ref = reference_table(args.ground_truth, args.video_metadata)
    ref.to_csv(args.out / "reference_hr.csv", index=False)
    msg = f"M04: {int((ref.status == 'valid').sum())}/{len(ref)} valid references"
    if args.video_metadata is not None:
        sync = sync_review(args.ground_truth, args.video_metadata)
        sync.to_csv(args.out / "sync_review.csv", index=False)
        msg += f" | sync review: {int(sync.one_sample_per_frame.sum())}/{len(sync)} one sample per frame"
    print(msg)


if __name__ == "__main__":
    main()
