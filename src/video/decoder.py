"""Local decoding and Ziad Ibrahim's YuNet / three-region RGB extraction."""
import sys
from contextlib import contextmanager
from pathlib import Path
from threading import Lock
from time import perf_counter

import cv2
import numpy as np

from .dsp import VideoProblem, WINDOW_S

MODEL = Path(__file__).resolve().parents[2] / "models" / "face_detection_yunet_2023mar.onnx"
REGIONS = ((0.25, 0.12, 0.75, 0.30), (0.12, 0.60, 0.35, 0.72),
           (0.65, 0.60, 0.88, 0.72))
_detector = None
_detector_lock = Lock()


def face_rgb(frame, face):
    height, width = frame.shape[:2]
    x, y, w, h = map(int, face[:4])
    means = []
    for left, top, right, bottom in REGIONS:
        x1, x2 = max(0, int(x + left*w)), min(width, int(x + right*w))
        y1, y2 = max(0, int(y + top*h)), min(height, int(y + bottom*h))
        if x2 <= x1 or y2 <= y1:
            return None
        means.append(cv2.mean(frame[y1:y2, x1:x2])[:3][::-1])
    return means


def detect(frame):
    # YuNet mutates its input size and internal buffers. Serialize both calls.
    global _detector
    size = (frame.shape[1], frame.shape[0])
    with _detector_lock:
        if _detector is None:
            if not MODEL.is_file():
                raise VideoProblem("PROCESSING_ERROR", "Face detector model is unavailable.")
            _detector = cv2.FaceDetectorYN.create(str(MODEL), "", size, 0.8, 0.3, 5000)
        _detector.setInputSize(size)
        _, faces = _detector.detect(frame)
    return faces


def select_face(faces, previous):
    if faces is None or len(faces) == 0:
        return None
    if previous is not None and len(faces) > 1:
        # Prefer a still-overlapping target. Break ties by detector confidence.
        lo = np.maximum(previous[:2], faces[:, :2])
        hi = np.minimum(previous[:2] + previous[2:4], faces[:, :2] + faces[:, 2:4])
        intersection = np.maximum(0, hi - lo).prod(axis=1)
        union = previous[2:4].prod() + faces[:, 2:4].prod(axis=1) - intersection
        overlap = intersection / np.maximum(1, union)
        if overlap.max() > 0:
            return faces[np.lexsort((faces[:, -1], overlap))[-1]]
    return faces[faces[:, -1].argmax()]


def validate_file(path):
    if not path.is_file():
        raise VideoProblem("INVALID_FILE", "A readable local video is required.")
    ext = path.suffix.lower()
    if ext not in (".avi", ".mp4", ".mov", ".webm"):
        raise VideoProblem("UNSUPPORTED_FORMAT", "Unsupported video extension.")
    with path.open("rb") as stream:
        head = stream.read(16)
    if len(head) < 12:
        raise VideoProblem("INVALID_FILE", "Empty or incomplete video.")
    if ext == ".avi":
        if head[:4] != b"RIFF" or head[8:12] != b"AVI ":
            raise VideoProblem("INVALID_FILE", "Unreadable AVI container.")
        if int.from_bytes(head[4:8], "little") + 8 > path.stat().st_size:
            raise VideoProblem("INVALID_FILE", "Truncated AVI container.")

    elif ext == ".webm":
        if head[:4] != bytes.fromhex("1a45dfa3"):
            raise VideoProblem("INVALID_FILE", "Unreadable WebM container.")
    else:
        if head[4:8] not in {b"ftyp", b"moov", b"mdat", b"wide", b"free", b"skip"}:
            raise VideoProblem("INVALID_FILE", "Unreadable MP4 or MOV container.")
        # The decoder can return ordinary EOF when a tail was truncated.
        # Check declared top-level atom boundaries without reading media payloads.
        total = path.stat().st_size
        with path.open("rb") as stream:
            while stream.tell() < total:
                start = stream.tell()
                header = stream.read(8)
                length = int.from_bytes(header[:4], "big")
                header_len = 8
                if length == 1:
                    length = int.from_bytes(stream.read(8), "big")
                    header_len = 16
                elif length == 0:
                    length = total - start
                if len(header) != 8 or length < header_len or start + length > total:
                    raise VideoProblem("INVALID_FILE", "Truncated MP4 or MOV container.")
                stream.seek(start + length)


@contextmanager
def capture(path):
    # The Windows OpenCV 5.1 FFmpeg plugin can crash reading uncompressed DIB
    # AVI. Media Foundation decodes that container and supplies its frame PTS.
    backends = ((cv2.CAP_MSMF,) if sys.platform == "win32" and path.suffix.lower() == ".avi"
                else (cv2.CAP_FFMPEG, cv2.CAP_ANY))
    for backend in backends:
        video = cv2.VideoCapture(str(path), backend)
        try:
            if video.isOpened():
                yield video
                return
        finally:
            video.release()
    raise VideoProblem("INVALID_FILE", "The video decoder could not open the file.")


def decode(path, info):
    validate_file(path)
    times, values = [], []
    previous = None
    first_after_window = False
    face_seconds = rgb_seconds = 0.0
    with capture(path) as video:
        info["backend"] = video.getBackendName()
        while True:
            ok, frame = video.read()
            if not ok:
                break
            pts = video.get(cv2.CAP_PROP_POS_MSEC) / 1000
            if not np.isfinite(pts) or (times and pts <= times[-1]):
                raise VideoProblem("INVALID_FILE", "Missing or nonmonotonic frame timing.")
            times.append(pts)
            elapsed = pts - times[0]
            if elapsed > 90 + 1e-8:
                raise VideoProblem("INVALID_FILE", "The recording exceeds 90 seconds.")
            if len(times) == 1:
                info.update(width=frame.shape[1], height=frame.shape[0])
            rgb = None
            if not first_after_window:
                start = perf_counter()
                face = select_face(detect(frame), previous)
                face_seconds += perf_counter() - start
                if face is not None:
                    previous = face[:4].copy()
                    start = perf_counter()
                    rgb = face_rgb(frame, face)
                    rgb_seconds += perf_counter() - start
                first_after_window = elapsed > WINDOW_S
            values.append(rgb if rgb is not None else np.full((3, 3), np.nan))
    if not times:
        raise VideoProblem("INVALID_FILE", "No video frames decoded.")
    # A frame timestamp marks the start of its display interval. Use the
    # median of the last five observed intervals to estimate the final one.
    tail_interval = float(np.median(np.diff(times[-6:]))) if len(times) > 1 else 0.0
    info.update(face_time_s=face_seconds, rgb_time_s=rgb_seconds,
                decoded_frames=len(times), last_frame_s=times[-1] - times[0])
    return np.asarray(times), np.asarray(values), tail_interval

