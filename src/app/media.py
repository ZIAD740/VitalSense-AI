"""Upload validation and temporary-file lifecycle (work plan U07, U10, R7).

Raw media only ever lives in JOB_DIR under random names. It is deleted right
after analysis, and sweep_stale() removes anything left behind by a crash or
interruption well inside the 10-minute retention limit.
"""

from __future__ import annotations

import io
import os
import tempfile
import time
import uuid
import wave
from dataclasses import dataclass
from pathlib import Path

from . import contract as c

JOB_DIR = Path(os.environ.get(
    "VITALSENSE_JOB_DIR", Path(tempfile.gettempdir()) / "vitalsense_jobs"))
MAX_AGE_S = 5 * 60  # sweep threshold; R7 requires deletion within 10 min


@dataclass(frozen=True)
class Limits:
    extensions: tuple[str, ...]
    max_bytes: int
    min_seconds: float | None = None  # only enforced where the app can read duration
    max_seconds: float | None = None


LIMITS = {
    c.VIDEO: Limits((".mp4", ".mov", ".avi", ".webm"), 200 * 1024 * 1024),
    c.VOICE: Limits((".wav", ".m4a", ".mp3"), 10 * 1024 * 1024, 2.0, 15.0),
}


@dataclass(frozen=True)
class Check:
    ok: bool
    extension: str = ""
    error_code: str | None = None
    detail: str | None = None
    duration_s: float | None = None


def _signature_matches(ext: str, head: bytes) -> bool:
    if ext == ".wav":
        return head[:4] == b"RIFF" and head[8:12] == b"WAVE"
    if ext == ".avi":
        return head[:4] == b"RIFF" and head[8:12] == b"AVI "
    if ext == ".webm":  # EBML header (browser recordings from Chrome / Android)
        return head[:4] == b"\x1a\x45\xdf\xa3"
    if ext in (".mp4", ".mov", ".m4a"):
        return head[4:8] in (b"ftyp", b"moov", b"mdat", b"free", b"wide")
    if ext == ".mp3":
        return head[:3] == b"ID3" or (len(head) > 1 and head[0] == 0xFF
                                      and head[1] & 0xE0 == 0xE0)
    return False


def _wav_duration(data: bytes) -> float:
    with wave.open(io.BytesIO(data)) as wav:
        frames, rate = wav.getnframes(), wav.getframerate()
        if rate <= 0:
            raise wave.Error("invalid sample rate")
        if frames == 0:
            raise wave.Error("no audio frames")
        return frames / rate


def validate(kind: str, filename: str | None, data: bytes) -> Check:
    """Check extension, real content signature, size and (WAV) duration.

    The uploaded filename is used only to read its extension, which must be
    on the allow-list; it is never used as a path.
    """
    limits = LIMITS[kind]
    ext = Path(filename or "").suffix.lower()
    if ext not in limits.extensions:
        return Check(False, ext, c.UNSUPPORTED_FORMAT, "extension not allowed")
    if not data:
        return Check(False, ext, c.INVALID_FILE, "empty file")
    if len(data) > limits.max_bytes:
        return Check(False, ext, c.TOO_LARGE, "file exceeds size limit")
    if not _signature_matches(ext, data[:16]):
        return Check(False, ext, c.UNSUPPORTED_FORMAT, "content does not match extension")

    duration = None
    if ext == ".wav":
        try:
            duration = _wav_duration(data)
        except (wave.Error, EOFError):
            return Check(False, ext, c.INVALID_FILE, "unreadable WAV")
        if limits.min_seconds is not None and duration < limits.min_seconds:
            return Check(False, ext, c.TOO_SHORT, "recording too short", duration)
        if limits.max_seconds is not None and duration > limits.max_seconds:
            return Check(False, ext, c.INVALID_FILE, "recording too long", duration)
    return Check(True, ext, duration_s=duration)


def write_temp(data: bytes, extension: str) -> Path:
    """Write media to a private, randomly named file and return its path."""
    JOB_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = JOB_DIR / f"{uuid.uuid4().hex}{extension}"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
    return path


def delete(path: Path | None) -> bool:
    """Delete one temp file; True if it is gone afterwards."""
    if path is None:
        return True
    try:
        path.unlink(missing_ok=True)
    except OSError:
        return False
    return not path.exists()


def sweep_stale(max_age_s: float = MAX_AGE_S, now: float | None = None) -> int:
    """Remove job files older than max_age_s (covers crashes / interruptions)."""
    if not JOB_DIR.exists():
        return 0
    now = time.time() if now is None else now
    removed = 0
    for path in JOB_DIR.iterdir():
        try:
            if path.is_file() and now - path.stat().st_mtime > max_age_s:
                path.unlink()
                removed += 1
        except OSError:
            continue
    return removed
