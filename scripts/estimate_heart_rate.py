
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from scipy.signal import butter, sosfiltfilt, detrend


PROJECT_ROOT = Path(__file__).resolve().parents[1]

SUBJECT = "subject36"

RGB_PATH = (
    PROJECT_ROOT / "features"
    / f"{SUBJECT}_rgb.csv"
)

GT_PATH = (
    PROJECT_ROOT / "Working_Data"
    / "DATASET_2" / SUBJECT
    / "ground_truth.txt"
)

LOW_FREQ = 0.7
HIGH_FREQ = 3.5

DURATION = 40.0


def filter_signal(signal, fs):

    signal = np.asarray(signal, dtype=float)

    if not np.isfinite(signal).all():
        raise ValueError("Signal contains invalid values.")

    signal = detrend(signal)

    std = np.std(signal)

    if std == 0:
        raise ValueError("Constant signal.")

    signal = signal / std

    sos = butter(
        3,
        [LOW_FREQ, HIGH_FREQ],
        btype="bandpass",
        fs=fs,
        output="sos"
    )

    return sosfiltfilt(sos, signal)


def estimate_hr(signal, fs):

    windowed = signal * np.hanning(len(signal))

    frequencies = np.fft.rfftfreq(
        len(signal), d=1 / fs
    )

    power = np.abs(
        np.fft.rfft(windowed)
    ) ** 2

    mask = (
        (frequencies >= LOW_FREQ)
        & (frequencies <= HIGH_FREQ)
    )

    valid_freq = frequencies[mask]
    valid_power = power[mask]

    dominant_freq = valid_freq[
        np.argmax(valid_power)
    ]

    heart_rate = dominant_freq * 60

    return heart_rate, frequencies, power


def main():

    rgb = pd.read_csv(RGB_PATH)
    gt = np.loadtxt(GT_PATH)

    if gt.ndim != 2 or gt.shape[0] != 3:
        raise ValueError("Invalid ground truth shape.")

    if not np.isfinite(gt).all():
        raise ValueError("Invalid ground truth values.")

    rgb_time = rgb["timestamp"].to_numpy()

    gt_time = gt[2] - gt[2, 0]
    gt_ppg = gt[0]
    gt_hr = gt[1]

    if np.any(np.diff(rgb_time) <= 0):
        raise ValueError("Invalid RGB timestamps.")

    if np.any(np.diff(gt_time) <= 0):
        raise ValueError("Invalid ground truth timestamps.")

    fs = 1 / np.median(np.diff(rgb_time))

    # Select the same nominal 40-second interval.
    if min(rgb_time[-1], gt_time[-1]) < DURATION:
        raise ValueError("Recording is too short.")

    time = np.arange(
        int(DURATION * fs)
    ) / fs

    # Resample reference PPG to a uniform timeline.
    reference_ppg = np.interp(
        time, gt_time, gt_ppg
    )

    reference_filtered = filter_signal(
        reference_ppg, fs
    )

    reference_bpm, _, _ = estimate_hr(
        reference_filtered, fs
    )

    sensor_mean = np.mean(
        gt_hr[gt_time < DURATION]
    )

    raw_signals = {}

    for region in ["forehead", "cheek1", "cheek2"]:

        values = rgb[f"{region}_g"].to_numpy()

        if not np.isfinite(values).all():
            raise ValueError(
                f"Missing RGB samples: {region}"
            )

        raw_signals[region] = np.interp(
            time, rgb_time, values
        )

    # Normalize each ROI before combining signals.
    normalized = []

    for values in raw_signals.values():

        mean = np.mean(values)

        if mean == 0:
            raise ValueError("Invalid ROI mean.")

        normalized.append(values / mean - 1)

    raw_signals["combined"] = np.mean(
        normalized, axis=0
    )

    print("\n========== HEART RATE ESTIMATION ==========")
    print(f"Subject: {SUBJECT}")
    print("Method: GREEN + Bandpass + FFT")
    print(f"Analysis duration: {DURATION:.2f} seconds")
    print(f"Sampling rate: {fs:.2f} Hz")
    print(f"Analysis samples: {len(time)}")

    print(f"\nReference PPG HR: {reference_bpm:.2f} BPM")
    print(f"Mean sensor HR: {sensor_mean:.2f} BPM")

    results = []

    for region, raw_signal in raw_signals.items():

        filtered = filter_signal(raw_signal, fs)

        bpm, frequencies, power = estimate_hr(
            filtered, fs
        )

        error = abs(bpm - reference_bpm)

        results.append({
            "region": region,
            "estimated_bpm": bpm,
            "reference_bpm": reference_bpm,
            "absolute_error_bpm": error
        })

        print(f"\nRegion: {region}")
        print(f"Estimated HR: {bpm:.2f} BPM")
        print(f"Absolute error: {error:.2f} BPM")

        if region == "combined":

            plt.figure(figsize=(12, 5))

            plt.plot(
                time,
                raw_signal,
                color="green"
            )

            plt.title("Raw Combined Green Signal")
            plt.xlabel("Time (seconds)")
            plt.ylabel("Relative green intensity")
            plt.grid(alpha=0.3)
            plt.tight_layout()

            plt.figure(figsize=(12, 5))

            plt.plot(
                time,
                filtered,
                label="Estimated rPPG",
                color="green"
            )

            plt.plot(
                time,
                reference_filtered,
                label="Reference PPG",
                color="red",
                alpha=0.6
            )

            plt.title("Filtered rPPG vs Reference PPG")
            plt.xlabel("Time (seconds)")
            plt.ylabel("Normalized amplitude")
            plt.legend()
            plt.grid(alpha=0.3)
            plt.tight_layout()

            plt.figure(figsize=(12, 5))

            plt.plot(
                frequencies * 60,
                power,
                color="blue"
            )

            plt.axvline(
                bpm,
                color="green",
                linestyle="--",
                label=f"Estimated HR: {bpm:.2f}"
            )

            plt.axvline(
                reference_bpm,
                color="red",
                linestyle="--",
                label=f"Reference HR: {reference_bpm:.2f}"
            )

            plt.xlim(
                LOW_FREQ * 60,
                HIGH_FREQ * 60
            )

            plt.title("Heart Rate Frequency Spectrum")
            plt.xlabel("Heart rate (BPM)")
            plt.ylabel("Spectral power")
            plt.legend()
            plt.grid(alpha=0.3)
            plt.tight_layout()

    print("\n========== FINAL RESULTS ==========")

    print(
        pd.DataFrame(results).to_string(index=False)
    )

    print("\nEstimation completed.")

    plt.show()


if __name__ == "__main__":
    main()
