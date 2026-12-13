"""RAVDESS-compatible 52-feature extraction."""

from __future__ import annotations

from math import gcd

import numpy as np
from scipy.fft import dct
from scipy.signal import resample_poly

from .config import (
    FFT_SIZE,
    HOP_SAMPLES,
    MEL_FILTERS,
    MFCC_COUNT,
    PRE_EMPHASIS,
    SAMPLE_RATE,
    WINDOW_SAMPLES,
)
from .io import VoiceInputError


def _resample(signal: np.ndarray, source_rate: int) -> np.ndarray:
    if source_rate == SAMPLE_RATE:
        return signal.astype(np.float64, copy=False)
    divisor = gcd(source_rate, SAMPLE_RATE)
    return resample_poly(
        signal,
        SAMPLE_RATE // divisor,
        source_rate // divisor,
    ).astype(np.float64, copy=False)


def extract_features(signal: np.ndarray, source_rate: int) -> np.ndarray:
    """Return the frozen 52-feature vector used by the baseline model."""

    resampled = _resample(signal, source_rate)
    if resampled.size < WINDOW_SAMPLES:
        raise VoiceInputError("TOO_SHORT", "Audio is too short for feature extraction.")

    emphasized = np.r_[resampled[0], resampled[1:] - PRE_EMPHASIS * resampled[:-1]]
    frames = np.lib.stride_tricks.sliding_window_view(
        emphasized, WINDOW_SAMPLES
    )[::HOP_SAMPLES]
    window = np.hanning(WINDOW_SAMPLES)
    power = np.abs(np.fft.rfft(frames * window, n=FFT_SIZE)) ** 2 / FFT_SIZE
    frequencies = np.fft.rfftfreq(FFT_SIZE, 1 / SAMPLE_RATE)

    mel_points = 700 * (
        10 ** (np.linspace(0, 2595 * np.log10(1 + 8000 / 700), MEL_FILTERS + 2) / 2595)
        - 1
    )
    lower = mel_points[:-2, None]
    center = mel_points[1:-1, None]
    upper = mel_points[2:, None]
    filters = np.maximum(
        0,
        np.minimum(
            (frequencies - lower) / (center - lower),
            (upper - frequencies) / (upper - center),
        ),
    )
    mfcc = dct(
        np.log(np.maximum(power @ filters.T, 1e-12)),
        axis=1,
        norm="ortho",
    )[:, :MFCC_COUNT]
    delta = np.gradient(mfcc, axis=0)
    stack = np.concatenate([mfcc, delta], axis=1)
    vector = np.r_[stack.mean(axis=0), stack.std(axis=0)]

    if vector.shape != (52,) or not np.isfinite(vector).all():
        raise VoiceInputError("LOW_SIGNAL_QUALITY", "Feature extraction produced invalid values.")
    return vector.astype(float)
