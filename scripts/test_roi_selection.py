
from pathlib import Path

import cv2
import numpy as np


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


def main():

    video = cv2.VideoCapture(
        str(VIDEO_PATH), cv2.CAP_MSMF
    )

    try:
        if not video.isOpened():
            raise RuntimeError("Could not open video.")

        success, frame = video.read()

        if not success:
            raise RuntimeError("Could not read frame.")

        height, width = frame.shape[:2]

        detector = cv2.FaceDetectorYN.create(
            str(MODEL_PATH),
            "",
            (width, height),
            0.8,
            0.3,
            5000
        )

        _, faces = detector.detect(frame)

        if faces is None or len(faces) == 0:
            raise RuntimeError("No face detected.")

        face = max(faces, key=lambda f: f[14])

        x, y, w, h = map(int, face[:4])

        regions = {
            "Forehead": (0.25, 0.12, 0.75, 0.30),
            "Cheek 1": (0.12, 0.60, 0.35, 0.72),
            "Cheek 2": (0.65, 0.60, 0.88, 0.72)
        }

        display = frame.copy()

        cv2.rectangle(
            display,
            (x, y),
            (x + w, y + h),
            (0, 255, 0),
            2
        )

        print("\n========== ROI SELECTION ==========")
        print(f"Subject: {SUBJECT}")
        print(f"Face confidence: {face[14]:.4f}")

        for name, coordinates in regions.items():

            a, b, c, d = coordinates

            x1 = max(0, min(width, int(x + a * w)))
            y1 = max(0, min(height, int(y + b * h)))
            x2 = max(0, min(width, int(x + c * w)))
            y2 = max(0, min(height, int(y + d * h)))

            roi = frame[y1:y2, x1:x2]

            if roi.size == 0:
                raise RuntimeError(f"Invalid ROI: {name}")

            blue, green, red = np.mean(
                roi, axis=(0, 1)
            )

            print(f"\nRegion: {name}")
            print(f"Size: {x2 - x1} x {y2 - y1}")
            print(f"Mean Red: {red:.4f}")
            print(f"Mean Green: {green:.4f}")
            print(f"Mean Blue: {blue:.4f}")

            cv2.rectangle(
                display,
                (x1, y1),
                (x2, y2),
                (255, 0, 0),
                2
            )

            cv2.putText(
                display,
                name,
                (x1, max(15, y1 - 5)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.4,
                (255, 0, 0),
                1
            )

        print("\nStatus: PASS")

        cv2.imshow("ROI Selection", display)
        cv2.waitKey(0)

    finally:
        video.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
