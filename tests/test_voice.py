from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

from src.voice.config import SAMPLE_RATE
from src.voice.engine import analyze_voice
from src.voice.features import extract_features
from src.voice.io import VoiceInputError, decode_wav
from src.voice.model import reset_model_cache
from src.voice import model as voice_model
from src.voice.quality import validate_quality


def write_wav(path: Path, seconds: float = 3.0, amplitude: float = 0.2) -> None:
    samples = np.arange(int(SAMPLE_RATE * seconds)) / SAMPLE_RATE
    signal = amplitude * np.sin(2 * np.pi * 220 * samples)
    pcm = np.asarray(signal * 32767, dtype="<i2")
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SAMPLE_RATE)
        handle.writeframes(pcm.tobytes())


def test_feature_vector_matches_baseline_shape() -> None:
    samples = np.sin(2 * np.pi * 220 * np.arange(SAMPLE_RATE * 3) / SAMPLE_RATE)
    vector = extract_features(samples, SAMPLE_RATE)
    assert vector.shape == (52,)
    assert np.isfinite(vector).all()


def test_silence_is_rejected() -> None:
    with np.testing.assert_raises(VoiceInputError) as captured:
        validate_quality(np.zeros(SAMPLE_RATE * 3))
    assert captured.exception.code == "SILENT_AUDIO"


def test_short_wav_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "short.wav"
    write_wav(path, seconds=1.0)
    result = analyze_voice(str(path))
    assert result["status"] == "rejected"
    assert result["error_code"] == "TOO_SHORT"
    assert result["expression"] is None


def test_corrupt_wav_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "corrupt.wav"
    path.write_bytes(b"RIFF\x10\x00\x00\x00WAVEjunk")
    result = analyze_voice(str(path))
    assert result["status"] == "error"
    assert result["error_code"] == "INVALID_FILE"
    assert result["expression"] is None


def test_silent_wav_is_rejected_by_engine(tmp_path: Path) -> None:
    path = tmp_path / "silent.wav"
    write_wav(path, amplitude=0.0)
    result = analyze_voice(str(path))
    assert result["status"] == "rejected"
    assert result["error_code"] == "SILENT_AUDIO"
    assert result["expression"] is None


def test_real_engine_returns_schema_valid_result(tmp_path: Path) -> None:
    reset_model_cache()
    path = tmp_path / "valid.wav"
    write_wav(path)
    result = analyze_voice(str(path))
    assert result["status"] in {"success", "rejected", "error"}
    assert isinstance(result["processing_time_s"], float)
    assert result["expression"] in {"Neutral", "Happy", "Sad", "Angry", None}
    if result["status"] == "success":
        assert result["quality"] == "acceptable"
        assert result["error_code"] is None


def test_model_is_cached_between_calls(tmp_path: Path, monkeypatch) -> None:
    reset_model_cache()
    original_load = voice_model.joblib.load
    load_count = 0

    def counted_load(path):
        nonlocal load_count
        load_count += 1
        return original_load(path)

    monkeypatch.setattr(voice_model.joblib, "load", counted_load)
    first = tmp_path / "first.wav"
    second = tmp_path / "second.wav"
    write_wav(first)
    write_wav(second)
    first_result = analyze_voice(str(first))
    second_result = analyze_voice(str(second))
    assert first_result["expression"] is not None
    assert second_result["expression"] is not None
    assert load_count == 1
    reset_model_cache()


def test_decode_wav_mixes_stereo_to_mono(tmp_path: Path) -> None:
    path = tmp_path / "stereo.wav"
    samples = np.zeros((SAMPLE_RATE * 3, 2), dtype="<i2")
    samples[:, 0] = 1000
    samples[:, 1] = -1000
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(2)
        handle.setsampwidth(2)
        handle.setframerate(SAMPLE_RATE)
        handle.writeframes(samples.tobytes())
    decoded, rate = decode_wav(path)
    assert rate == SAMPLE_RATE
    assert decoded.shape == (SAMPLE_RATE * 3,)
    assert np.allclose(decoded, 0)
