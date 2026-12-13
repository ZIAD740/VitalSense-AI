"""Contract, DSP and decoder boundary tests with deterministic local fixtures."""
import hashlib
import json

import cv2
import numpy as np
import pytest

from src.video import analyze_video, decoder, dsp, engine


def skin(t):
    # Synthetic pulse direction used in Tala's M10 tests.
    modulation = 0.004 * np.sin(2 * np.pi * 1.4 * t)
    rgb = np.array([180., 130., 110.]) * (1 + modulation[:, None]*[0.33, 0.77, 0.53])
    return np.stack([rgb, rgb * 0.9, rgb * 1.05], axis=1)


def test_success_contract(monkeypatch):
    t = np.arange(1200) / 30
    monkeypatch.setattr(engine, "decode", lambda path, info: (t, skin(t), 1/30))
    result = analyze_video("fixture.mp4")
    assert result["status"] == "success" and result["quality"] == "acceptable"
    assert result["algorithm"] == "CHROM" and result["heart_rate_bpm"] == pytest.approx(84, abs=0.2)
    assert result["processing_time_s"] >= 0 and result["error_code"] is result["message"] is None
    assert len(result["signal"]["time_s"]) == len(result["signal"]["value"])
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("method", ["GREEN", "POS", "CHROM"])
def test_method_spectrum_and_normalization(method):
    t = np.arange(1200)/30
    rgb = skin(t).transpose(1, 0, 2)
    filtered, f, power, bpm = dsp.estimate(rgb, 30, method)
    assert bpm == pytest.approx(84, abs=0.2)
    assert np.diff(f).mean()*60 == pytest.approx(0.1)
    assert np.isfinite(filtered).all() and power.min() >= 0
    np.testing.assert_allclose(dsp.scale(rgb[:, :, 1], axis=1).std(axis=1), 1)


@pytest.mark.parametrize(("seconds","interval","code"), [(39.9, 1/30, "TOO_SHORT"),
                         (40, 0, "TOO_SHORT"), (90.1, 1/30, "INVALID_FILE")])
def test_duration_policy(seconds,interval,code):
    t = np.arange(round(seconds*30))/30
    with pytest.raises(dsp.VideoProblem) as e:
        dsp.analyze_rgb(t, skin(t), final_frame_interval=interval)
    assert e.value.code == code


@pytest.mark.parametrize("value", [np.nan, np.inf, -0.5, 0.0])
def test_invalid_timestamps(value):
    t = np.arange(1300)/30
    rgb = skin(t)
    t[1] = value
    with pytest.raises(dsp.VideoProblem, match="timing|timestamps"):
        dsp.analyze_rgb(t, rgb)


@pytest.mark.parametrize(("kind","code"), [("no_face","NO_FACE"), ("gap","LOW_SIGNAL_QUALITY"),
                         ("constant","LOW_SIGNAL_QUALITY"), ("zero","LOW_SIGNAL_QUALITY"),
                         ("noise","LOW_SIGNAL_QUALITY"), ("channel_infinite","NO_FACE")])
def test_unusable_rgb(kind,code):
    t = np.arange(1231)/30
    rgb = skin(t)
    if kind == "no_face":
        rgb[::4] = np.nan
    elif kind == "gap":
        rgb[300:325] = np.nan
    elif kind == "constant":
        rgb[:] = [130, 90, 50]
    elif kind == "zero":
        rgb[..., 1] = 0
    elif kind == "noise":
        rgb = np.random.default_rng(12).uniform(80, 170, rgb.shape)
    else:
        rgb[..., 0] = np.inf
    with pytest.raises(dsp.VideoProblem) as e:
        dsp.analyze_rgb(t, rgb)
    assert e.value.code == code


def test_varying_intervals_and_isolated_missing_samples():
    t = np.cumsum(np.tile([.029, .035, .032, .038], 320))
    rgb = skin(t)
    rgb[99::101] = np.nan
    result = dsp.analyze_rgb(t, rgb)
    assert result.bpm == pytest.approx(84, abs=0.2)
    assert .9 < result.diagnostics["face_coverage"] < 1


def test_low_rate_filter_edge():
    t = np.arange(500)/12
    with pytest.raises(dsp.VideoProblem, match="window filter"):
        dsp.analyze_rgb(t, skin(t))


def test_snr_and_gate_edges():
    f = np.array([0.7, 1., 1.8, 2., 3.5])
    assert dsp.peak_snr(f, np.array([1., 3., 1., 3., 1.]), 60.) == pytest.approx(10*np.log10(2))
    dsp.check_quality(-3., 10.)
    for snr, diff in [(-3.001, 0), (1, 10.001), (float("inf"), 0), (1, float("nan"))]:
        with pytest.raises(dsp.VideoProblem):
            dsp.check_quality(snr, diff)
    with pytest.raises(dsp.VideoProblem):
        dsp.peak_snr(f, np.zeros_like(f), 60.)


@pytest.mark.parametrize(("name","data","code"), [("absent.mp4", None, "INVALID_FILE"),
                         ("empty.avi", b"", "INVALID_FILE"), ("bad.avi", b"x"*100, "INVALID_FILE"),
                         ("audio.wav", b"RIFFxxxxWAVE", "UNSUPPORTED_FORMAT"),
                         ("clip.avi", b"RIFF"+(300).to_bytes(4,"little")+b"AVI "+b"junk", "INVALID_FILE")])
def test_file_errors(tmp_path,name,data,code):
    path = tmp_path/name
    if data is not None:
        path.write_bytes(data)
    result = analyze_video(str(path))
    assert result["status"] == "error" and result["error_code"] == code
    assert result["heart_rate_bpm"] is None and "signal" not in result
    assert str(tmp_path) not in str(result)


def test_regions_and_selection():
    frame = np.full((100,100,3), (47, 91, 166), dtype=np.uint8)
    assert decoder.face_rgb(frame,[0,0,100,100]) == [(166.,91.,47.)]*3
    assert decoder.face_rgb(frame,[102,0,5,5]) is None
    faces = np.zeros((2,15))
    faces[:, :4] = [[0,0,20,20],[60,60,20,20]]
    faces[:, -1] = [.81,.93]
    assert decoder.select_face(faces,None)[0] == 60
    assert decoder.select_face(faces,np.array([2,2,20,20]))[0] == 0


def test_short_clip_handle_and_input_integrity(tmp_path):
    path = tmp_path/"short.avi"
    writer = cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*"MJPG"),25.,(96,96))
    assert writer.isOpened()
    try:
        for _ in range(5):
            writer.write(np.zeros((96,96,3),np.uint8))
    finally:
        writer.release()
    before = hashlib.sha256(path.read_bytes()).digest()
    result = analyze_video(str(path))
    assert result["status"] == "rejected" and result["error_code"] == "TOO_SHORT"
    assert result["heart_rate_bpm"] is None and "signal" not in result
    assert hashlib.sha256(path.read_bytes()).digest() == before
    assert list(tmp_path.iterdir()) == [path]
    path.unlink()

@pytest.mark.parametrize(("ext","content"), [("mp4", b"RIFF"+bytes(44)), ("webm", bytes(40)),
                         ("mov", (500).to_bytes(4, "big")+b"mdat"+bytes(50))])
def test_mismatched_or_truncated_container(tmp_path, ext, content):
    path = tmp_path / ("upload." + ext)
    path.write_bytes(content)
    assert analyze_video(str(path))["error_code"] == "INVALID_FILE"


def test_production_imports_are_standalone():
    import ast
    from pathlib import Path
    banned = ("streamlit", "pandas", "src.validation", "src.voice", "assignment2_evidence")
    for p in Path(engine.__file__).parent.glob("*.py"):
        tree = ast.parse(p.read_text(encoding="utf-8"))
        imports = [n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
        imports += [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
        assert not any(name.startswith(banned) for name in imports)


