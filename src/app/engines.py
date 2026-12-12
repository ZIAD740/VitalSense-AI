"""Engine invocation layer (work plan U08, B02).

Uses the real engines when their packages exist (src/video, src/voice, owned
by Ziad and Moustafa) and falls back to clearly marked mocks otherwise.
Each call: validate -> private temp file -> engine -> normalise -> delete.
The two workflows share nothing, so one failing cannot affect the other.
"""

from __future__ import annotations

import time
from typing import Any, Callable

from . import contract as c
from . import media, mocks


def _load(kind: str) -> tuple[Callable[..., dict], bool]:
    try:
        if kind == c.VIDEO:
            from src.video import analyze_video as fn  # type: ignore[import-not-found]
        else:
            from src.voice import analyze_voice as fn  # type: ignore[import-not-found]
        return fn, False
    except ImportError:
        return (mocks.mock_analyze_video if kind == c.VIDEO
                else mocks.mock_analyze_voice), True


def engine_is_mock(kind: str) -> bool:
    return _load(kind)[1]


def run(kind: str, filename: str | None, data: bytes,
        mock_scenario: str = "success") -> dict[str, Any]:
    """Analyse one upload end to end. Never raises; always returns a contract dict."""
    started = time.perf_counter()
    temp_path = None
    try:
        check = media.validate(kind, filename, data)
        if not check.ok:
            result = c.failure(kind, check.error_code, check.detail)
        else:
            temp_path = media.write_temp(data, check.extension)
            engine, is_mock = _load(kind)
            try:
                raw = (engine(str(temp_path), scenario=mock_scenario) if is_mock
                       else engine(str(temp_path)))
            except Exception as exc:  # engine bug: hide details from the user
                raw = c.failure(kind, c.PROCESSING_ERROR, type(exc).__name__)
            result = c.normalize(kind, raw)
    except Exception as exc:  # app-layer failure (e.g. temp disk full): same safe result
        result = c.failure(kind, c.PROCESSING_ERROR, type(exc).__name__)
    finally:
        deleted = media.delete(temp_path)
    result["raw_media_deleted"] = deleted
    result["total_time_s"] = round(time.perf_counter() - started, 3)
    return result
