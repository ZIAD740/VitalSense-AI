"""Live camera check: payload decoding, WebM support, independence, deletion."""

from __future__ import annotations

import base64

import pytest

from src.app import contract as c
from src.app import engines, live, media, mocks

FAKE_WEBM = b"\x1a\x45\xdf\xa3" + b"\x00" * 400


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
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


def payload(video=FAKE_WEBM, audio=None, ext="webm", **extra):
    audio = mocks.make_wav(4) if audio is None else audio
    p = {"id": "abc", "video_ext": ext,
         "video_b64": base64.b64encode(video).decode(),
         "audio_b64": base64.b64encode(audio).decode()}
    p.update(extra)
    return p


def test_webm_signature():
    assert media.validate(c.VIDEO, "live.webm", FAKE_WEBM).ok
    assert media.validate(c.VIDEO, "live.webm", b"RIFF" + b"\x00" * 50).error_code == c.UNSUPPORTED_FORMAT


@pytest.mark.parametrize("bad", [None, {}, {"video_b64": "x"}, "text", []])
def test_decode_ignores_non_payloads(bad):
    assert live.decode(bad) is None


def test_decode_unknown_extension_falls_back_to_webm():
    rec = live.decode(payload(ext="../../evil"))
    assert rec.video_name == "live.webm"


def test_live_success_gives_both_results(isolated):
    results = live.analyse_payload(payload())
    assert results[c.VIDEO]["status"] == c.SUCCESS
    assert results[c.VOICE]["status"] == c.SUCCESS
    assert all(r["raw_media_deleted"] for r in results.values())
    assert not isolated.exists() or not list(isolated.iterdir())


def test_live_payload_runs_real_voice_engine(isolated, monkeypatch):
    from src.voice import analyze_voice

    def load(kind):
        if kind == c.VOICE:
            return analyze_voice, False
        return mocks.mock_analyze_video, True

    monkeypatch.setattr(engines, "_load", load)
    results = live.analyse_payload(payload())
    assert results[c.VIDEO]["status"] == c.SUCCESS
    assert results[c.VOICE]["status"] == c.SUCCESS
    assert results[c.VOICE]["expression"] in c.EXPRESSIONS
    assert results[c.VIDEO]["mock"]
    assert "mock" not in results[c.VOICE]
    assert all(result["raw_media_deleted"] for result in results.values())
    assert not isolated.exists() or not list(isolated.iterdir())


def test_live_payload_runs_ziad_video_and_moustafa_voice_engines(isolated, monkeypatch):
    import numpy as np

    from src.video import engine as video_engine
    from src.voice import analyze_voice

    times = np.arange(1200) / 30
    modulation = 0.004 * np.sin(2 * np.pi * 1.4 * times)
    skin = np.array([180.0, 130.0, 110.0]) * (
        1 + modulation[:, None] * [0.33, 0.77, 0.53]
    )
    rgb = np.stack([skin, skin * 0.9, skin * 1.05], axis=1)
    monkeypatch.setattr(video_engine, "decode", lambda _path, _info: (times, rgb, 1 / 30))

    def load(kind):
        if kind == c.VIDEO:
            return video_engine.analyze_video, False
        return analyze_voice, False

    monkeypatch.setattr(engines, "_load", load)
    results = live.analyse_payload(payload())
    assert results[c.VIDEO]["status"] == c.SUCCESS
    assert results[c.VIDEO]["heart_rate_bpm"] == pytest.approx(84, abs=0.2)
    assert results[c.VOICE]["status"] == c.SUCCESS
    assert results[c.VOICE]["expression"] in c.EXPRESSIONS
    assert all(result["raw_media_deleted"] for result in results.values())
    assert not isolated.exists() or not list(isolated.iterdir())


def test_corrupt_base64_is_invalid_file_not_crash():
    rec = live.decode({"id": "x", "video_b64": "%%%not base64", "audio_b64": "@@"})
    results = live.analyse(rec)
    assert results[c.VIDEO]["error_code"] == c.INVALID_FILE
    assert results[c.VOICE]["error_code"] == c.INVALID_FILE


@pytest.mark.parametrize("bad", [None, {}, {"video_b64": "x"}, "text", []])
def test_incomplete_component_payload_returns_visible_failures(bad):
    results = live.analyse_payload(bad)
    assert results[c.VIDEO]["status"] == c.ERROR
    assert results[c.VOICE]["status"] == c.ERROR
    assert results[c.VIDEO]["error_code"] == c.INVALID_FILE
    assert results[c.VOICE]["error_code"] == c.INVALID_FILE
    assert results[c.VIDEO]["heart_rate_bpm"] is None
    assert results[c.VOICE]["expression"] is None


@pytest.mark.parametrize("video_s,voice_s", [("crash", "success"), ("success", "crash")])
def test_live_workflows_independent(video_s, voice_s):
    results = live.analyse(live.decode(payload()), {c.VIDEO: video_s, c.VOICE: voice_s})
    good, bad = (c.VOICE, c.VIDEO) if video_s == "crash" else (c.VIDEO, c.VOICE)
    assert results[good]["status"] == c.SUCCESS
    assert results[bad]["error_code"] == c.PROCESSING_ERROR


def test_silent_voice_does_not_block_heart_rate():
    results = live.analyse(live.decode(payload(audio=mocks.make_wav(4, amplitude=0.0))))
    assert results[c.VOICE]["error_code"] == c.SILENT_AUDIO
    assert results[c.VIDEO]["status"] == c.SUCCESS
