"""WAV input decoding and basic media validation."""

from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

from .config import MAX_DURATION_S, MIN_DURATION_S


class VoiceInputError(ValueError):
    """Expected input problem that maps to a stable engine error code."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def decode_wav(path: str | Path) -> tuple[np.ndarray, int]:
    """Decode a supported PCM WAV file into finite mono float samples."""

    source = Path(path)
    if not source.is_file() or source.stat().st_size == 0:
        raise VoiceInputError("INVALID_FILE", "Audio file is missing or empty.")
    if source.suffix.lower() != ".wav":
        raise VoiceInputError(
            "UNSUPPORTED_FORMAT", "Only tested PCM WAV input is supported."
        )

    try:
        with wave.open(str(source), "rb") as handle:
            channels = handle.getnchannels()
            sample_width = handle.getsampwidth()
            sample_rate = handle.getframerate()
            frame_count = handle.getnframes()
            frames = handle.readframes(frame_count)
    except (EOFError, OSError, wave.Error) as exc:
        raise VoiceInputError("INVALID_FILE", "Audio file cannot be decoded.") from exc

    if channels < 1 or sample_width != 2 or sample_rate <= 0 or frame_count <= 0:
        raise VoiceInputError("INVALID_FILE", "Audio must be non-empty 16-bit PCM WAV.")

    expected_bytes = frame_count * channels * sample_width
    if len(frames) != expected_bytes:
        raise VoiceInputError("INVALID_FILE", "Audio data is truncated.")

    signal = np.frombuffer(frames, dtype="<i2").astype(np.float64)
    if channels > 1:
        signal = signal.reshape(-1, channels).mean(axis=1)
    signal /= 32768.0

    if signal.size == 0 or not np.isfinite(signal).all():
        raise VoiceInputError("INVALID_FILE", "Audio contains no finite samples.")

    duration_s = signal.size / sample_rate
    if duration_s < MIN_DURATION_S:
        raise VoiceInputError("TOO_SHORT", "Audio is shorter than the minimum duration.")
    if duration_s > MAX_DURATION_S:
        raise VoiceInputError("INVALID_FILE", "Audio exceeds the maximum duration.")

    return signal, sample_rate
