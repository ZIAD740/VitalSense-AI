"""Audio quality checks used before model inference."""

from __future__ import annotations

import numpy as np

from .config import CLIPPING_RATIO_LIMIT, MIN_RMS
from .io import VoiceInputError


def validate_quality(signal: np.ndarray) -> None:
    """Reject silent, clipped or otherwise invalid decoded audio."""

    if signal.size == 0 or not np.isfinite(signal).all():
        raise VoiceInputError("INVALID_FILE", "Audio contains invalid samples.")

    rms = float(np.sqrt(np.mean(np.square(signal))))
    if rms < MIN_RMS:
        raise VoiceInputError("SILENT_AUDIO", "Audio level is too low for analysis.")

    clipping_ratio = float(np.mean(np.abs(signal) >= 0.999969))
    if clipping_ratio > CLIPPING_RATIO_LIMIT:
        raise VoiceInputError("LOW_SIGNAL_QUALITY", "Audio contains excessive clipping.")
