"""User-facing wording (to be reviewed by Tala for health-related claims).

Messages say what to do next; they never show stack traces, paths or
diagnostic interpretations.
"""

from __future__ import annotations

from . import contract as c

_VIDEO = {
    c.INVALID_FILE: "We couldn't read this video. Please record it again and re-upload.",
    c.UNSUPPORTED_FORMAT: "This file type isn't supported. Please upload an MP4, MOV or AVI video.",
    c.TOO_SHORT: "The video is too short. Please record at least 40 seconds.",
    c.TOO_LARGE: "The video file is too large (max 200 MB). Try a lower camera resolution.",
    c.NO_FACE: "We couldn't find your face clearly. Face the camera, keep your whole face in frame and try again.",
    c.LOW_SIGNAL_QUALITY: "The video wasn't steady or bright enough for a reliable reading. "
                          "Use even light on your face, rest the phone on a surface, stay still and try again.",
    c.PROCESSING_ERROR: "Something went wrong while analysing the video. Please try again.",
}

_VOICE = {
    c.INVALID_FILE: "We couldn't read this recording. Please record again.",
    c.UNSUPPORTED_FORMAT: "This file type isn't supported. Please use WAV, M4A or MP3.",
    c.TOO_SHORT: "The recording is too short. Please speak for at least 3 seconds.",
    c.TOO_LARGE: "The audio file is too large (max 10 MB).",
    c.SILENT_AUDIO: "We couldn't hear any speech. Check the microphone and speak a little louder.",
    c.LOW_SIGNAL_QUALITY: "There was too much background noise. Move somewhere quieter and record again.",
    c.PROCESSING_ERROR: "Something went wrong while analysing the recording. Please try again.",
}

_GENERIC = "Analysis could not be completed. Please try again."


def for_result(kind: str, result: dict) -> str:
    table = _VIDEO if kind == c.VIDEO else _VOICE
    return table.get(result.get("error_code"), _GENERIC)
