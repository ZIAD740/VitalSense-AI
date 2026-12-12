"""Constants and result normalisation for docs/interface_contract.md."""

from __future__ import annotations

from typing import Any

SUCCESS, REJECTED, ERROR = "success", "rejected", "error"
STATUSES = {SUCCESS, REJECTED, ERROR}

INVALID_FILE = "INVALID_FILE"
UNSUPPORTED_FORMAT = "UNSUPPORTED_FORMAT"
TOO_SHORT = "TOO_SHORT"
TOO_LARGE = "TOO_LARGE"
NO_FACE = "NO_FACE"
LOW_SIGNAL_QUALITY = "LOW_SIGNAL_QUALITY"
SILENT_AUDIO = "SILENT_AUDIO"
PROCESSING_ERROR = "PROCESSING_ERROR"

ERROR_CODES = {
    INVALID_FILE, UNSUPPORTED_FORMAT, TOO_SHORT, TOO_LARGE, NO_FACE,
    LOW_SIGNAL_QUALITY, SILENT_AUDIO, PROCESSING_ERROR,
}

EXPRESSIONS = ("Neutral", "Happy", "Sad", "Angry")

VIDEO, VOICE = "video", "voice"
VALUE_FIELD = {VIDEO: "heart_rate_bpm", VOICE: "expression"}


def failure(kind: str, error_code: str, message: str | None = None,
            status: str | None = None) -> dict[str, Any]:
    """Build a contract-shaped failure result (never contains a health value)."""
    if status is None:
        status = REJECTED if error_code in {
            TOO_SHORT, NO_FACE, LOW_SIGNAL_QUALITY, SILENT_AUDIO} else ERROR
    result: dict[str, Any] = {
        "status": status,
        VALUE_FIELD[kind]: None,
        "quality": None,
        "processing_time_s": 0.0,
        "error_code": error_code,
        "message": message,
    }
    if kind == VIDEO:
        result["algorithm"] = None
    return result


def normalize(kind: str, raw: Any) -> dict[str, Any]:
    """Check an engine's return value against the contract.

    Anything malformed becomes PROCESSING_ERROR, and a health value is
    stripped from any non-success result so it can never be displayed.
    """
    if not isinstance(raw, dict):
        return failure(kind, PROCESSING_ERROR, "engine returned a non-dict result")

    status = raw.get("status")
    if status not in STATUSES:
        return failure(kind, PROCESSING_ERROR, "engine returned an unknown status")

    field = VALUE_FIELD[kind]
    result = dict(raw)
    result.setdefault("quality", None)
    result.setdefault("processing_time_s", 0.0)
    result.setdefault("error_code", None)
    result.setdefault("message", None)

    if status == SUCCESS:
        value = result.get(field)
        if kind == VIDEO and not isinstance(value, (int, float)):
            return failure(kind, PROCESSING_ERROR, "success without numeric heart_rate_bpm")
        if kind == VOICE and value not in EXPRESSIONS:
            return failure(kind, PROCESSING_ERROR, "success without a supported expression")
        result["error_code"] = None
    else:
        result[field] = None
        result.pop("signal", None)
        if result["error_code"] not in ERROR_CODES:
            result["error_code"] = PROCESSING_ERROR
    return result
