
from pathlib import Path
from time import perf_counter

import cv2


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

    if not MODEL_PATH.is_file():
        raise FileNotFoundError(MODEL_PATH)

    video = cv2.VideoCapture(
        str(VIDEO_PATH), cv2.CAP_MSMF
    )

    try:
        if not video.isOpened():
            raise RuntimeError("Could not open video.")

        success, frame = video.read()

        if not success:
            raise RuntimeError("Could not read first frame.")

        height, width = frame.shape[:2]

        detector = cv2.FaceDetectorYN.create(
            str(MODEL_PATH),
            "",
            (width, height),
            0.8,
            0.3,
            5000
        )

        start = perf_counter()

        _, faces = detector.detect(frame)

        elapsed = perf_counter() - start

        print("\n========== FACE DETECTION ==========")
        print(f"Subject: {SUBJECT}")
        print("Detector: YuNet")
        print(f"Input size: {width} x {height}")
        print(f"Detection time: {elapsed:.4f} seconds")

        if faces is None or len(faces) == 0:
            print("Detected faces: 0")
            print("Status: FAIL")
            return

        print(f"Detected faces: {len(faces)}")

        for face in faces:

            x, y, w, h = map(int, face[:4])
            confidence = float(face[14])

            print(f"Position: x={x}, y={y}")
            print(f"Face size: {w} x {h}")
            print(f"Confidence score: {confidence:.4f}")

            cv2.rectangle(
                frame,
                (x, y),
                (x + w, y + h),
                (0, 255, 0),
                2
            )

            for i in range(5):

                px = int(face[4 + i * 2])
                py = int(face[5 + i * 2])

                cv2.circle(
                    frame,
                    (px, py),
                    4,
                    (255, 0, 0),
                    -1
                )

            cv2.putText(
                frame,
                f"Face: {confidence:.2f}",
                (x, max(20, y - 10)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (0, 255, 0),
                2
            )

        print("Status: PASS")

        cv2.imshow("YuNet Face Detection", frame)

        print("Press any key to close.")
        cv2.waitKey(0)

    finally:
        video.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
