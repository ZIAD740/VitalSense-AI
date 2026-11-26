
from pathlib import Path

import cv2
import numpy as np
import matplotlib.pyplot as plt


PROJECT_ROOT = Path(__file__).resolve().parents[1]

SUBJECT = "subject36"

SUBJECT_DIR = (
    PROJECT_ROOT / "Working_Data" / "DATASET_2" / SUBJECT
)

VIDEO_PATH = SUBJECT_DIR / "vid.avi"
GT_PATH = SUBJECT_DIR / "ground_truth.txt"


def inspect_video():

    print("\n========== VIDEO INFORMATION ==========")

    if not VIDEO_PATH.is_file():
        raise FileNotFoundError(VIDEO_PATH)

    video = cv2.VideoCapture(str(VIDEO_PATH), cv2.CAP_MSMF)

    try:
        if not video.isOpened():
            raise RuntimeError("Could not open video.")

        fps = video.get(cv2.CAP_PROP_FPS)
        width = int(video.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(video.get(cv2.CAP_PROP_FRAME_HEIGHT))
        frames = int(video.get(cv2.CAP_PROP_FRAME_COUNT))

        if fps <= 0 or frames <= 0:
            raise ValueError("Invalid video metadata.")

        duration = frames / fps

        fourcc = int(video.get(cv2.CAP_PROP_FOURCC))
        codec = "".join(
            chr((fourcc >> (8 * i)) & 255)
            for i in range(4)
        )

        ret, frame = video.read()

        if not ret:
            raise RuntimeError("Could not read first frame.")

        print(f"Subject: {SUBJECT}")
        print(f"Resolution: {width} x {height}")
        print(f"FPS: {fps:.2f}")
        print(f"Total frames: {frames}")
        print(f"Video duration: {duration:.3f} seconds")
        print(f"Codec: {codec!r}")
        print(f"First frame shape: {frame.shape}")
        print(f"Frame data type: {frame.dtype}")

        return duration

    finally:
        video.release()


def inspect_ground_truth():

    print("\n========== GROUND TRUTH INFORMATION ==========")

    if not GT_PATH.is_file():
        raise FileNotFoundError(GT_PATH)

    data = np.loadtxt(GT_PATH)

    if data.ndim != 2 or data.shape[0] != 3:
        raise ValueError("Expected three ground truth rows.")

    if data.shape[1] < 2:
        raise ValueError("Not enough ground truth samples.")

    ppg = data[0]
    hr = data[1]
    timestamps = data[2]

    print(f"Data shape: {data.shape}")
    print(f"PPG samples: {len(ppg)}")
    print(f"HR samples: {len(hr)}")
    print(f"Timestamp samples: {len(timestamps)}")
    print(f"Missing values (NaN): {np.isnan(data).sum()}")
    print(f"Infinite values: {np.isinf(data).sum()}")

    if not np.isfinite(data).all():
        raise ValueError("Ground truth contains invalid values.")

    intervals = np.diff(timestamps)

    if np.any(intervals <= 0):
        raise ValueError("Timestamps are not strictly increasing.")

    duration = timestamps[-1] - timestamps[0]
    sampling_rate = 1 / np.mean(intervals)

    print(f"First timestamp: {timestamps[0]:.6f} seconds")
    print(f"Last timestamp: {timestamps[-1]:.6f} seconds")
    print(f"Ground truth duration: {duration:.3f} seconds")
    print(f"Estimated sampling rate: {sampling_rate:.2f} Hz")

    print(f"Mean time interval: {np.mean(intervals):.6f} s")
    print(f"Minimum time interval: {np.min(intervals):.6f} s")
    print(f"Maximum time interval: {np.max(intervals):.6f} s")

    print(f"Minimum PPG: {np.min(ppg):.4f}")
    print(f"Maximum PPG: {np.max(ppg):.4f}")
    print(f"Mean PPG: {np.mean(ppg):.4f}")
    print(f"PPG standard deviation: {np.std(ppg):.4f}")

    print(f"Minimum sensor HR: {np.min(hr):.2f} BPM")
    print(f"Maximum sensor HR: {np.max(hr):.2f} BPM")
    print(f"Mean sensor HR: {np.mean(hr):.2f} BPM")

    return ppg, hr, timestamps, duration


def compare_durations(video_duration, gt_duration):

    print("\n========== TIMING COMPARISON ==========")

    difference = video_duration - gt_duration

    print(f"Video duration: {video_duration:.3f} seconds")
    print(f"Ground truth duration: {gt_duration:.3f} seconds")
    print(f"Signed duration difference: {difference:.3f} seconds")
    print(f"Absolute duration difference: {abs(difference):.3f} seconds")

    print("Duration comparison alone does not prove synchronization.")


def plot_ground_truth(ppg, hr, timestamps):

    time = timestamps - timestamps[0]

    plt.figure(figsize=(12, 5))
    plt.plot(time, ppg, color="green")
    plt.title(f"{SUBJECT} - Reference PPG Signal")
    plt.xlabel("Elapsed time (seconds)")
    plt.ylabel("PPG amplitude")
    plt.grid(alpha=0.3)
    plt.tight_layout()

    plt.figure(figsize=(12, 5))
    plt.plot(time, hr, color="red")
    plt.title(f"{SUBJECT} - Sensor Heart Rate")
    plt.xlabel("Elapsed time (seconds)")
    plt.ylabel("Heart rate (BPM)")
    plt.grid(alpha=0.3)
    plt.tight_layout()

    plt.show()


def main():

    video_duration = inspect_video()

    ppg, hr, timestamps, gt_duration = inspect_ground_truth()

    compare_durations(video_duration, gt_duration)

    print("\nInspection completed successfully.")

    plot_ground_truth(ppg, hr, timestamps)


if __name__ == "__main__":
    main()
