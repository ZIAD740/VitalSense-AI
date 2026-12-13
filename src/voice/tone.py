"""Tone and prosody feature extraction for research experiments.

This module is intentionally separate from the frozen 52-feature production baseline.
It extracts interpretable acoustic features without speech-to-text or word detection.
"""

from __future__ import annotations

from math import gcd

import numpy as np
from scipy.signal import resample_poly

from .config import HOP_SAMPLES, SAMPLE_RATE, WINDOW_SAMPLES
from .io import VoiceInputError

_MIN_PITCH_HZ = 50.0
_MAX_PITCH_HZ = 400.0
_ROLLOFF_FRACTION = 0.85
_EPSILON = 1e-12


def tone_feature_names() -> tuple[str, ...]:
    """Return the stable order of the extracted tone/prosody features."""

    names: list[str] = []
    for family in (
        "rms",
        "zcr",
        "spectral_centroid",
        "spectral_bandwidth",
        "spectral_rolloff",
        "pitch_hz",
        "pitch_confidence",
    ):
        names.extend(f"{family}_{stat}" for stat in _STATS)
    names.extend(("rms_slope", "pitch_hz_slope", "spectral_centroid_slope"))
    names.extend(("duration_s", "voiced_ratio", "pause_ratio"))
    return tuple(names)


_STATS = ("mean", "std", "median", "min", "max")


def _resample(signal: np.ndarray, source_rate: int) -> np.ndarray:
    if source_rate <= 0:
        raise VoiceInputError("INVALID_FILE", "Audio sample rate is invalid.")
    if source_rate == SAMPLE_RATE:
        return signal.astype(np.float64, copy=False)
    divisor = gcd(source_rate, SAMPLE_RATE)
    return resample_poly(
        signal,
        SAMPLE_RATE // divisor,
        source_rate // divisor,
    ).astype(np.float64, copy=False)


def _frames(signal: np.ndarray) -> np.ndarray:
    if signal.size < WINDOW_SAMPLES:
        raise VoiceInputError("TOO_SHORT", "Audio is too short for tone extraction.")
    framed = np.lib.stride_tricks.sliding_window_view(signal, WINDOW_SAMPLES)[
        ::HOP_SAMPLES
    ]
    return framed * np.hanning(WINDOW_SAMPLES)


def _statistics(values: np.ndarray) -> list[float]:
    finite = values[np.isfinite(values)]
    if finite.size == 0:
        return [0.0] * len(_STATS)
    return [
        float(np.mean(finite)),
        float(np.std(finite)),
        float(np.median(finite)),
        float(np.min(finite)),
        float(np.max(finite)),
    ]


def _slope(values: np.ndarray) -> float:
    finite_mask = np.isfinite(values)
    if np.count_nonzero(finite_mask) < 2:
        return 0.0
    x = np.flatnonzero(finite_mask).astype(float)
    y = values[finite_mask]
    return float(np.polyfit(x, y, 1)[0])


def _pitch(frame: np.ndarray) -> tuple[float, float]:
    centered = frame - np.mean(frame)
    energy = float(np.dot(centered, centered))
    if energy <= _EPSILON:
        return float("nan"), 0.0

    autocorrelation = np.correlate(centered, centered, mode="full")[
        len(centered) - 1 :
    ]
    min_lag = max(1, int(SAMPLE_RATE / _MAX_PITCH_HZ))
    max_lag = min(len(autocorrelation) - 1, int(SAMPLE_RATE / _MIN_PITCH_HZ))
    if max_lag <= min_lag:
        return float("nan"), 0.0
    search = autocorrelation[min_lag : max_lag + 1]
    index = int(np.argmax(search))
    peak = float(search[index])
    confidence = peak / max(float(autocorrelation[0]), _EPSILON)
    if confidence < 0.30:
        return float("nan"), max(0.0, confidence)
    lag = min_lag + index
    return float(SAMPLE_RATE / lag), max(0.0, min(1.0, confidence))


def extract_tone_features(signal: np.ndarray, source_rate: int) -> np.ndarray:
    """Return a finite, stable tone/prosody feature vector.

    The feature vector contains frame-level RMS, zero-crossing, spectral centroid,
    spectral bandwidth, spectral roll-off, pitch and pitch-confidence statistics,
    followed by temporal slopes and duration/voicing/pause ratios. It is intended for
    actor-disjoint research experiments and is not wired into live inference yet.
    """

    if signal.ndim != 1 or signal.size == 0 or not np.isfinite(signal).all():
        raise VoiceInputError("INVALID_FILE", "Audio samples must be finite mono values.")

    resampled = _resample(signal, source_rate)
    frames = _frames(resampled)
    raw_rms = np.sqrt(np.mean(np.square(frames), axis=1))
    threshold = max(float(np.max(raw_rms)) * 0.10, 1e-4)
    voiced = raw_rms >= threshold
    pause_ratio = float(np.mean(~voiced))

    signs = np.signbit(frames[:, 1:]) != np.signbit(frames[:, :-1])
    zcr = np.mean(signs, axis=1)

    spectrum = np.abs(np.fft.rfft(frames, n=512)) ** 2
    frequencies = np.fft.rfftfreq(512, 1 / SAMPLE_RATE)
    spectrum_sum = np.maximum(np.sum(spectrum, axis=1), _EPSILON)
    centroid = np.sum(spectrum * frequencies, axis=1) / spectrum_sum
    bandwidth = np.sqrt(
        np.sum(spectrum * (frequencies[None, :] - centroid[:, None]) ** 2, axis=1)
        / spectrum_sum
    )
    cumulative = np.cumsum(spectrum, axis=1)
    rolloff_target = _ROLLOFF_FRACTION * cumulative[:, -1]
    rolloff = frequencies[np.argmax(cumulative >= rolloff_target[:, None], axis=1)]

    pitches = []
    confidences = []
    for frame, is_voiced in zip(frames, voiced, strict=True):
        pitch, confidence = _pitch(frame)
        if not is_voiced:
            pitch = float("nan")
            confidence = 0.0
        pitches.append(pitch)
        confidences.append(confidence)
    pitch_array = np.asarray(pitches, dtype=float)
    confidence_array = np.asarray(confidences, dtype=float)

    values: list[float] = []
    for feature in (
        raw_rms,
        zcr,
        centroid,
        bandwidth,
        rolloff,
        pitch_array,
        confidence_array,
    ):
        values.extend(_statistics(feature))
    values.extend(
        (
            _slope(raw_rms),
            _slope(pitch_array),
            _slope(centroid),
            float(resampled.size / SAMPLE_RATE),
            float(np.mean(np.isfinite(pitch_array))),
            pause_ratio,
        )
    )

    vector = np.asarray(values, dtype=float)
    if vector.shape != (len(tone_feature_names()),) or not np.isfinite(vector).all():
        raise VoiceInputError(
            "LOW_SIGNAL_QUALITY",
            "Tone extraction produced invalid features.",
        )
    return vector
