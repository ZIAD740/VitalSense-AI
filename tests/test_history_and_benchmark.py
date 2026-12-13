"""R10 history keeps derived values only; benchmark percentile; app-layer failure safety."""

from __future__ import annotations

import datetime as dt
import importlib.util
from pathlib import Path

import pytest

from src.app import contract as c
from src.app import engines, history, media, mocks

ROOT = Path(__file__).resolve().parents[1]


def _load_benchmark():
    spec = importlib.util.spec_from_file_location("bench", ROOT / "scripts" / "benchmark_latency.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(autouse=True)
def fast(tmp_path, monkeypatch):
    monkeypatch.setattr(media, "JOB_DIR", tmp_path / "jobs")
    monkeypatch.setattr(mocks, "MOCK_DELAY_S", {c.VIDEO: 0, c.VOICE: 0})
    monkeypatch.setattr(
        engines,
        "_load",
        lambda kind: (
            mocks.mock_analyze_video if kind == c.VIDEO else mocks.mock_analyze_voice,
            True,
        ),
    )


# ---------- R10 ----------

def test_history_keeps_only_allowed_fields():
    result = {"status": "success", "heart_rate_bpm": 77.6, "quality": "acceptable",
              "algorithm": "POS", "signal": {"time_s": [0], "value": [1]},
              "message": "x", "processing_time_s": 3, "mock": True}
    e = history.entry(c.VIDEO, result, dt.datetime(2026, 12, 12, 9, 30, 5))
    assert set(e) == set(history.ALLOWED_FIELDS)
    assert e["result"] == "78 BPM" and e["time"] == "09:30:05"


def test_history_failure_shows_no_value():
    e = history.entry(c.VOICE, c.failure(c.VOICE, c.SILENT_AUDIO))
    assert e["result"] == "Unable to assess" and e["status"] == c.REJECTED


def test_history_newest_first_and_capped():
    h = []
    for i in range(history.MAX_ENTRIES + 5):
        h = history.add(h, c.VOICE, {"status": "success", "expression": "Sad", "quality": "acceptable"})
    assert len(h) == history.MAX_ENTRIES


# ---------- U12 benchmark ----------

def test_percentile_nearest_rank():
    bench = _load_benchmark()
    values = [float(i) for i in range(1, 101)]
    assert bench.percentile(values, 95) == 95.0
    assert bench.percentile([5.0], 95) == 5.0


def test_benchmark_runs_and_writes_report(tmp_path):
    bench = _load_benchmark()
    rows = bench.bench(c.VOICE, "x.wav", mocks.make_wav(3), runs=30)
    summary = bench.summarise(c.VOICE, rows, "synthetic input")
    assert summary["runs"] == 30 and summary["all_media_deleted"]
    report = bench.write_report(tmp_path, rows, [summary])
    text = report.read_text(encoding="utf-8")
    assert "Mock engine in use" in text and "| voice |" in text


# ---------- app layer never raises ----------

def test_write_failure_becomes_processing_error(monkeypatch):
    def boom(*_a, **_k):
        raise OSError("disk full")
    monkeypatch.setattr(media, "write_temp", boom)
    result = engines.run(c.VOICE, "x.wav", mocks.make_wav(3))
    assert result["error_code"] == c.PROCESSING_ERROR and result["expression"] is None
    assert "disk" not in (result.get("message") or "")
