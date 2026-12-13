"""Live camera check: one guided recording, two independent analyses.

The browser records 40 s of silent, still face video, then a short spoken
sentence (talking moves the face and spoils the pulse signal, so the two
phases are separate). The recorder component returns both clips base64-encoded;
this module decodes them and hands each to the normal upload pipeline, so the
same validation, temp-file deletion and contract checks apply.
"""

from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import streamlit.components.v1 as components

from . import contract as c
from . import engines

_recorder = components.declare_component(
    "vitalsense_recorder", path=str(Path(__file__).with_name("recorder")))

VIDEO_SECONDS = 40
VOICE_SECONDS = 5
SENTENCE = "Kids are talking by the door."
VIDEO_EXTS = {"webm", "mp4"}


def recorder(key: str, video_seconds: int = VIDEO_SECONDS,
             voice_seconds: int = VOICE_SECONDS) -> dict[str, Any] | None:
    """Show the in-browser recorder; returns the recording payload once, else None."""
    return _recorder(video_seconds=video_seconds, voice_seconds=voice_seconds,
                     sentence=SENTENCE, key=key, default=None)


@dataclass(frozen=True)
class Recording:
    id: str
    video_name: str
    video: bytes
    audio: bytes


def _b64(value: Any) -> bytes:
    if not isinstance(value, str) or not value:
        return b""
    try:
        return base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError):
        return b""


def decode(payload: Any) -> Recording | None:
    """Turn the component's payload into bytes. Bad parts become empty bytes,
    which the normal validation reports as INVALID_FILE (never a crash)."""
    if not isinstance(payload, dict) or not payload.get("id"):
        return None
    ext = str(payload.get("video_ext", "")).lower()
    ext = ext if ext in VIDEO_EXTS else "webm"
    return Recording(
        id=str(payload["id"])[:64],
        video_name=f"live.{ext}",
        video=_b64(payload.get("video_b64")),
        audio=_b64(payload.get("audio_b64")),
    )


def analyse(rec: Recording, scenario: dict[str, str] | None = None) -> dict[str, dict]:
    """Run the two workflows separately; one failing never affects the other (R4)."""
    scenario = scenario or {}
    return {
        c.VIDEO: engines.run(c.VIDEO, rec.video_name, rec.video,
                             mock_scenario=scenario.get(c.VIDEO, "success")),
        c.VOICE: engines.run(c.VOICE, "live.wav", rec.audio,
                             mock_scenario=scenario.get(c.VOICE, "success")),
    }


def analyse_payload(payload: Any,
                    scenario: dict[str, str] | None = None) -> dict[str, dict]:
    """Analyse one component payload and always return visible result states.

    The Streamlit component can rerun with an incomplete value if the browser
    recording is interrupted or its payload is malformed. Previously the UI
    silently returned when the id was missing, leaving the user with no result
    or explanation. Map that case to normal INVALID_FILE cards instead.
    """
    rec = decode(payload)
    if rec is None:
        message = "The browser recorder returned an incomplete recording."
        return {
            c.VIDEO: c.failure(c.VIDEO, c.INVALID_FILE, message),
            c.VOICE: c.failure(c.VOICE, c.INVALID_FILE, message),
        }
    return analyse(rec, scenario)
