"""Shared-layer tests: R4 independence, R7 deletion, R9 malformed inputs, contract."""

from __future__ import annotations

import os
import time

import pytest

from src.app import contract as c
from src.app import engines, media, mocks

FAKE_MP4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 200
FAKE_AVI = b"RIFF\x00\x00\x00\x00AVI LIST" + b"\x00" * 200


@pytest.fixture(autouse=True)
def isolated_jobs(tmp_path, monkeypatch):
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
    return tmp_path / "jobs"


def leftover(job_dir):
    return list(job_dir.iterdir()) if job_dir.exists() else []


# ---------- R9: malformed / short / silent inputs give actionable status ----------

@pytest.mark.parametrize("kind,name,data,code", [
    (c.VIDEO, "clip.mp4", b"", c.INVALID_FILE),
    (c.VIDEO, "clip.exe", FAKE_MP4, c.UNSUPPORTED_FORMAT),
    (c.VIDEO, "clip.mp4", b"not a video at all, just text....", c.UNSUPPORTED_FORMAT),
    (c.VIDEO, None, FAKE_MP4, c.UNSUPPORTED_FORMAT),
    (c.VOICE, "a.wav", b"RIFF\x10\x00\x00\x00WAVEjunk", c.INVALID_FILE),
    (c.VOICE, "a.wav", mocks.make_wav(0.5), c.TOO_SHORT),
    (c.VOICE, "a.wav", mocks.make_wav(20), c.INVALID_FILE),
    (c.VOICE, "a.mp3", FAKE_MP4, c.UNSUPPORTED_FORMAT),
    (c.VOICE, "a.m4a", FAKE_MP4, c.UNSUPPORTED_FORMAT),
    (c.VOICE, "a.wav", mocks.make_wav(4, amplitude=0.0), c.SILENT_AUDIO),
], ids=["empty", "bad-ext", "fake-mp4", "no-name", "bad-wav", "short-wav",
        "long-wav", "mp3-unsupported", "m4a-unsupported", "silent-wav"])
def test_bad_inputs_return_actionable_codes(kind, name, data, code, isolated_jobs):
    result = engines.run(kind, name, data)
    assert result["status"] in (c.REJECTED, c.ERROR)
    assert result["error_code"] == code
    assert result[c.VALUE_FIELD[kind]] is None
    assert leftover(isolated_jobs) == []


def test_too_large(monkeypatch):
    monkeypatch.setitem(media.LIMITS, c.VIDEO, media.Limits((".mp4",), 100))
    result = engines.run(c.VIDEO, "x.mp4", FAKE_MP4)
    assert result["error_code"] == c.TOO_LARGE


@pytest.mark.parametrize("scenario", [s for s in mocks.VIDEO_SCENARIOS if s != "success"])
def test_every_video_failure_scenario(scenario, isolated_jobs):
    result = engines.run(c.VIDEO, "x.avi", FAKE_AVI, mock_scenario=scenario)
    expected = c.PROCESSING_ERROR if scenario == "crash" else scenario
    assert result["error_code"] == expected
    assert result["heart_rate_bpm"] is None
    assert result["raw_media_deleted"] and leftover(isolated_jobs) == []


@pytest.mark.parametrize("scenario", [s for s in mocks.VOICE_SCENARIOS if s != "success"])
def test_every_voice_failure_scenario(scenario, isolated_jobs):
    result = engines.run(c.VOICE, "x.wav", mocks.make_wav(4), mock_scenario=scenario)
    expected = c.PROCESSING_ERROR if scenario == "crash" else scenario
    assert result["error_code"] == expected
    assert result["expression"] is None
    assert leftover(isolated_jobs) == []


def test_crash_message_hides_internals():
    result = engines.run(c.VOICE, "x.wav", mocks.make_wav(4), mock_scenario="crash")
    assert "mock engine crash" not in (result.get("message") or "")
    assert os.sep not in (result.get("message") or "")


# ---------- success path + R7 deletion ----------

def test_success_paths_and_deletion(isolated_jobs):
    v = engines.run(c.VIDEO, "face.mp4", FAKE_MP4)
    a = engines.run(c.VOICE, "voice.wav", mocks.make_wav(4))
    assert v["status"] == c.SUCCESS and 40 <= v["heart_rate_bpm"] <= 200
    assert a["status"] == c.SUCCESS and a["expression"] in c.EXPRESSIONS
    assert v["mock"] and a["mock"]
    assert v["raw_media_deleted"] and a["raw_media_deleted"]
    assert leftover(isolated_jobs) == []


def test_temp_names_never_use_upload_name(isolated_jobs, monkeypatch):
    seen = {}

    def spy(path, scenario="success"):
        seen["path"] = path
        return mocks.mock_analyze_video(path, scenario, delay_s=0)

    monkeypatch.setattr(engines, "_load", lambda kind: (spy, True))
    engines.run(c.VIDEO, "../../secret name.mp4", FAKE_MP4)
    assert "secret" not in seen["path"] and ".." not in os.path.basename(seen["path"])
    assert os.path.dirname(seen["path"]) == str(isolated_jobs)


def test_real_voice_engine_integrates_through_app_wrapper(isolated_jobs, monkeypatch):
    from src.voice import analyze_voice

    monkeypatch.setattr(engines, "_load", lambda _kind: (analyze_voice, False))
    result = engines.run(c.VOICE, "voice.wav", mocks.make_wav(4))
    assert result["status"] == c.SUCCESS
    assert result["expression"] in c.EXPRESSIONS
    assert "mock" not in result
    assert result["processing_time_s"] > 0
    assert result["total_time_s"] >= result["processing_time_s"]
    assert result["raw_media_deleted"]
    assert leftover(isolated_jobs) == []


def test_temp_media_is_deleted_when_analysis_is_interrupted(isolated_jobs, monkeypatch):
    def interrupt(_path):
        raise KeyboardInterrupt

    monkeypatch.setattr(engines, "_load", lambda _kind: (interrupt, False))
    with pytest.raises(KeyboardInterrupt):
        engines.run(c.VOICE, "voice.wav", mocks.make_wav(4))
    assert leftover(isolated_jobs) == []


def test_sweep_removes_stale_files(isolated_jobs):
    stale = media.write_temp(b"x", ".wav")
    fresh = media.write_temp(b"y", ".wav")
    old = time.time() - 11 * 60
    os.utime(stale, (old, old))
    assert media.sweep_stale() == 1
    assert not stale.exists() and fresh.exists()


# ---------- R4: workflow independence (4 cases) ----------

@pytest.mark.parametrize("video_s,voice_s", [
    ("success", None),          # video only
    (None, "success"),          # voice only
    ("crash", "success"),       # video fails, voice succeeds
    ("success", "crash"),       # voice fails, video succeeds
])
def test_workflow_independence(video_s, voice_s):
    v = engines.run(c.VIDEO, "x.mp4", FAKE_MP4, video_s) if video_s else None
    a = engines.run(c.VOICE, "x.wav", mocks.make_wav(4), voice_s) if voice_s else None
    if video_s == "success":
        assert v["status"] == c.SUCCESS
    if voice_s == "success":
        assert a["status"] == c.SUCCESS
    if video_s == "crash":
        assert v["error_code"] == c.PROCESSING_ERROR
    if voice_s == "crash":
        assert a["error_code"] == c.PROCESSING_ERROR


# ---------- contract normalisation ----------

def test_normalize_strips_value_from_failures():
    raw = {"status": "rejected", "heart_rate_bpm": 80, "error_code": "NO_FACE",
           "signal": {"time_s": [0], "value": [0]}}
    out = c.normalize(c.VIDEO, raw)
    assert out["heart_rate_bpm"] is None and "signal" not in out


@pytest.mark.parametrize("raw", [
    None, [], {"status": "ok"}, {"status": "success", "heart_rate_bpm": "80"},
])
def test_normalize_rejects_malformed_video(raw):
    assert c.normalize(c.VIDEO, raw)["error_code"] == c.PROCESSING_ERROR


def test_normalize_rejects_unknown_expression():
    out = c.normalize(c.VOICE, {"status": "success", "expression": "Fearful"})
    assert out["error_code"] == c.PROCESSING_ERROR


def test_unknown_error_code_mapped():
    out = c.normalize(c.VOICE, {"status": "error", "error_code": "WEIRD"})
    assert out["error_code"] == c.PROCESSING_ERROR
