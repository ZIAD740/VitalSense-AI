"""Trusted process-level model loading."""

from __future__ import annotations

from typing import Any

import joblib

from .config import MODEL_PATH

_MODEL: Any | None = None


def load_model() -> Any:
    """Load the fitted model once per process."""

    global _MODEL
    if _MODEL is None:
        if not MODEL_PATH.is_file():
            raise FileNotFoundError(f"Voice model is missing: {MODEL_PATH}")
        _MODEL = joblib.load(MODEL_PATH)
    return _MODEL


def reset_model_cache() -> None:
    """Reset the cache for isolated tests."""

    global _MODEL
    _MODEL = None
