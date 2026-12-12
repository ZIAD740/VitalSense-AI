"""Optional session history (work plan R10).

Keeps only derived values — time, workflow, BPM or expression label, and status —
never media, signals or file names. It lives in the browser session only and is
gone when the session ends or the user presses "Clear history".
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from . import contract as c

MAX_ENTRIES = 20
ALLOWED_FIELDS = ("time", "workflow", "result", "quality", "status")


def entry(kind: str, result: dict[str, Any], now: dt.datetime | None = None) -> dict[str, str]:
    """Reduce a contract result to the fields history may keep."""
    now = now or dt.datetime.now()
    if result.get("status") == c.SUCCESS:
        value = (f'{result["heart_rate_bpm"]:.0f} BPM' if kind == c.VIDEO
                 else str(result["expression"]))
    else:
        value = "Unable to assess"
    return {
        "time": now.strftime("%H:%M:%S"),
        "workflow": "Heart rate" if kind == c.VIDEO else "Vocal expression",
        "result": value,
        "quality": result.get("quality") or "—",
        "status": str(result.get("status")),
    }


def add(history: list[dict[str, str]], kind: str, result: dict[str, Any],
        now: dt.datetime | None = None) -> list[dict[str, str]]:
    """Return a new history list with this result first, capped at MAX_ENTRIES."""
    return ([entry(kind, result, now)] + list(history))[:MAX_ENTRIES]
