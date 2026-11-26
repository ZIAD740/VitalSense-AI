
from pathlib import Path
from time import perf_counter

import cv2
from tqdm import tqdm


PROJECT_ROOT = Path(__file__).resolve().parents[1]

VIDEO_PATH = (
    PROJECT_ROOT
    / "Working_Data"
    / "DATASET_2"
    / "subject36"
    / "vid.avi"
)


def main():
    video = cv2.VideoCapture(
        str(VIDEO_PATH), cv2.CAP_MSMF
    )

    try:
        if not video.isOpened():
            raise RuntimeError("Could not open video.")

        expected_frames = int(
            video.get(cv2.CAP_PROP_FRAME_COUNT)
        )

        decoded_frames = 0
        start = perf_counter()

        with tqdm(
            total=expected_frames,
            desc="Reading frames",
            unit="frame"
        ) as progress:

            while True:
                success, frame = video.read()

                if not success:
                    break

                decoded_frames += 1
                progress.update(1)

        elapsed = perf_counter() - start

        print("\n========== DECODING RESULTS ==========")
        print(f"Expected frames: {expected_frames}")
        print(f"Decoded frames: {decoded_frames}")
        print(f"Processing time: {elapsed:.2f} seconds")

        if elapsed > 0:
            print(
                f"Decoding speed: "
                f"{decoded_frames / elapsed:.2f} FPS"
            )

        if decoded_frames == expected_frames and decoded_frames > 0:
            print("Status: PASS")
        else:
            print("Status: FAIL")

    finally:
        video.release()


if __name__ == "__main__":
    main()
