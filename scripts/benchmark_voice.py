"""Benchmark cold and warm standalone Voice inference on a generated WAV."""

from __future__ import annotations

import sys
import tempfile
import wave
from pathlib import Path
from time import perf_counter

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.voice import analyze_voice
from src.voice.config import SAMPLE_RATE
from src.voice.model import reset_model_cache


def write_fixture(path: Path) -> None:
    time = np.arange(SAMPLE_RATE * 3) / SAMPLE_RATE
    signal = 0.2 * np.sin(2 * np.pi * 220 * time)
    pcm = np.asarray(signal * 32767, dtype="<i2")
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SAMPLE_RATE)
        handle.writeframes(pcm.tobytes())


def main() -> None:
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "voice_benchmark.wav"
        write_fixture(path)

        reset_model_cache()
        start = perf_counter()
        cold_result = analyze_voice(str(path))
        cold_seconds = perf_counter() - start

        warm_seconds = []
        for _ in range(10):
            start = perf_counter()
            analyze_voice(str(path))
            warm_seconds.append(perf_counter() - start)

        print(f"cold_status={cold_result['status']}")
        print(f"cold_wall_s={cold_seconds:.6f}")
        print(f"warm_mean_s={np.mean(warm_seconds):.6f}")
        print(f"warm_p95_s={np.percentile(warm_seconds, 95):.6f}")
        print(f"warm_max_s={max(warm_seconds):.6f}")


if __name__ == "__main__":
    main()
