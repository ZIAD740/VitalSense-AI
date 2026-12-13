"""Standalone interface for the VitalSense video workflow."""
from pathlib import Path
from time import perf_counter

from .decoder import decode
from .dsp import VideoProblem, analyze_rgb


def _analyze(path, info):
    started = perf_counter()
    result = dict(status="error", heart_rate_bpm=None, quality=None, algorithm="CHROM",
                  error_code=None, message=None)
    try:
        if not isinstance(path, str) or not path or "\x00" in path:
            raise VideoProblem("INVALID_FILE", "A readable local video is required.")
        times, rgb, interval = decode(Path(path), info)
        dsp_start = perf_counter()
        pulse = analyze_rgb(times, rgb, final_frame_interval=interval, diagnostics=info)
        info["signal_time_s"] = perf_counter() - dsp_start
        result.update(status="success", quality="acceptable", heart_rate_bpm=pulse.bpm,
                      signal=dict(time_s=pulse.grid.tolist(), value=pulse.filtered.tolist()))
    except VideoProblem as problem:
        result.update(error_code=problem.code, message=str(problem))
        if problem.code in {"TOO_SHORT", "NO_FACE", "LOW_SIGNAL_QUALITY"}:
            result.update(status="rejected", quality="low")
    except OSError:
        result.update(error_code="INVALID_FILE", message="The video could not be read.")
    except Exception:
        result.update(error_code="PROCESSING_ERROR", message="Video processing failed.")
    result["processing_time_s"] = perf_counter() - started
    return result


def analyze_video(path: str) -> dict:
    """Estimate pulse rate from a local recording. The caller owns the input file."""
    return _analyze(path, {})

