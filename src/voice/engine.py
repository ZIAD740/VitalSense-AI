"""Public Voice inference orchestration."""

from __future__ import annotations

from time import perf_counter

from .config import CLASSES
from .features import extract_features
from .io import VoiceInputError, decode_wav
from .model import load_model
from .quality import validate_quality


def _result(
    *,
    started: float,
    status: str,
    quality: str | None,
    expression: str | None,
    error_code: str | None,
    message: str | None,
) -> dict[str, object]:
    return {
        "status": status,
        "expression": expression,
        "quality": quality,
        "processing_time_s": float(perf_counter() - started),
        "error_code": error_code,
        "message": message,
    }


def analyze_voice(path: str) -> dict[str, object]:
    """Analyze one supported audio file without training or UI dependencies."""

    started = perf_counter()
    try:
        signal, source_rate = decode_wav(path)
        validate_quality(signal)
        vector = extract_features(signal, source_rate)
        prediction = load_model().predict(vector.reshape(1, -1))[0]
        expression = str(prediction)
        if expression not in CLASSES:
            return _result(
                started=started,
                status="error",
                quality=None,
                expression=None,
                error_code="PROCESSING_ERROR",
                message="Model returned an unsupported expression label.",
            )
        return _result(
            started=started,
            status="success",
            quality="acceptable",
            expression=expression,
            error_code=None,
            message=None,
        )
    except VoiceInputError as exc:
        quality = "low" if exc.code in {"SILENT_AUDIO", "LOW_SIGNAL_QUALITY"} else None
        return _result(
            started=started,
            status="rejected" if exc.code in {"TOO_SHORT", "SILENT_AUDIO", "LOW_SIGNAL_QUALITY"} else "error",
            quality=quality,
            expression=None,
            error_code=exc.code,
            message=exc.message,
        )
    except (FileNotFoundError, OSError):
        return _result(
            started=started,
            status="error",
            quality=None,
            expression=None,
            error_code="INVALID_FILE",
            message="Audio file cannot be accessed.",
        )
    except Exception:  # noqa: BLE001 - public API must map unexpected failures
        return _result(
            started=started,
            status="error",
            quality=None,
            expression=None,
            error_code="PROCESSING_ERROR",
            message="Voice processing failed.",
        )
