"""MOCK ENGINES — placeholders until Ziad's and Moustafa's engines are delivered.

These return contract-shaped results with FAKE values so the UI, file layer
and tests can be built now. They must never be presented as real analysis:
every result carries "mock": True and the app labels preview outputs.

`scenario` lets the developer panel force each status / error code.
"""

from __future__ import annotations

import hashlib
import io
import math
import time
import wave
from pathlib import Path

from . import contract as c

VIDEO_SCENARIOS = ("success", c.NO_FACE, c.LOW_SIGNAL_QUALITY, c.TOO_SHORT,
                   c.INVALID_FILE, "crash")
VOICE_SCENARIOS = ("success", c.SILENT_AUDIO, c.LOW_SIGNAL_QUALITY, c.TOO_SHORT,
                   c.INVALID_FILE, "crash")

MOCK_DELAY_S = {c.VIDEO: 1.5, c.VOICE: 0.3}


def _digest(path: str) -> int:
    return int(hashlib.sha256(Path(path).read_bytes()).hexdigest()[:8], 16)


def _forced(kind: str, scenario: str, started: float) -> dict | None:
    if scenario == "success":
        return None
    if scenario == "crash":
        raise RuntimeError("mock engine crash (testing PROCESSING_ERROR mapping)")
    result = c.failure(kind, scenario, f"mock scenario {scenario}")
    result["processing_time_s"] = round(time.perf_counter() - started, 3)
    result["mock"] = True
    return result


def mock_analyze_video(path: str, scenario: str = "success",
                       delay_s: float | None = None) -> dict:
    started = time.perf_counter()
    time.sleep(MOCK_DELAY_S[c.VIDEO] if delay_s is None else delay_s)
    forced = _forced(c.VIDEO, scenario, started)
    if forced:
        return forced

    bpm = 60.0 + (_digest(path) % 400) / 10.0  # fake, stable per file: 60-100
    freq = bpm / 60.0
    times = [i / 30.0 for i in range(0, 40 * 30, 3)]
    trace = [math.sin(2 * math.pi * freq * t) + 0.15 * math.sin(2 * math.pi * 0.25 * t)
             for t in times]
    return {
        "status": c.SUCCESS,
        "heart_rate_bpm": round(bpm, 1),
        "quality": "acceptable",
        "algorithm": "MOCK",
        "processing_time_s": round(time.perf_counter() - started, 3),
        "error_code": None,
        "message": None,
        "signal": {"time_s": times, "value": trace},
        "mock": True,
    }


def _wav_rms(path: str) -> float | None:
    """RMS of 16-bit PCM WAV in [0, 1]; None if not a readable 16-bit WAV."""
    try:
        with wave.open(path) as wav:
            if wav.getsampwidth() != 2:
                return None
            raw = wav.readframes(wav.getnframes())
    except (wave.Error, EOFError, OSError):
        return None
    import array
    samples = array.array("h")
    samples.frombytes(raw[: len(raw) // 2 * 2])
    if not samples:
        return 0.0
    return math.sqrt(sum(s * s for s in samples) / len(samples)) / 32768.0


def mock_analyze_voice(path: str, scenario: str = "success",
                       delay_s: float | None = None) -> dict:
    started = time.perf_counter()
    time.sleep(MOCK_DELAY_S[c.VOICE] if delay_s is None else delay_s)
    forced = _forced(c.VOICE, scenario, started)
    if forced:
        return forced

    if path.lower().endswith(".wav"):
        rms = _wav_rms(path)
        if rms is not None and rms < 0.003:
            result = c.failure(c.VOICE, c.SILENT_AUDIO, "mock RMS below threshold")
            result["processing_time_s"] = round(time.perf_counter() - started, 3)
            result["mock"] = True
            return result

    return {
        "status": c.SUCCESS,
        "expression": c.EXPRESSIONS[_digest(path) % len(c.EXPRESSIONS)],
        "quality": "acceptable",
        "processing_time_s": round(time.perf_counter() - started, 3),
        "error_code": None,
        "message": None,
        "mock": True,
    }


def make_wav(seconds: float, amplitude: float = 0.3, rate: int = 16000) -> bytes:
    """Small helper for tests and demos: a mono 16-bit sine-tone WAV."""
    n = int(seconds * rate)
    import array
    samples = array.array("h", (int(amplitude * 32767 * math.sin(2 * math.pi * 220 * i / rate))
                                for i in range(n)))
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(samples.tobytes())
    return buffer.getvalue()
