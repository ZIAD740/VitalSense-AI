
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
import pandas as pd
from tqdm import tqdm


PROJECT_ROOT = Path(__file__).resolve().parents[1]

SUBJECT = "subject36"

VIDEO_PATH = (
    PROJECT_ROOT / "Working_Data"
    / "DATASET_2" / SUBJECT / "vid.avi"
)

MODEL_PATH = (
    PROJECT_ROOT / "models"
    / "face_detection_yunet_2023mar.onnx"
)

OUTPUT_PATH = (
    PROJECT_ROOT / "features"
    / f"{SUBJECT}_rgb.csv"
)

REGIONS = {
    "forehead": (0.25, 0.12, 0.75, 0.30),
    "cheek1": (0.12, 0.60, 0.35, 0.72),
    "cheek2": (0.65, 0.60, 0.88, 0.72)
}


def extract_rgb(frame, face):

    height, width = frame.shape[:2]
    x, y, w, h = map(int, face[:4])

    values = {}

    for name, coordinates in REGIONS.items():

        a, b, c, d = coordinates

        x1 = max(0, min(width, int(x + a * w)))
        y1 = max(0, min(height, int(y + b * h)))
        x2 = max(0, min(width, int(x + c * w)))
        y2 = max(0, min(height, int(y + d * h)))

        roi = frame[y1:y2, x1:x2]

        if roi.size == 0:
            raise ValueError(f"Invalid ROI: {name}")

        blue, green, red = np.mean(
            roi, axis=(0, 1)
        )

        values[f"{name}_r"] = float(red)
        values[f"{name}_g"] = float(green)
        values[f"{name}_b"] = float(blue)

    return values


def main():

    if not MODEL_PATH.is_file():
        raise FileNotFoundError(MODEL_PATH)

    if not VIDEO_PATH.is_file():
        raise FileNotFoundError(VIDEO_PATH)

    if OUTPUT_PATH.exists():
        raise FileExistsError(
            f"Output already exists: {OUTPUT_PATH}"
        )

    video = cv2.VideoCapture(
        str(VIDEO_PATH), cv2.CAP_MSMF
    )

    try:

        if not video.isOpened():
            raise RuntimeError("Could not open video.")

        fps = video.get(cv2.CAP_PROP_FPS)

        total_frames = int(
            video.get(cv2.CAP_PROP_FRAME_COUNT)
        )

        if fps <= 0 or total_frames <= 0:
            raise ValueError("Invalid video metadata.")

        width = int(
            video.get(cv2.CAP_PROP_FRAME_WIDTH)
        )

        height = int(
            video.get(cv2.CAP_PROP_FRAME_HEIGHT)
        )

        detector = cv2.FaceDetectorYN.create(
            str(MODEL_PATH),
            "",
            (width, height),
            0.8,
            0.3,
            5000
        )

        rows = []
        detected_frames = 0
        valid_frames = 0
        frame_index = 0

        start = perf_counter()

        with tqdm(
            total=total_frames,
            desc="Extracting RGB signals",
            unit="frame"
        ) as progress:

            while True:

                success, frame = video.read()

                if not success:
                    break

                row = {
                    "frame": frame_index,
                    "timestamp": frame_index / fps,
                    "face_detected": False,
                    "roi_valid": False,
                    "confidence": np.nan
                }

                for name in REGIONS:
                    for channel in ["r", "g", "b"]:
                        row[f"{name}_{channel}"] = np.nan

                _, faces = detector.detect(frame)

                if faces is not None and len(faces) > 0:

                    face = max(
                        faces, key=lambda f: f[14]
                    )

                    row["face_detected"] = True
                    row["confidence"] = float(face[14])

                    detected_frames += 1

                    try:
                        row.update(extract_rgb(frame, face))
                        row["roi_valid"] = True
                        valid_frames += 1

                    except ValueError:
                        pass

                rows.append(row)

                frame_index += 1
                progress.update(1)

        elapsed = perf_counter() - start

        if frame_index != total_frames:
            raise RuntimeError(
                f"Expected {total_frames} frames, "
                f"but decoded {frame_index}."
            )

        if valid_frames == 0:
            raise RuntimeError("No valid RGB samples.")

        dataframe = pd.DataFrame(rows)

        OUTPUT_PATH.parent.mkdir(
            parents=True, exist_ok=True
        )

        dataframe.to_csv(
            OUTPUT_PATH,
            index=False,
            mode="x"
        )

        detection_rate = (
            detected_frames / frame_index * 100
        )

        valid_rate = (
            valid_frames / frame_index * 100
        )

        print("\n========== RGB EXTRACTION RESULTS ==========")
        print(f"Subject: {SUBJECT}")
        print(f"Expected frames: {total_frames}")
        print(f"Processed frames: {frame_index}")
        print(f"Detected faces: {detected_frames}")
        print(f"Missed faces: {frame_index - detected_frames}")
        print(f"Face detection rate: {detection_rate:.2f}%")
        print(f"Valid ROI frames: {valid_frames}")
        print(f"Valid ROI rate: {valid_rate:.2f}%")
        print(f"Processing time: {elapsed:.2f} seconds")
        print(f"Processing speed: {frame_index / elapsed:.2f} FPS")
        print(f"CSV shape: {dataframe.shape}")
        print(f"Missing RGB values: {dataframe.iloc[:, 5:].isna().sum().sum()}")

        print(f"\nSaved to: {OUTPUT_PATH}")

        print("\nFirst five rows:")
        print(dataframe.head().to_string(index=False))

        print("\nStatus: EXTRACTION COMPLETED")

    finally:
        video.release()


if __name__ == "__main__":
    main()
